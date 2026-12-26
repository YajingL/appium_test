"""Android 通用 UI 能力：拉起应用、清理业务数据、点击、输入、判断存在、滚动、滑动、截图、图像识别。

这里不放任何具体业务页面知(哪个页面有哪些按钮属于 platforms/android/business.py)
用例只通过 business.py 组合业务动作，本模块保持通用可复用。
"""

import time
from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy

HOME_KEYCODE = 3


def labels_of(value):
    """允许传单个文本或文本元组，统一成元组。"""
    return (value,) if isinstance(value, str) else tuple(value)


def xpath_of(value, desc=False, contains=False):
    attribute = "content-desc" if desc else "text"
    if contains:
        # 开关类控件的描述常带状态后缀（如「荣耀分享,已关闭」），需要模糊匹配
        condition = " or ".join(f'contains(@{attribute},"{label}")' for label in labels_of(value))
    else:
        condition = " or ".join(f'@{attribute}="{label}"' for label in labels_of(value))
    return f"//*[{condition}]"


def _wait(driver, value, desc=False, timeout=0, contains=False):
    """在 timeout 内反复查找，返回元素列表（找不到返回空列表，判断交给调用方）。"""
    path = xpath_of(value, desc, contains)
    deadline = time.time() + timeout
    while True:
        found = driver.find_elements(AppiumBy.XPATH, path)
        if found or time.time() >= deadline:
            return found
        time.sleep(0.5)


# ---------- 拉起与清理 ----------

def launch(driver, package, activity=None):
    """拉起应用：优先用 startActivity 指定入口页，避免落到应用首页的其它分支。"""
    if activity:
        driver.execute_script("mobile: startActivity", {"component": f"{package}/{activity}"})
    else:
        driver.activate_app(package)
    return package


def clear_business_data():
    """清理配置里所有业务应用的数据，返回被清理的包名列表。"""
    from platforms.android import device

    return [package for package in device.business_packages() if device.clear_app_data(package)]


def home(driver):
    """回到桌面。"""
    driver.execute_script("mobile: pressKey", {"keycode": HOME_KEYCODE})


def serial_of(driver):
    """从 driver 的 capabilities 取这台会话绑定的设备 SN，双机场景下 adb 不会打错设备。"""
    return (driver.capabilities or {}).get("appium:deviceName")


def open_control_center(driver):
    """下拉控制中心（快捷开关面板），开关文案由厂商 business 负责。"""
    from platforms.android import device

    device.adb("shell", "cmd", "statusbar", "expand-settings", serial=serial_of(driver))


def expand_notifications(driver):
    """展开通知栏（部分机型文件接收请求只出现在通知里）。"""
    from platforms.android import device

    device.adb("shell", "cmd", "statusbar", "expand-notifications", serial=serial_of(driver))


# ---------- 定位与操作 ----------

def exists(driver, value, desc=False, timeout=0, contains=False):
    return bool(_wait(driver, value, desc=desc, timeout=timeout, contains=contains))


def scroll_to(driver, value, desc=False, max_swipes=6, timeout=2, direction="up", contains=False):
    """逐步滑动直到目标可见，返回元素；找不到抛 AssertionError。"""
    for _ in range(max_swipes + 1):
        found = _wait(driver, value, desc=desc, timeout=timeout, contains=contains)
        if found:
            return found[0]
        swipe(driver, direction)
    raise AssertionError(f"滑动 {max_swipes} 次仍未找到 {labels_of(value)}")


def _click(driver, value, desc=False, timeout=3, attempts=3, contains=False):
    """点击并返回被点元素的文案。页面会在定位后重建，stale 时重新定位再点。"""
    fallback = labels_of(value)[0]
    for _ in range(attempts):
        found = _wait(driver, value, desc=desc, timeout=timeout, contains=contains)
        if not found:
            raise AssertionError(f"页面上找不到可点击的 {labels_of(value)}")
        for element in found:
            try:
                text = element.text or element.get_attribute("content-desc") or fallback
                element.click()
                return text
            except __import__('selenium.common.exceptions', fromlist=['StaleElementReferenceException']).StaleElementReferenceException:
                continue
    raise AssertionError(f"元素反复失效，无法点击 {labels_of(value)}")


def tap(driver, value, desc=False, max_swipes=0, timeout=3, contains=False):
    """点击文本（或描述）对应的元素，返回实际点击的文案。"""
    if max_swipes:
        scroll_to(driver, value, desc=desc, max_swipes=max_swipes, timeout=timeout, contains=contains)
    return _click(driver, value, desc=desc, timeout=timeout, contains=contains)


def input_text(driver, text, value=None, desc=False, timeout=3):
    """把文本输入到指定控件；不传控件则输入到当前聚焦的输入框。"""
    if value is None:
        driver.switch_to.active_element.send_keys(text)
        return text
    found = _wait(driver, value, desc=desc, timeout=timeout)
    if not found:
        raise AssertionError(f"找不到输入框 {labels_of(value)}")
    found[0].send_keys(text)
    return text


def swipe(driver, direction="up", percent=0.6):
    """按方向滑动半屏左右，direction 取 up/down/left/right。"""
    size = driver.get_window_size()
    width, height = size["width"], size["height"]
    if direction in ("up", "down"):
        area = {"left": 0, "top": int(height * 0.3), "width": width, "height": int(height * 0.5)}
    else:
        area = {"left": int(width * 0.2), "top": int(height * 0.3), "width": int(width * 0.6), "height": int(height * 0.4)}
    driver.execute_script("mobile: swipeGesture", {**area, "direction": direction, "percent": percent})


def screenshot(driver, path):
    """截图落盘，返回文件路径。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    if not driver.save_screenshot(str(target)):
        raise RuntimeError(f"截图失败：{target}")
    return target


def match_image(airtest_device, image, threshold=0.8):
    """图像识别兜底：返回匹配位置，未匹配到返回 None。"""
    from airtest.core.cv import Template

    return airtest_device.match_in(Template(str(image), threshold=threshold))
