# WeChat Article Reader Skill

[English](README.md)

这是一个可分享的 Codex skill，用来读取 `mp.weixin.qq.com` 的微信公众号文章，尤其适合处理桌面请求容易被微信拦到验证页的情况。

## 功能

- 使用移动端微信 UA 抓取文章页面
- 提取标题、作者、公众号信息、发布时间、封面图、正文图片、正文 HTML 和纯文本
- 支持直接读取 URL，也支持从本地保存的 HTML 文件解析
- 支持输出 JSON、仅元数据、纯文本或正文 HTML

## 仓库结构

```text
wechat-article-reader-skill/
|-- README.md
|-- README_zh.md
|-- LICENSE
|-- .gitignore
`-- wechat-article-reader/
    |-- SKILL.md
    |-- agents/openai.yaml
    `-- scripts/extract_wechat_article.py
```

## 本地使用

直接运行脚本：

```bash
python wechat-article-reader/scripts/extract_wechat_article.py "https://mp.weixin.qq.com/s/97gEBa6m1-VIB25PFBELtw" --format meta
python wechat-article-reader/scripts/extract_wechat_article.py "https://mp.weixin.qq.com/s/97gEBa6m1-VIB25PFBELtw" --format text
```

解析已经保存的 HTML：

```bash
python wechat-article-reader/scripts/extract_wechat_article.py article.html --from-file --format text
```

## 作为 Codex Skill 安装

手动安装：

1. 把 `wechat-article-reader/` 目录复制到 `~/.codex/skills/`
2. 重启 Codex

发布到 GitHub 后，也可以这样安装：

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py --repo <owner>/<repo> --path wechat-article-reader
```

或者使用 GitHub tree URL：

```bash
python ~/.codex/skills/.system/skill-installer/scripts/install-skill-from-github.py --url https://github.com/<owner>/<repo>/tree/main/wechat-article-reader
```

## 校验

可以这样校验 skill 目录：

```bash
python -X utf8 ~/.codex/skills/.system/skill-creator/scripts/quick_validate.py wechat-article-reader
```

## License

MIT
