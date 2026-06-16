import time
from collections import deque
from typing import Deque, Tuple


class StrictSlidingWindow:
    """
    严格语义滑动窗口限流器。

    保证: 任意一个长度为 window_sec 秒的滑动窗口内,
          通过的请求数绝不超过 max_requests 次。

    实现方式: 记录每个请求的精确时间戳,
              每次请求时, 移除窗口外的旧时间戳,
              然后检查当前窗口内请求数是否超限。
    """

    def __init__(self, max_requests: int, window_sec: float = 1.0):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self._timestamps: Deque[float] = deque()

    def allow(self, now: float | None = None) -> bool:
        if now is None:
            now = time.time()

        self._evict_expired(now)

        if len(self._timestamps) < self.max_requests:
            self._timestamps.append(now)
            return True
        return False

    def _evict_expired(self, now: float) -> None:
        cutoff = now - self.window_sec
        while self._timestamps and self._timestamps[0] <= cutoff:
            self._timestamps.popleft()

    def current_count(self, now: float | None = None) -> int:
        if now is None:
            now = time.time()
        self._evict_expired(now)
        return len(self._timestamps)

    def memory_estimate_bytes(self) -> int:
        """
        估算内存占用（仅近似,用于理论分析）。
        每个时间戳是 8 字节 double + deque 链表节点开销约 40 字节。
        """
        per_entry = 8 + 40
        return len(self._timestamps) * per_entry

    def reset(self) -> None:
        self._timestamps.clear()
