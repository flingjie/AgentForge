# String Formatter

Implement `format_template(template: str, **kwargs) -> str` in `formatter.py`
that replaces `{key}` placeholders in a template string with keyword arguments.

For example: `format_template("Hello {name}", name="Alice")` returns `"Hello Alice"`.

If a placeholder references a key not provided in kwargs, raise `KeyError`.
