"""Linux 性能：设备级状态查询耗时。"""

import os
import shutil
import time

import pytest

from platforms.linux import device

pytestmark = [pytest.mark.linux, pytest.mark.performance, pytest.mark.level1]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "3000"))


def test_linux_state_query_time():
    missing = [tool for tool in ("rfkill", "nmcli") if not shutil.which(tool)]
    if missing:
        pytest.skip(f"缺少命令 {missing}，当前主机不具备该设备级接口")
    start = time.perf_counter()
    device.get_bluetooth()
    device.get_wlan()
    elapsed = (time.perf_counter() - start) * 1000
    assert elapsed <= MAX_QUERY_MS, f"状态查询耗时 {elapsed:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"
