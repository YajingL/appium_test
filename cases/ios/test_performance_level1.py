"""iOS 性能 1 级：连续多次状态查询的平均耗时。"""

import os
import shutil

import pytest

from cases import perf
from platforms.ios import device

pytestmark = [pytest.mark.ios, pytest.mark.performance, pytest.mark.level1]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "3"))
MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))


def test_ios_state_query_average():
    if not shutil.which("xcrun"):
        pytest.skip("非 macOS 主机，没有 xcrun / simctl")
    values = perf.measure(device.booted_udids, ROUNDS)
    mean = perf.average(values)
    assert mean <= MAX_QUERY_MS, f"simctl 平均查询耗时 {mean:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
