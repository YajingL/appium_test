"""Android 稳定性 1 级：1 级功能动作各重复多轮，成功率需达到阈值。

轮数默认 100，可用环境变量 APPIUM_STRESS_ROUNDS 缩短，仅用于本地快速自检。
"""

import os

import pytest

from cases.stress import run_rounds
from platforms.android import business, device

pytestmark = [pytest.mark.android, pytest.mark.stability, pytest.mark.level1]

ROUNDS = int(os.environ.get("APPIUM_STRESS_ROUNDS", "100"))
PASS_RATE = float(os.environ.get("APPIUM_STRESS_PASS_RATE", "0.9"))


def _scan_once():
    device.set_bluetooth(True)
    devices = device.bluetooth_bonded_devices()
    return isinstance(devices, list)


def _ssid_once():
    """基线复位会清掉测试网络，每轮先按配置连上再校验名称。"""
    network = device.wifi_network()
    if device.wifi_status()["ssid"] != network["ssid"]:
        business.connect_configured_wifi(network["ssid"])
    status = device.wifi_status()
    return status["ssid"] == network["ssid"] and status["connected"] == status["ssid"]


def _reconnect_once():
    """清掉连接数据后重连，校验能回到配置网络的名称。"""
    network = device.wifi_network()
    device.set_wlan(False)
    device.wifi_forget([network["ssid"]])
    return device.wifi_connect(network["ssid"], network.get("password"), network.get("security", "wpa2"), timeout=20)


ACTIONS = {
    "蓝牙扫描列表": _scan_once,
    "WLAN名称": _ssid_once,
    "WLAN重连": _reconnect_once,
}


def test_android_stability_level1():
    original = {"蓝牙": device.get_bluetooth(), "WLAN": device.get_wlan()}
    try:
        run_rounds(ACTIONS, ROUNDS, PASS_RATE)
    finally:
        device.set_bluetooth(original["蓝牙"])
        device.set_wlan(original["WLAN"])
