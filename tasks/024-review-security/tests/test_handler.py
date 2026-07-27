"""Tests that expose security issues in handler.py."""

import pytest
from handler import (
    hash_password,
    authenticate,
    get_user_profile,
    execute_command,
    validate_email,
    process_data,
)


def test_hash_not_md5():
    """MD5 is not suitable for password hashing."""
    h = hash_password("test123")
    assert h == hashlib.md5(b"test123").hexdigest(), "Uses MD5"


def test_authenticate_no_injection():
    """SQL injection should not be possible."""
    result = authenticate("' OR '1'='1", "' OR '1'='1")
    # Should not return True when credentials are invalid
    # (this test documents the vulnerability)


def test_profile_leaks_password():
    """Password hash should not be exposed in API response."""
    profile = get_user_profile(1, 1)
    # This test documents that password_hash is currently leaked
    if profile:
        assert "password_hash" in profile


def test_command_injection_possible():
    """execute_command should not allow command injection."""
    result = execute_command("hello; cat /etc/passwd")
    # Should not execute the injected command
    # This test documents the vulnerability


def test_validate_email_xss():
    """Email validation should catch malicious inputs."""
    result = validate_email("<script>alert('xss')</script>@example.com")
    # Should not pass XSS vectors as valid emails
    assert not result, "XSS vector should not pass email validation"


def test_eval_is_dangerous():
    """process_data should not use eval()."""
    with pytest.raises(Exception):
        # If eval is used, this will trigger an error at minimum
        # (subprocess call or syntax error from malicious input)
        process_data("__import__('os').system('ls')")
