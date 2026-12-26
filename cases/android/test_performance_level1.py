"""Android 性能 1 级：设置页元素查询耗时、蓝牙开关命令耗时。"""

import os
import time

import pytest

from platforms.android import business, device, ui

pytestmark = [pytest.mark.android, pytest.mark.performance, pytest.mark.level1]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))
MAX_TOGGLE_MS = int(os.environ.get("APPIUM_MAX_TOGGLE_MS", "8000"))


def test_android_settings_query_time(driver):
    business.open_settings(driver)
    start = time.perf_counter()
    # 「更多连接」是厂商设置页布局差异，文案从当前设备的厂商 business 取
    found = ui.exists(driver, business.for_vendor().MORE_CONNECTIONS, timeout=10)
    elapsed = (time.perf_counter() - start) * 1000
    assert found, "设置首页未找到「更多连接」，无法测量查询耗时"
    assert elapsed <= MAX_QUERY_MS, f"元素查询耗时 {elapsed:.0f}ms，超过阈值 {MAX_QUERY_MS}ms"


def test_android_bluetooth_toggle_time():
    original = device.get_bluetooth()
    try:
        device.set_bluetooth(False)
        start = time.perf_counter()
        device.set_bluetooth(True)
        elapsed = (time.perf_counter() - start) * 1000
        assert elapsed <= MAX_TOGGLE_MS, f"打开蓝牙耗时 {elapsed:.0f}ms，超过阈值 {MAX_TOGGLE_MS}ms"
    finally:
        device.set_bluetooth(original)
