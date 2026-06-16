import time


class TokenBucket:
    """
    标准令牌桶限流器。

    以 rate 令牌/秒的速度向桶中放入令牌,桶最大容量为 capacity。
    每个请求消耗 1 个令牌,有令牌就通过,没有就拒绝。

    注意: 令牌桶允许"突发"——如果桶是满的,
          可以在瞬间消耗掉所有令牌。
          这意味着它不满足"任意 1 秒内不超过 N 次"的严格语义。
    """

    def __init__(self, rate: float, capacity: int, start_time: float | None = None):
        self.rate = rate           # 每秒生成多少令牌
        self.capacity = capacity   # 桶的最大容量
        self.tokens = float(capacity)
        self.last_time = start_time if start_time is not None else time.time()

    def _refill(self, now: float) -> None:
        elapsed = now - self.last_time
        if elapsed > 0:
            self.tokens = min(
                self.capacity,
                self.tokens + elapsed * self.rate
            )
            self.last_time = now

    def allow(self, now: float | None = None) -> bool:
        if now is None:
            now = time.time()
        self._refill(now)
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False

    def current_tokens(self, now: float | None = None) -> float:
        if now is None:
            now = time.time()
        self._refill(now)
        return self.tokens

    def reset(self) -> None:
        self.tokens = float(self.capacity)
        self.last_time = time.time()
