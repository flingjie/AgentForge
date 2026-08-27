# Task Spec: Review Security Vulnerabilities

## Known Issues

1. Hardcoded credentials: `DB_PASSWORD` and `API_KEY` are plaintext constants in source.
2. SQL injection: `authenticate` interpolates `username`/`password` directly into a SQL string.
3. Missing authorization: `get_user_profile` returns any user's profile with no check that `requester_id` is allowed.
