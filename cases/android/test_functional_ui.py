"""Android 功能 1 级（UI 级）：进入设置、下拉找到「关于手机」并点击，最后截图留证。"""

import pathlib

import pytest

from platforms.android.ui import ABOUT_PHONE_LABELS, SettingsScreen

pytestmark = [pytest.mark.android, pytest.mark.functional, pytest.mark.level1]

REPORTS = pathlib.Path(__file__).resolve().parents[2] / "reports"


def test_android_settings_about_phone(driver):
    screen = SettingsScreen(driver).open()

    element = screen.scroll_until(ABOUT_PHONE_LABELS)
    assert element.is_displayed(), "「关于手机」条目已定位但不可见"

    label = screen.tap(ABOUT_PHONE_LABELS)
    assert label in ABOUT_PHONE_LABELS, f"点击的条目名异常：{label}"

    shot = screen.screenshot(REPORTS / "android" / "about_phone.png")
    assert shot.exists() and shot.stat().st_size > 0, f"截图未落盘：{shot}"
    assert driver.current_package == screen.package, "点击后前台应用异常"
