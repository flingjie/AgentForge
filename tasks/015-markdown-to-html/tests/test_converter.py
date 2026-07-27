from converter import markdown_to_html


def test_heading():
    assert markdown_to_html("# Hello") == "<h1>Hello</h1>"


def test_heading_levels():
    assert markdown_to_html("## Sub") == "<h2>Sub</h2>"
    assert markdown_to_html("###### Tiny") == "<h6>Tiny</h6>"


def test_bold():
    assert markdown_to_html("**bold**") == "<strong>bold</strong>"


def test_italic():
    assert markdown_to_html("*italic*") == "<em>italic</em>"


def test_inline_code():
    assert markdown_to_html("`code`") == "<code>code</code>"


def test_link():
    result = markdown_to_html("[Click](https://example.com)")
    assert '<a href="https://example.com">Click</a>' in result
