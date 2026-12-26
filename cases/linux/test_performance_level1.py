"""Linux 性能 1 级：连续多次状态查询的平均耗时。"""

import os
import shutil

import pytest

from cases import perf
from platforms.linux import device

pytestmark = [pytest.mark.linux, pytest.mark.performance, pytest.mark.level1]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "3"))
MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "3000"))


def _query():
    device.get_bluetooth()
    device.get_wlan()


def test_linux_state_query_average():
    missing = [tool for tool in ("rfkill", "nmcli") if not shutil.which(tool)]
    if missing:
        pytest.skip(f"缺少命令 {missing}，当前主机不具备该设备级接口")
    mean = perf.average(perf.measure(_query, ROUNDS))
    assert mean <= MAX_QUERY_MS, f"状态查询平均耗时 {mean:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
