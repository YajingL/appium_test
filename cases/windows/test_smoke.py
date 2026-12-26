"""Windows 冒烟：UIA 会话可用。"""

import pytest

pytestmark = [pytest.mark.windows, pytest.mark.smoke, pytest.mark.level0]


def test_windows_smoke(driver):
    """会话能建立并取到 UIA 控件树，说明 WinAppDriver 与应用路径可用。"""
    assert driver.session_id
    assert driver.page_source, "未取到控件树，检查 WinAppDriver 状态与 appium:app 路径"
