"""iOS 冒烟：WDA 会话可用。"""

import pytest

pytestmark = [pytest.mark.ios, pytest.mark.smoke, pytest.mark.level0]


def test_ios_smoke(driver):
    """WDA 会话能建立并取到控件树，说明签名与 XCUITest 驱动均可用。"""
    assert driver.session_id
    assert driver.page_source, "未取到控件树，检查 WDA 编译、签名与 appium:app 路径"
