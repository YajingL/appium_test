"""iOS 性能 0 级：模拟器列表查询耗时。"""

import os
import shutil

import pytest

from cases import perf
from platforms.ios import device

pytestmark = [pytest.mark.ios, pytest.mark.performance, pytest.mark.level0]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))


def test_ios_state_query_time():
    if not shutil.which("xcrun"):
        pytest.skip("非 macOS 主机，没有 xcrun / simctl")
    elapsed = perf.measure(device.booted_udids, 1)[0]
    assert elapsed <= MAX_QUERY_MS, f"simctl 查询耗时 {elapsed:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
