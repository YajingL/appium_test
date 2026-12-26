"""Linux 性能 2 级：连续查询的耗时抖动。"""

import os
import shutil

import pytest

from cases import perf
from platforms.linux import device

pytestmark = [pytest.mark.linux, pytest.mark.performance, pytest.mark.level2]

ROUNDS = int(os.environ.get("APPIUM_PERF_ROUNDS", "10"))
MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "3000"))
MAX_JITTER = float(os.environ.get("APPIUM_PERF_JITTER", "0.5"))


def _query():
    device.get_bluetooth()
    device.get_wlan()


def test_linux_state_query_jitter():
    missing = [tool for tool in ("rfkill", "nmcli") if not shutil.which(tool)]
    if missing:
        pytest.skip(f"缺少命令 {missing}，当前主机不具备该设备级接口")
    values = perf.measure(_query, ROUNDS)
    mean = perf.average(values)
    ratio = perf.jitter_ratio(values)
    assert mean <= MAX_QUERY_MS, f"状态查询平均耗时 {mean:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
    assert ratio <= MAX_JITTER, f"查询抖动 {ratio:.0%} 超过 {MAX_JITTER:.0%}，各次耗时 {[round(v) for v in values]}"
