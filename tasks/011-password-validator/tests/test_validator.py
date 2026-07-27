from validator import validate_password


def test_strong_password():
    result = validate_password("Abcdef1g")
    assert result["valid"] is True
    assert result["score"] == 4
    assert len(result["errors"]) == 0


def test_too_short():
    result = validate_password("Ab1")
    assert result["valid"] is False
    assert "length" in result["errors"][0].lower()


def test_no_digit():
    result = validate_password("Abcdefgh")
    assert result["valid"] is False
    assert any("digit" in e.lower() for e in result["errors"])


def test_no_uppercase():
    result = validate_password("abcdef1g")
    assert result["valid"] is False
    assert any("uppercase" in e.lower() for e in result["errors"])


def test_empty_password():
    result = validate_password("")
    assert result["valid"] is False
    assert result["score"] == 0
