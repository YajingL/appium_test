"""Android 功能 0 级：蓝牙与 WLAN 的开关各一条，改完回读并恢复原状态。"""

import pytest

from platforms.android import device

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level0]

TOGGLES = (
    ("蓝牙", device.get_bluetooth, device.set_bluetooth),
    ("WLAN", device.get_wlan, device.set_wlan),
)


@pytest.mark.parametrize(
    "name,getter,setter,target",
    [
        (name, getter, setter, target)
        for name, getter, setter in TOGGLES
        for target in (True, False)
    ],
    ids=["bluetooth_on", "bluetooth_off", "wlan_on", "wlan_off"],
)
def test_android_toggle(name, getter, setter, target):
    """切换到目标状态后回读一致，结束时恢复原值。"""
    original = getter()
    try:
        assert setter(target) is target, f"{name} 切换到 {target} 未生效"
        assert getter() is target, f"{name} 回读状态与目标 {target} 不一致"
    finally:
        setter(original)
