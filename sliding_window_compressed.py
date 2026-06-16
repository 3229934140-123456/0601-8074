import time
from collections import deque
from typing import Deque, Tuple


class CompressedSlidingWindow:
    """
    近似滑动窗口限流器（分桶压缩版）。

    核心思想:
    - 将时间轴切分为若干个固定大小的"桶"（bucket）
    - 每个桶只记录该桶内的请求计数,不记录每个请求的精确时间戳
    - 窗口内请求数 = 完整桶计数 + 边缘桶的加权估算

    状态大小与 QPS 无关,只取决于窗口大小和桶精度。
    桶越小,精度越高,但状态越大。

    近似误差:
    - 对于部分落在窗口边界的桶,只能按时间占比加权估算
    - 最大相对误差 ≈ 单个桶大小 / 窗口大小
    """

    def __init__(
        self,
        max_requests: int,
        window_sec: float = 1.0,
        bucket_ms: int = 10,
    ):
        self.max_requests = max_requests
        self.window_sec = window_sec
        self.bucket_sec = bucket_ms / 1000.0
        self.bucket_ms = bucket_ms

        self._buckets: Deque[Tuple[int, int]] = deque()
        self._total_count = 0

    def _bucket_index(self, ts: float) -> int:
        return int(ts / self.bucket_sec)

    def allow(self, now: float | None = None) -> bool:
        if now is None:
            now = time.time()

        self._evict_expired(now)

        current_count = self._estimate_window_count(now)

        if current_count < self.max_requests:
            self._add_request(now)
            return True
        return False

    def _add_request(self, now: float) -> None:
        bucket_idx = self._bucket_index(now)
        if self._buckets and self._buckets[-1][0] == bucket_idx:
            idx, cnt = self._buckets.pop()
            self._buckets.append((idx, cnt + 1))
        else:
            self._buckets.append((bucket_idx, 1))
        self._total_count += 1

    def _evict_expired(self, now: float) -> None:
        cutoff_idx = self._bucket_index(now - self.window_sec)
        while self._buckets and self._buckets[0][0] <= cutoff_idx:
            _, cnt = self._buckets.popleft()
            self._total_count -= cnt

    def _estimate_window_count(self, now: float) -> float:
        """
        估算当前窗口内的请求数。

        精确做法:
        1. 找出最旧的那个部分重叠的桶（与窗口左边界相交的桶）
        2. 对这个桶按时间占比加权
        3. 其余完整落在窗口内的桶直接求和

        这里为了性能,简化为:
        - 如果最旧的桶是部分重叠的,按比例缩减它的贡献
        - 其余桶全计数
        """
        if not self._buckets:
            return 0.0

        left_boundary = now - self.window_sec
        left_bucket_idx = self._bucket_index(left_boundary)

        total = 0.0
        first_bucket = True
        for bucket_idx, count in self._buckets:
            if first_bucket and bucket_idx == left_bucket_idx:
                bucket_start = bucket_idx * self.bucket_sec
                overlap = bucket_start + self.bucket_sec - left_boundary
                weight = max(0.0, min(1.0, overlap / self.bucket_sec))
                total += count * weight
                first_bucket = False
            else:
                total += count
                first_bucket = False

        return total

    def current_count(self, now: float | None = None) -> float:
        if now is None:
            now = time.time()
        self._evict_expired(now)
        return self._estimate_window_count(now)

    def num_buckets(self) -> int:
        return len(self._buckets)

    def memory_estimate_bytes(self) -> int:
        """
        估算内存占用。
        每个桶 = 桶索引(8字节) + 计数(8字节) + deque节点开销(约40字节)
        """
        per_bucket = 8 + 8 + 40
        return len(self._buckets) * per_bucket + 8  # + total_count

    def max_possible_buckets(self) -> int:
        """理论上最多需要多少个桶。"""
        return int(self.window_sec / self.bucket_sec) + 2

    def reset(self) -> None:
        self._buckets.clear()
        self._total_count = 0
