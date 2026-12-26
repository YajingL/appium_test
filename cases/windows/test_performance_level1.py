"""Windows 性能 1 级：连续多次状态查询的平均耗时。"""

import os

import pytest

from cases import perf
from platforms.windows import device

pytestmark = [pytest.mark.windows, pytest.mark.performance, pytest.mark.level1]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "3"))
MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))


def _query():
    device.get_bluetooth()
    device.get_wlan()


def test_windows_state_query_average():
    mean = perf.average(perf.measure(_query, ROUNDS))
    assert mean <= MAX_QUERY_MS, f"状态查询平均耗时 {mean:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
