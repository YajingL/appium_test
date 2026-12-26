"""Linux 稳定性 0 级：蓝牙与 WLAN 开关各压测多轮，成功率需达阈值。"""

import os
import shutil

import pytest

from cases.stress import run_rounds
from platforms.linux import device

pytestmark = [pytest.mark.linux, pytest.mark.stability, pytest.mark.level0]

ROUNDS = int(os.environ.get("APPIUM_STRESS_ROUNDS", "10"))
PASS_RATE = float(os.environ.get("APPIUM_STRESS_PASS_RATE", "0.9"))

ACTIONS = {
    "蓝牙开": lambda: device.set_bluetooth(True) is True,
    "蓝牙关": lambda: device.set_bluetooth(False) is False,
    "WLAN开": lambda: device.set_wlan(True) is True,
    "WLAN关": lambda: device.set_wlan(False) is False,
}


def test_linux_stability_level0():
    missing = [tool for tool in ("rfkill", "bluetoothctl", "nmcli") if not shutil.which(tool)]
    if missing:
        pytest.skip(f"缺少命令 {missing}，当前主机不具备该设备级接口")
    original = {"蓝牙": device.get_bluetooth(), "WLAN": device.get_wlan()}
    try:
        run_rounds(ACTIONS, ROUNDS, PASS_RATE)
    finally:
        device.set_bluetooth(original["蓝牙"])
        device.set_wlan(original["WLAN"])
