"""Windows 功能 0 级：蓝牙服务与 WLAN 网卡开关，改完回读；需要管理员权限。"""

import ctypes

import pytest

from platforms.windows import device

pytestmark = [pytest.mark.windows, pytest.mark.functional, pytest.mark.level0]


def _is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


requires_admin = pytest.mark.skipif(not _is_admin(), reason="启停蓝牙服务与网卡需要管理员权限")


@pytest.mark.parametrize("target", [True, False], ids=["bluetooth_on", "bluetooth_off"])
@requires_admin
def test_windows_bluetooth_toggle(target):
    original = device.get_bluetooth()
    try:
        assert device.set_bluetooth(target) is target, f"bthserv 切换到 {target} 未生效"
    finally:
        device.set_bluetooth(original)


@pytest.mark.parametrize("target", [True, False], ids=["wlan_on", "wlan_off"])
@requires_admin
def test_windows_wlan_toggle(target):
    original = device.get_wlan()
    try:
        assert device.set_wlan(target) is target, f"WLAN 网卡切换到 {target} 未生效"
    finally:
        device.set_wlan(original)
