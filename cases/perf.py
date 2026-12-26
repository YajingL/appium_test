"""性能测量的公共统计：重复执行取平均耗时与抖动比例。"""

import time


def measure(action, rounds=1):
    """执行 action 若干次，返回每次耗时（毫秒）列表。"""
    values = []
    for _ in range(rounds):
        start = time.perf_counter()
        action()
        values.append((time.perf_counter() - start) * 1000)
    return values


def average(values):
    return sum(values) / len(values)


def jitter_ratio(values):
    """抖动比例：(最大 - 最小) / 平均，越小越稳定。"""
    mean = average(values)
    if mean <= 0:
        return 0.0
    return (max(values) - min(values)) / mean
