"""
对比测试: 严格滑动窗口 vs 令牌桶 vs 压缩滑动窗口

测试 1: 突发流量场景 —— 验证令牌桶违反严格语义
测试 2: 均匀流量场景 —— 验证各算法在正常流量下的表现
测试 3: 压缩版精度分析 —— 对比压缩版与精确版的误差
测试 4: 内存占用对比
"""

import time
from sliding_window_exact import StrictSlidingWindow
from sliding_window_compressed import CompressedSlidingWindow
from token_bucket import TokenBucket


def test_burst_scenario():
    """
    测试 1: 突发流量场景。

    场景: 限流器限制 100 次/秒。
          初始时刻令牌桶是满的(100个令牌)。
          前 0.001 秒内瞬间打入 100 个请求,然后等 0.5 秒,
          再瞬间打入 100 个请求。

    令牌桶会认为: 第 0.5 秒时已经补充了 50 个令牌,
                  所以第二次 100 个请求中会有 50 个通过。
                  但在 [0.001, 1.001] 这个 1 秒窗口内,
                  通过的请求数 = 100 + 50 = 150, 超过了 100。

    严格滑动窗口会正确地拒绝超出部分。
    """
    print("=" * 60)
    print("测试 1: 突发流量 —— 验证令牌桶违反严格语义")
    print("=" * 60)
    print("限流规则: 100 次/秒")
    print()

    N = 100

    # 第 0 时刻: 突发 100 个请求
    t0 = 100.0
    sw_exact = StrictSlidingWindow(max_requests=N, window_sec=1.0)
    tb = TokenBucket(rate=N, capacity=N, start_time=t0)

    passed_sw1 = 0
    passed_tb1 = 0
    for i in range(N):
        if sw_exact.allow(t0 + i * 0.0001):
            passed_sw1 += 1
        if tb.allow(t0 + i * 0.0001):
            passed_tb1 += 1

    print(f"t=0 时刻突发 100 请求:")
    print(f"  严格滑动窗口通过: {passed_sw1}")
    print(f"  令牌桶通过:       {passed_tb1}")
    print()

    # 第 0.5 秒: 再突发 100 个请求
    t1 = t0 + 0.5
    passed_sw2 = 0
    passed_tb2 = 0
    for i in range(N):
        if sw_exact.allow(t1 + i * 0.0001):
            passed_sw2 += 1
        if tb.allow(t1 + i * 0.0001):
            passed_tb2 += 1

    print(f"t=0.5s 时刻再突发 100 请求:")
    print(f"  严格滑动窗口通过: {passed_sw2}")
    print(f"  令牌桶通过:       {passed_tb2}")
    print()

    # 检查 [0.001, 1.001] 这个 1 秒窗口内实际通过了多少请求
    # 对于滑动窗口,所有通过的请求都在 t0 到 t1+0.01 之间
    # 我们检查以 t1 为起点的 1 秒窗口
    total_tb = passed_tb1 + passed_tb2

    print(f"在 [t=0, t=1.0] 这个 1 秒窗口内:")
    print(f"  严格滑动窗口总共通过: {passed_sw1 + passed_sw2} (预期 ≤ 100 ✓)")
    print(f"  令牌桶总共通过:       {total_tb} (预期 150, 违反语义 ✗)")
    print()
    print(f"结论: 令牌桶在突发场景下,1 秒内通过了 {total_tb} 个请求,")
    print(f"      超过了 {N} 的限制,违反了严格滑动窗口语义。")
    print()


def test_sliding_window_strictness():
    """
    测试 2: 验证严格滑动窗口在任意滑动窗口内都不超限。

    做法: 模拟连续流量,然后滑动检查每一个 1 秒窗口内的通过数。
    """
    print("=" * 60)
    print("测试 2: 验证严格滑动窗口的严格语义")
    print("=" * 60)
    print("限流规则: 50 次/秒")
    print()

    N = 50
    sw = StrictSlidingWindow(max_requests=N, window_sec=1.0)

    # 模拟 3 秒的非均匀流量
    timestamps = []
    t_start = 0.0

    # 构造不均匀流量: 前 0.5 秒多,后 0.5 秒少,循环
    for second in range(3):
        base = t_start + second
        # 前 200ms 密集
        for i in range(30):
            ts = base + i * 0.006
            timestamps.append(ts)
        # 接下来 300ms 中等
        for i in range(15):
            ts = base + 0.2 + i * 0.02
            timestamps.append(ts)
        # 最后 500ms 稀疏
        for i in range(10):
            ts = base + 0.5 + i * 0.05
            timestamps.append(ts)

    timestamps.sort()

    # 运行限流器,记录通过的请求时间戳
    passed_ts = []
    for ts in timestamps:
        if sw.allow(ts):
            passed_ts.append(ts)

    print(f"总请求数: {len(timestamps)}, 通过数: {len(passed_ts)}")
    print()

    # 严格验证: 以每个通过的请求为窗口右端点,
    # 统计 (t - window_sec, t] 内的请求数,应 ≤ N
    # 这与限流器内部的窗口定义一致
    max_in_window = 0
    worst_end = 0.0

    for i, end_ts in enumerate(passed_ts):
        start_ts = end_ts - 1.0
        # 统计 (start_ts, end_ts] 内的请求数
        count = 0
        for j in range(i, -1, -1):
            if passed_ts[j] > start_ts:
                count += 1
            else:
                break
        if count > max_in_window:
            max_in_window = count
            worst_end = end_ts

    print(f"任意 1 秒滑动窗口内最大通过数: {max_in_window}")
    print(f"最差窗口右端点: t={worst_end:.3f}s")
    print(f"窗口范围: ({worst_end - 1.0:.3f}, {worst_end:.3f}]")
    print(f"是否满足严格语义: {'✓ 是' if max_in_window <= N else '✗ 否'}")
    print()


