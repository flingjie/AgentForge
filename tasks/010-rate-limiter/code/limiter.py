import time


class TokenBucket:
    def __init__(self, capacity: int, rate: float):
        self.capacity = capacity
        self.rate = rate
        self.tokens = capacity
        self.last_refill = time.time()

    def consume(self, tokens: int = 1) -> bool:
        # Calculate how many tokens have been refilled since last consume
        now = time.time()
        elapsed = now - self.last_refill
        refilled = elapsed * self.rate
        self.tokens = min(self.capacity, self.tokens + refilled)
        self.last_refill = now

        if self.tokens >= tokens:
            self.tokens -= tokens
            return True
        return False
