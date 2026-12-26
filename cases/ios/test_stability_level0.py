"""iOS 稳定性 0 级：模拟器启停压测多轮，成功率需达阈值。"""

import os
import shutil

import pytest

from cases.stress import run_rounds
from platforms.ios import device

pytestmark = [pytest.mark.ios, pytest.mark.stability, pytest.mark.level0]

ROUNDS = int(os.environ.get("APPIUM_STRESS_ROUNDS", "10"))
PASS_RATE = float(os.environ.get("APPIUM_STRESS_PASS_RATE", "0.9"))


def test_ios_stability_level0():
    if not shutil.which("xcrun"):
        pytest.skip("非 macOS 主机，没有 xcrun / simctl")
    if not device.booted_udids():
        pytest.skip("没有已启动的 iOS 模拟器，无法压测启停")
    udid = device.booted_udids()[0]

    def boot_once():
        device.shutdown(udid)
        device.boot(udid)
        return udid in device.booted_udids()

    run_rounds({"模拟器启停": boot_once}, ROUNDS, PASS_RATE)
