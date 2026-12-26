"""Android 设备级用例：蓝牙与 WLAN 的开关走系统接口，每步回读校验。"""

import pytest

from platforms.android import device

TOGGLES = (
    ("蓝牙", device.get_bluetooth, device.set_bluetooth),
    ("WLAN", device.get_wlan, device.set_wlan),
)


@pytest.mark.android
def test_android_bluetooth_and_wlan_toggle():
    """关 → 开往返切换蓝牙与 WLAN，两端都回读校验，结束时恢复原状态。"""
    original = {name: getter() for name, getter, _ in TOGGLES}
    try:
        for name, getter, setter in TOGGLES:
            for target in (False, True):
                assert setter(target) is target, f"{name} 切换到 {target} 未生效"
                assert getter() is target, f"{name} 回读状态与目标 {target} 不一致"
    finally:
        for name, _, setter in TOGGLES:
            setter(original[name])
