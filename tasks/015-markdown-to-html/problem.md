# Markdown to HTML Converter

Implement `markdown_to_html(md: str) -> str` in `converter.py` that converts a
subset of Markdown to HTML.

Supported Markdown:
- `# Heading` -> `<h1>Heading</h1>` (supports # through ######)
- `**bold**` -> `<strong>bold</strong>`
- `*italic*` -> `<em>italic</em>`
- `` `code` `` -> `<code>code</code>`
- `[text](url)` -> `<a href="url">text</a>`
- Paragraphs: text separated by blank lines wrapped in `<p>` tags
