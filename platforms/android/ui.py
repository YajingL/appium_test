"""Android UI 级操作：控件定位为主，图像识别只作兜底。"""

from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy

from utils.driver_factory import get_device

# 同一入口在不同语言/版本下文案不同，按优先级尝试
ABOUT_PHONE_LABELS = ("关于手机", "About phone")


def _text_xpath(text):
    return f'//*[@text="{text}"]'


class SettingsScreen:
    """设置应用页面对象，只暴露业务方法，断言留在用例层。"""

    def __init__(self, driver):
        self.driver = driver
        capabilities = get_device("android").get("capabilities") or {}
        self.package = capabilities.get("appium:appPackage", "com.android.settings")
        self.activity = capabilities.get("appium:appActivity")

    def open(self):
        if self.activity:
            # Appium-Python-Client 6.x 未暴露 start_activity，用 uiautomator2 的 mobile 命令
            self.driver.execute_script(
                "mobile: startActivity", {"component": f"{self.package}/{self.activity}"}
            )
        else:
            self.driver.activate_app(self.package)
        return self

    def is_visible(self, text):
        return bool(self.driver.find_elements(AppiumBy.XPATH, _text_xpath(text)))

    def _swipe_up(self):
        """uiautomator2 只认 swipeGesture，driver.swipe 已废弃。"""
        size = self.driver.get_window_size()
        self.driver.execute_script(
            "mobile: swipeGesture",
            {
                "left": 0,
                "top": int(size["height"] * 0.3),
                "width": size["width"],
                "height": int(size["height"] * 0.5),
                "direction": "up",
                "percent": 0.6,
            },
        )

    def scroll_until(self, labels, max_swipes=6):
        """逐屏下拉直到目标条目可见，找不到则明确报错。"""
        for _ in range(max_swipes):
            for label in labels:
                if self.is_visible(label):
                    return self.driver.find_element(AppiumBy.XPATH, _text_xpath(label))
            self._swipe_up()
        raise AssertionError(f"下拉 {max_swipes} 次仍未找到 {labels}")

    def tap(self, labels):
        for label in labels:
            if self.is_visible(label):
                self.driver.find_element(AppiumBy.XPATH, _text_xpath(label)).click()
                return label
        self.scroll_until(labels).click()
        return labels[0]

    def screenshot(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self.driver.save_screenshot(str(target)):
            raise RuntimeError(f"截图失败：{target}")
        return target