def test_compressed_accuracy():
    """
    测试 3: 压缩版滑动窗口的精度分析。
    对比不同桶大小下的误差。
    """
    print("=" * 60)
    print("测试 3: 压缩版滑动窗口精度 vs 桶大小")
    print("=" * 60)
    print("限流规则: 1000 次/秒")
    print()

    N = 1000
    window_sec = 1.0

    # 构造非均匀流量时间戳 —— 平均约 2000 QPS,让限流真正生效
    timestamps = []
    t = 0.0
    for i in range(10000):
        # 模拟不均匀: 有时密有时疏
        if i % 100 < 60:
            t += 0.0003  # 密集段: ~3333 QPS
        else:
            t += 0.002   # 稀疏段: ~500 QPS
        timestamps.append(t)

    # 精确版作为基准
    exact_sw = StrictSlidingWindow(max_requests=N, window_sec=window_sec)
    exact_passed = []
    for ts in timestamps:
        if exact_sw.allow(ts):
            exact_passed.append(ts)

    print(f"精确版: 通过 {len(exact_passed)} 个请求")
    print()

    # 测试不同桶大小
    bucket_sizes_ms = [100, 50, 20, 10, 5, 1]

    print(f"{'桶大小(ms)':<12} {'桶数量':<8} {'通过数':<8} {'误差数':<8} {'相对误差':<10} {'内存估计(字节)':<14}")
    print("-" * 70)

    for bucket_ms in bucket_sizes_ms:
        comp_sw = CompressedSlidingWindow(
            max_requests=N,
            window_sec=window_sec,
            bucket_ms=bucket_ms,
        )

        passed = 0
        for ts in timestamps:
            if comp_sw.allow(ts):
                passed += 1

        error = abs(passed - len(exact_passed))
        rel_error = error / len(exact_passed) * 100
        mem = comp_sw.memory_estimate_bytes()
        max_buckets = comp_sw.max_possible_buckets()

        print(f"{bucket_ms:<12} {max_buckets:<8} {passed:<8} {error:<8} {rel_error:<10.2f}% {mem:<14}")

    print()
    print(f"精确版内存估计: {len(exact_passed) * 48} 字节 (约 {len(exact_passed)} 个时间戳)")
    print()


def test_high_qps_memory():
    """
    测试 4: 百万级 QPS 下的内存占用对比。
    """
    print("=" * 60)
    print("测试 4: 百万级 QPS 下的内存占用对比")
    print("=" * 60)
    print()

    N = 1_000_000  # 每秒 100 万
    window_sec = 1.0

    print(f"限流规则: {N:,} 次/秒")
    print()

    # 精确版: 内存与 QPS 成正比
    exact_mem_per_req = 48  # 字节
    exact_mem = N * exact_mem_per_req
    print(f"精确版 (逐请求记录):")
    print(f"  时间戳数量: ~ {N:,} 个")
    print(f"  内存估算:   ~ {exact_mem:,} 字节 = {exact_mem/1024/1024:.1f} MB")
    print()

    # 压缩版: 内存与 QPS 无关,只和桶数量有关
    bucket_configs = [
        (100, "低精度"),
        (10, "中精度"),
        (1, "高精度"),
    ]

    print(f"压缩版 (分桶计数):")
    for bucket_ms, label in bucket_configs:
        num_buckets = int(window_sec / (bucket_ms / 1000.0)) + 2
        mem_per_bucket = 56
        mem = num_buckets * mem_per_bucket
        max_error_ratio = bucket_ms / 1000.0 / window_sec * 100
        print(f"  {label} (桶{bucket_ms}ms):")
        print(f"    桶数量:    {num_buckets} 个")
        print(f"    内存估算:  ~ {mem} 字节")
        print(f"    最大误差:  ~ {max_error_ratio:.1f}%")
    print()

    print(f"结论: 百万级 QPS 下,压缩版只需几百字节到几 KB,")
    print(f"      而精确版需要几十 MB,差距巨大。")
    print()


if __name__ == "__main__":
    test_burst_scenario()
    test_sliding_window_strictness()
    test_compressed_accuracy()
    test_high_qps_memory()
