import pytest


@pytest.mark.linux
def test_linux_smoke(airtest_device):
    """Linux 无 Appium 驱动，用 Airtest / pyatspi 确认桌面会话可操作。"""
    resolution = airtest_device.get_current_resolution()
    assert resolution and len(resolution) == 2, "未取到当前分辨率，X11 会话可能不可用"
