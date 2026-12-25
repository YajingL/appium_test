import pytest

from utils.driver_factory import get_device


@pytest.mark.android
def test_android_smoke(driver):
    """会话能建立并取到控件树，说明设备、驱动、应用启动参数均可用。"""
    assert driver.session_id
    capabilities = get_device("android")["capabilities"]
    expected = capabilities.get("appium:appPackage")
    if isinstance(expected, str) and "<" not in expected:
        assert driver.current_package == expected, "前台应用不是配置的 appPackage"
    assert driver.page_source, "未取到控件树，检查 appPackage / appActivity"
