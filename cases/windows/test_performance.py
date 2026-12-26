"""Windows 性能：设备级状态查询耗时，PowerShell 起进程较慢，阈值放宽。"""

import os
import time

import pytest

from platforms.windows import device

pytestmark = [pytest.mark.windows, pytest.mark.performance, pytest.mark.level1]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))


def test_windows_state_query_time():
    start = time.perf_counter()
    device.get_bluetooth()
    device.get_wlan()
    elapsed = (time.perf_counter() - start) * 1000
    assert elapsed <= MAX_QUERY_MS, f"状态查询耗时 {elapsed:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
