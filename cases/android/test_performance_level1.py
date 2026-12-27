"""Android 性能 1 级：设置页元素查询耗时、蓝牙开关命令耗时。"""

import os
import time

import pytest

from platforms.android import device, ui
from utils.driver_factory import for_vendor

pytestmark = [pytest.mark.android, pytest.mark.performance, pytest.mark.level1]

MAX_QUERY_MS = int(os.environ.get("APPIUM_MAX_QUERY_MS", "5000"))
MAX_TOGGLE_MS = int(os.environ.get("APPIUM_MAX_TOGGLE_MS", "8000"))


def test_android_settings_query_time(driver):
    # 设置页导航与「更多连接」文案属于厂商布局，从当前设备的厂商业务模块取
    vendor = for_vendor("android")
    vendor.open_settings(driver)
    start = time.perf_counter()
    found = ui.exists(driver, vendor.MORE_CONNECTIONS, timeout=10)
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
