---
name: wechat-article-reader
description: Extract metadata and readable body text from WeChat public article URLs (`mp.weixin.qq.com`), especially when normal desktop fetches hit WeChat verification pages. Use when Codex needs to read, summarize, archive, quote-check, or convert a WeChat article into structured JSON, HTML, or plain text.
---

# WeChat Article Reader

Use the bundled script instead of ad-hoc scraping. It reproduces the validated fetch path from this session: request the article with a mobile WeChat user-agent plus a `servicewechat.com` referer, then extract `js_content`, metadata, and plain text locally.

## Quick Start

Run the extractor with a WeChat article URL:

```bash
python scripts/extract_wechat_article.py "https://mp.weixin.qq.com/s/97gEBa6m1-VIB25PFBELtw"
```

Common output modes:

```bash
python scripts/extract_wechat_article.py "<url>" --format text
python scripts/extract_wechat_article.py "<url>" --format meta
python scripts/extract_wechat_article.py "<url>" --save-html raw.html
python scripts/extract_wechat_article.py raw.html --from-file --format text
```

## Workflow

1. For any `mp.weixin.qq.com` article, run `scripts/extract_wechat_article.py` first.
2. Prefer `--format meta` if only title, author, or publish time are needed.
3. Prefer the default JSON output if you also need the full HTML body, extracted text, and image URLs.
4. Use `--format text` when the next step is summarization or analysis.
5. If the live fetch is still blocked, ask the user for saved HTML and rerun with `--from-file`.

## Output Fields

The default JSON output includes:

- `title`
- `author`
- `account_name`
- `account_alias`
- `publish_timestamp`
- `publish_time_iso`
- `final_url`
- `cover_image`
- `summary`
- `images`
- `content_html`
- `text`

## Notes

- Treat `publish_time_iso` as the best extracted timestamp. It is usually derived from the page's `ct` value.
- Do not claim an article is inaccessible just because a normal desktop request returns a verification page; this skill exists specifically to avoid that false negative.
- If you need a short human summary, extract first and then summarize from `text` rather than paraphrasing raw HTML.
