"""Windows 性能 0 级：设备级状态查询耗时，PowerShell 起进程较慢，阈值放宽。"""

import os

import pytest

from cases import perf
from platforms.windows import device

pytestmark = [pytest.mark.windows, pytest.mark.performance, pytest.mark.level0]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))


def _query():
    device.get_bluetooth()
    device.get_wlan()


def test_windows_state_query_time():
    values = perf.measure(_query, 1)
    assert values[0] <= MAX_QUERY_MS, f"状态查询耗时 {values[0]:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
