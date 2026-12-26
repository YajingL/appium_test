"""Android 稳定性 0 级：0 级功能动作各重复多轮，成功率需达到阈值。

轮数默认 100，可用环境变量 APPIUM_STRESS_ROUNDS 缩短，仅用于本地快速自检。
"""

import os

import pytest

from cases.stress import run_rounds
from platforms.android import device

pytestmark = [pytest.mark.android, pytest.mark.stability, pytest.mark.level0]

ROUNDS = int(os.environ.get("APPIUM_STRESS_ROUNDS", "100"))
PASS_RATE = float(os.environ.get("APPIUM_STRESS_PASS_RATE", "0.9"))

ACTIONS = {
    "蓝牙开": lambda: device.set_bluetooth(True) is True,
    "蓝牙关": lambda: device.set_bluetooth(False) is False,
    "WLAN开": lambda: device.set_wlan(True) is True,
    "WLAN关": lambda: device.set_wlan(False) is False,
}


def test_android_stability_level0():
    original = {"蓝牙": device.get_bluetooth(), "WLAN": device.get_wlan()}
    try:
        stats = run_rounds(ACTIONS, ROUNDS, PASS_RATE)
        assert len(stats) == len(ACTIONS)
    finally:
        device.set_bluetooth(original["蓝牙"])
        device.set_wlan(original["WLAN"])
