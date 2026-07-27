# Password Validator

Implement `validate_password(password: str) -> dict` in `validator.py` that
checks password strength and returns a dict with:
- `"valid"`: bool — True if all checks pass
- `"score"`: int — 0-4 based on how many criteria are met
- `"errors"`: list[str] — descriptions of failed checks

Criteria (min 8 chars, at least 1 uppercase, 1 lowercase, 1 digit):
- Length >= 8
- Contains uppercase letter
- Contains lowercase letter
- Contains digit
