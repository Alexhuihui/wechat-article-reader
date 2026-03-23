#!/usr/bin/env python3
"""Fetch and extract WeChat public article content with a mobile WeChat UA."""

from __future__ import annotations

import argparse
import datetime as dt
import html
from html.parser import HTMLParser
import json
import pathlib
import re
import sys
import urllib.request
from dataclasses import dataclass


WECHAT_TZ = dt.timezone(dt.timedelta(hours=8))
MOBILE_WECHAT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 "
        "MicroMessenger/8.0.50"
    ),
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Referer": "https://servicewechat.com/",
}


@dataclass
class Article:
    source: str
    final_url: str
    title: str | None
    author: str | None
    account_name: str | None
    account_alias: str | None
    publish_timestamp: int | None
    publish_time_iso: str | None
    cover_image: str | None
    summary: str | None
    images: list[str]
    content_html: str | None
    text: str | None


class TextExtractor(HTMLParser):
    """Convert article HTML into compact readable text."""

    BLOCK_TAGS = {
        "article",
        "blockquote",
        "br",
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "li",
        "ol",
        "p",
        "pre",
        "section",
        "tr",
        "ul",
    }
    SKIP_TAGS = {"script", "style"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag == "br":
            self.parts.append("\n")
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP_TAGS and self.skip_depth:
            self.skip_depth -= 1
            return
        if self.skip_depth:
            return
        if tag in self.BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth:
            return
        self.parts.append(data)

    def get_text(self) -> str:
        text = "".join(self.parts).replace("\xa0", " ")
        lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
        return "\n".join(line for line in lines if line)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Fetch and extract text/metadata from a WeChat public article.",
    )
    parser.add_argument("source", help="WeChat article URL or a local HTML file path")
    parser.add_argument(
        "--from-file",
        action="store_true",
        help="Treat SOURCE as a local HTML file instead of a URL",
    )
    parser.add_argument(
        "--format",
        choices=("json", "meta", "text", "html"),
        default="json",
        help="Output mode (default: json)",
    )
    parser.add_argument(
        "--save-html",
        help="Optional path to save the fetched or parsed raw HTML",
    )
    parser.add_argument(
        "--indent",
        type=int,
        default=2,
        help="JSON indentation (default: 2)",
    )
    return parser.parse_args()


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = parse_args()
    try:
        final_url, raw_html = load_source(args.source, from_file=args.from_file)
        if args.save_html:
            pathlib.Path(args.save_html).write_text(raw_html, encoding="utf-8")
        article = extract_article(args.source, final_url, raw_html)
    except Exception as exc:  # noqa: BLE001
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "text":
        print(article.text or "")
        return 0
    if args.format == "html":
        print(article.content_html or "")
        return 0
    payload = article_to_dict(article)
    if args.format == "meta":
        payload.pop("content_html", None)
        payload.pop("text", None)
        payload.pop("images", None)
    print(json.dumps(payload, ensure_ascii=False, indent=args.indent))
    return 0


def load_source(source: str, *, from_file: bool) -> tuple[str, str]:
    path = pathlib.Path(source)
    if from_file or path.exists():
        return str(path.resolve()), path.read_text(encoding="utf-8")
    return fetch_url(source)


