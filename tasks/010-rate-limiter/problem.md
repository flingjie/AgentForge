# Rate Limiter

Implement a `TokenBucket` class in `limiter.py` that implements the token bucket
rate-limiting algorithm.

- `__init__(capacity: int, rate: float)` — bucket holds at most `capacity` tokens,
  refilling at `rate` tokens per second
- `consume(tokens: int = 1) -> bool` — returns `True` if enough tokens are available
  and consumes them, otherwise returns `False`

The bucket should refill tokens based on elapsed time since last consume.
