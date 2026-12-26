"""Android 冒烟：亮灭屏、打开应用回到桌面、Appium 会话可用。"""

import pytest

from platforms.android import device
from utils.driver_factory import get_device

pytestmark = [pytest.mark.android, pytest.mark.smoke, pytest.mark.level0]


def test_android_screen_off_and_on():
    """灭屏再亮屏，回读电源状态确认生效；结束后恢复亮屏与解锁，避免把设备留在锁屏。"""
    original = device.is_screen_on()
    try:
        assert device.screen_off() is False, "灭屏未生效，dumpsys power 仍为 Awake"
        assert device.screen_on() is True, "亮屏未生效，dumpsys power 仍非 Awake"
    finally:
        if original:
            device.screen_on()
            device.unlock()


def test_android_launch_app_and_back_to_home():
    """启动设置应用后按 Home 键回到桌面，焦点窗口应切走。"""
    package, activity = device.app_component()
    if not device.unlock():
        pytest.skip("设备处于锁屏且未配置 PIN：设置 APPIUM_ANDROID_PIN 或 devices.yaml 的 lockscreenPin")
    device.adb("shell", "am", "start", "-W", "-n", f"{package}/{activity}")
    assert package in device.current_focus(), f"启动后焦点不在 {package}：{device.current_focus()}"

    focus = device.press_home()
    assert package not in focus, f"按 Home 后仍在 {package}：{focus}"
    assert focus, "按 Home 后未取到焦点窗口"


def test_android_session_smoke(driver):
    """会话能建立并取到控件树，说明设备、驱动、应用启动参数均可用。"""
    assert driver.session_id
    expected = get_device("android")["capabilities"].get("appium:appPackage")
    if isinstance(expected, str) and "<" not in expected:
        assert driver.current_package == expected, "前台应用不是配置的 appPackage"
    assert driver.page_source, "未取到控件树，检查 appPackage / appActivity"
