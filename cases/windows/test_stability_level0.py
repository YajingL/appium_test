"""Windows 稳定性 0 级：蓝牙服务与 WLAN 网卡开关各压测多轮，成功率需达阈值。"""

import ctypes
import os

import pytest

from cases.stress import run_rounds
from platforms.windows import device

pytestmark = [pytest.mark.windows, pytest.mark.stability, pytest.mark.level0]

ROUNDS = int(os.environ.get("APPIUM_STRESS_ROUNDS", "10"))
PASS_RATE = float(os.environ.get("APPIUM_STRESS_PASS_RATE", "0.9"))

ACTIONS = {
    "蓝牙开": lambda: device.set_bluetooth(True) is True,
    "蓝牙关": lambda: device.set_bluetooth(False) is False,
    "WLAN开": lambda: device.set_wlan(True) is True,
    "WLAN关": lambda: device.set_wlan(False) is False,
}


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


@pytest.mark.skipif(not _is_admin(), reason="启停蓝牙服务与网卡需要管理员权限")
def test_windows_stability_level0():
    try:
        device.get_bluetooth()
    except Exception as exc:  # 无管理员权限或服务不存在，属于环境问题
        pytest.skip(f"Windows 设备级接口不可用：{exc}")
    original = {"蓝牙": device.get_bluetooth(), "WLAN": device.get_wlan()}
    try:
        run_rounds(ACTIONS, ROUNDS, PASS_RATE)
    finally:
        device.set_bluetooth(original["蓝牙"])
        device.set_wlan(original["WLAN"])
