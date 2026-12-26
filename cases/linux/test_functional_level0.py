"""Linux 功能 0 级：rfkill / nmcli 开关蓝牙与 WLAN，改完回读。"""

import shutil

import pytest

from platforms.linux import device

pytestmark = [pytest.mark.linux, pytest.mark.functional, pytest.mark.level0]

TOGGLES = (
    ("蓝牙", device.get_bluetooth, device.set_bluetooth, ("rfkill", "bluetoothctl")),
    ("WLAN", device.get_wlan, device.set_wlan, ("nmcli",)),
)


@pytest.mark.parametrize(
    "name,getter,setter,tools,target",
    [(name, getter, setter, tools, target) for name, getter, setter, tools in TOGGLES for target in (True, False)],
    ids=["bluetooth_on", "bluetooth_off", "wlan_on", "wlan_off"],
)
def test_linux_toggle(name, getter, setter, tools, target):
    missing = [tool for tool in tools if not shutil.which(tool)]
    if missing:
        pytest.skip(f"缺少命令 {missing}，当前主机不具备该设备级接口")
    original = getter()
    try:
        assert setter(target) is target, f"{name} 切换到 {target} 未生效"
    finally:
        setter(original)
