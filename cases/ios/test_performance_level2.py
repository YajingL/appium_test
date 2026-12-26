"""iOS 性能 2 级：连续查询的耗时抖动，检查查询链路是否稳定。"""

import os
import shutil

import pytest

from cases import perf
from platforms.ios import device

pytestmark = [pytest.mark.ios, pytest.mark.performance, pytest.mark.level2]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "10"))
MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))
MAX_JITTER = float(os.environ.get("APPIUM_PERF_JITTER", "0.5"))


def test_ios_state_query_jitter():
    if not shutil.which("xcrun"):
        pytest.skip("非 macOS 主机，没有 xcrun / simctl")
    values = perf.measure(device.booted_udids, ROUNDS)
    mean = perf.average(values)
    ratio = perf.jitter_ratio(values)
    assert mean <= MAX_QUERY_MS, f"simctl 平均查询耗时 {mean:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
    assert ratio <= MAX_JITTER, f"查询抖动 {ratio:.0%} 超过 {MAX_JITTER:.0%}，各次耗时 {[round(v) for v in values]}"
