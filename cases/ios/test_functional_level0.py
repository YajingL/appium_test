"""iOS 功能 0 级：模拟器启动与关闭（真机的蓝牙 / WLAN 没有可脚本化接口）。"""

import shutil

import pytest

from platforms.ios import device

pytestmark = [pytest.mark.ios, pytest.mark.functional, pytest.mark.level0]


def _ready():
    if not shutil.which("xcrun"):
        pytest.skip("非 macOS 主机，没有 xcrun / simctl")
    if not device.booted_udids():
        pytest.skip("没有已启动的 iOS 模拟器，无法校验启停")


def test_ios_simulator_boot_and_shutdown():
    _ready()
    udid = device.booted_udids()[0]
    device.shutdown(udid)
    assert udid not in device.booted_udids(), f"模拟器 {udid} 关闭失败"

    device.boot(udid)
    assert udid in device.booted_udids(), f"模拟器 {udid} 启动失败"
