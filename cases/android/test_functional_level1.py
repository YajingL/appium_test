"""Android 功能 1 级：蓝牙扫描列表可读、WLAN 已连接名称正确、WLAN 能重连。"""

import pytest

from platforms.android import device

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level1]


def test_android_bluetooth_scan_list():
    """打开蓝牙后能读出配对/扫描到的设备列表。"""
    original = device.get_bluetooth()
    try:
        assert device.set_bluetooth(True) is True, "蓝牙未能打开"
        devices = device.bluetooth_bonded_devices()
        assert isinstance(devices, list), f"蓝牙设备列表格式异常：{devices!r}"
        if not devices:
            pytest.skip("当前设备没有已配对蓝牙设备，无法校验扫描结果内容")
        assert all(len(address) == 17 for address in devices), f"设备地址格式异常：{devices}"
    finally:
        device.set_bluetooth(original)


def test_android_wlan_connected_ssid():
    """打开 WLAN 后读到的已连接名称应与系统连接状态一致，且能扫描到网络。"""
    original = device.get_wlan()
    try:
        assert device.set_wlan(True) is True, "WLAN 未能打开"
        status = device.wifi_status()
        assert status["enabled"] is True, f"WLAN 回读未开启：{status}"
        assert status["ssid"], f"未读到已连接 WLAN 名称：{status}"
        assert status["connected"] == status["ssid"], f"连接状态与 WifiInfo 不一致：{status}"
        assert device.wifi_scan_ssids(), "未扫描到任何 WLAN"
    finally:
        device.set_wlan(original)


def test_android_wlan_reconnect():
    """关掉再打开 WLAN，应自动重连回原来的网络。"""
    original = device.get_wlan()
    try:
        device.set_wlan(True)
        target = device.wifi_status()["ssid"]
        if not target:
            pytest.skip("当前未连接任何 WLAN，无法校验重连")
        assert device.wifi_reconnect(target), f"WLAN 未能重连回 {target}"
        assert device.wifi_status()["ssid"] == target, "重连后名称不一致"
    finally:
        device.set_wlan(original)
