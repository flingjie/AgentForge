# Add Email Validation

The `user.py` module has a `create_user(email, age)` function that currently does no
validation. Add the following validation:

1. Email must contain '@' and '.' — raise `ValueError` if invalid
2. Age must be a positive integer ≤ 150 — raise `ValueError` if invalid

After validation, the function returns `{"email": email, "age": age, "created": True}`.
