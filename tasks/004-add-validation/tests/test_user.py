import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'code'))

import pytest
from user import create_user

def test_valid_user():
    result = create_user("alice@example.com", 25)
    assert result["created"] is True
    assert result["email"] == "alice@example.com"
    assert result["age"] == 25

def test_invalid_email_no_at():
    with pytest.raises(ValueError):
        create_user("aliceexample.com", 25)

def test_invalid_email_no_dot():
    with pytest.raises(ValueError):
        create_user("alice@examplecom", 25)

def test_negative_age():
    with pytest.raises(ValueError):
        create_user("alice@example.com", -5)

def test_age_too_high():
    with pytest.raises(ValueError):
        create_user("alice@example.com", 200)