def fetch_url(url: str) -> tuple[str, str]:
    request = urllib.request.Request(url, headers=MOBILE_WECHAT_HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        data = response.read()
        charset = response.headers.get_content_charset() or "utf-8"
        final_url = response.geturl()
    html_text = data.decode(charset, errors="replace")
    if "环境异常" in html_text and "去验证" in html_text:
        raise RuntimeError(
            "WeChat still returned the verification page. Ask for saved HTML and use --from-file."
        )
    return final_url, html_text


def extract_article(source: str, final_url: str, raw_html: str) -> Article:
    content_html = extract_js_content(raw_html)
    text = html_to_text(content_html) if content_html else None
    publish_timestamp = extract_publish_timestamp(raw_html)
    publish_time_iso = None
    if publish_timestamp is not None:
        publish_time_iso = dt.datetime.fromtimestamp(
            publish_timestamp,
            tz=WECHAT_TZ,
        ).isoformat()
    summary = first_non_empty(
        extract_meta_content(raw_html, "og:description"),
        extract_js_string(raw_html, "msg_desc"),
    )
    if not summary and text:
        summary = text[:140] + ("..." if len(text) > 140 else "")

    return Article(
        source=source,
        final_url=extract_meta_content(raw_html, "og:url") or final_url,
        title=first_non_empty(
            extract_meta_content(raw_html, "og:title"),
            extract_js_string(raw_html, "msg_title"),
            extract_text_between(raw_html, 'id="activity-name">', "</h1>"),
        ),
        author=first_non_empty(
            extract_meta_content(raw_html, "author"),
            extract_js_string(raw_html, "author"),
        ),
        account_name=first_non_empty(
            extract_js_string(raw_html, "nickname"),
            extract_data_attr(raw_html, "data-nickname"),
        ),
        account_alias=first_non_empty(
            extract_data_attr(raw_html, "data-alias"),
            extract_js_string(raw_html, "user_name"),
        ),
        publish_timestamp=publish_timestamp,
        publish_time_iso=publish_time_iso,
        cover_image=extract_meta_content(raw_html, "og:image"),
        summary=summary,
        images=extract_images(content_html),
        content_html=content_html,
        text=text,
    )


def extract_js_content(raw_html: str) -> str | None:
    match = re.search(r'<div[^>]+\bid=["\']js_content["\'][^>]*>', raw_html, re.IGNORECASE)
    if not match:
        return None

    open_tag_end = match.end()
    depth = 1
    tag_pattern = re.compile(r"<(/?)div\b[^>]*>", re.IGNORECASE)
    for tag in tag_pattern.finditer(raw_html, open_tag_end):
        if tag.group(1):
            depth -= 1
        else:
            depth += 1
        if depth == 0:
            return raw_html[open_tag_end:tag.start()].strip()
    return None


def extract_publish_timestamp(raw_html: str) -> int | None:
    patterns = (
        r'\bvar\s+ct\s*=\s*"(\d+)"',
        r'\bd\.ct\s*=\s*"(\d+)"',
        r'"publish_time"\s*:\s*(\d+)',
    )
    for pattern in patterns:
        match = re.search(pattern, raw_html)
        if match:
            return int(match.group(1))
    return None


def extract_meta_content(raw_html: str, key: str) -> str | None:
    patterns = (
        rf'<meta\b[^>]*\b(?:property|name)=["\']{re.escape(key)}["\'][^>]*\bcontent=["\'](.*?)["\']',
        rf'<meta\b[^>]*\bcontent=["\'](.*?)["\'][^>]*\b(?:property|name)=["\']{re.escape(key)}["\']',
    )
    for pattern in patterns:
        match = re.search(pattern, raw_html, re.IGNORECASE | re.DOTALL)
        if match:
            return clean_text(match.group(1))
    return None


def extract_js_string(raw_html: str, variable: str) -> str | None:
    patterns = (
        rf'\bvar\s+{re.escape(variable)}\s*=\s*htmlDecode\("(.*?)"\)',
        rf"\bvar\s+{re.escape(variable)}\s*=\s*'(.+?)'",
        rf'\bvar\s+{re.escape(variable)}\s*=\s*"(.+?)"',
    )
    for pattern in patterns:
        match = re.search(pattern, raw_html, re.DOTALL)
        if match:
            return clean_text(match.group(1))
    return None


def extract_data_attr(raw_html: str, attr_name: str) -> str | None:
    match = re.search(
        rf'\b{re.escape(attr_name)}=["\'](.*?)["\']',
        raw_html,
        re.IGNORECASE | re.DOTALL,
    )
    if match:
        return clean_text(match.group(1))
    return None


def extract_text_between(raw_html: str, start: str, end: str) -> str | None:
    start_index = raw_html.find(start)
    if start_index == -1:
        return None
    content_start = start_index + len(start)
    end_index = raw_html.find(end, content_start)
    if end_index == -1:
        return None
    segment = raw_html[content_start:end_index]
    segment = re.sub(r"<[^>]+>", " ", segment)
    return clean_text(segment)


def extract_images(content_html: str | None) -> list[str]:
    if not content_html:
        return []
    urls: list[str] = []
    for match in re.finditer(
        r"<img\b[^>]*(?:data-src|src)=['\"](.*?)['\"]",
        content_html,
        re.IGNORECASE | re.DOTALL,
    ):
        url = clean_text(match.group(1))
        if url and url not in urls:
            urls.append(url)
    return urls


def html_to_text(content_html: str) -> str:
    parser = TextExtractor()
    parser.feed(content_html)
    parser.close()
    return parser.get_text()


def article_to_dict(article: Article) -> dict[str, object]:
    return {
        "source": article.source,
        "final_url": article.final_url,
        "title": article.title,
        "author": article.author,
        "account_name": article.account_name,
        "account_alias": article.account_alias,
        "publish_timestamp": article.publish_timestamp,
        "publish_time_iso": article.publish_time_iso,
        "cover_image": article.cover_image,
        "summary": article.summary,
        "images": article.images,
        "content_html": article.content_html,
        "text": article.text,
    }


def clean_text(value: str | None) -> str | None:
    if value is None:
        return None
    value = html.unescape(value).replace("\r", " ").replace("\n", " ").strip()
    value = re.sub(r"\s+", " ", value)
    return value or None


def first_non_empty(*values: str | None) -> str | None:
    for value in values:
        if value:
            return value
    return None


if __name__ == "__main__":
    raise SystemExit(main())
