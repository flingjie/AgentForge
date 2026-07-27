import time
from limiter import TokenBucket


def test_consume_allowed():
    bucket = TokenBucket(10, 10)
    assert bucket.consume(1) is True


def test_consume_exceeds_capacity():
    bucket = TokenBucket(5, 10)
    assert bucket.consume(6) is False


def test_consume_depletes():
    bucket = TokenBucket(2, 10)
    assert bucket.consume(2) is True
    assert bucket.consume(1) is False


def test_refill_over_time():
    bucket = TokenBucket(1, 10)
    bucket.consume(1)  # empty
    time.sleep(0.15)   # ~1.5 tokens refilled
    assert bucket.consume(1) is True


def test_does_not_exceed_capacity():
    bucket = TokenBucket(5, 100)
    time.sleep(0.2)      # would refill ~20 tokens
    assert bucket.consume(10) is True  # but capped at 5
    assert bucket.consume(1) is False  # 0 left
