"""Windows UI 级操作：按 name / automation_id 定位 UIA 控件。"""

from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

WAIT = 15


class WindowsScreen:
    """Windows 窗口页面对象基类，业务方法在子类里按窗口实现。"""

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, WAIT)

    def by_name(self, name):
        return self.wait.until(ec.presence_of_element_located((AppiumBy.NAME, name)))

    def by_automation_id(self, automation_id):
        return self.wait.until(
            ec.presence_of_element_located((AppiumBy.ACCESSIBILITY_ID, automation_id))
        )

    def tap(self, name):
        self.by_name(name).click()
        return name

    def screenshot(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self.driver.save_screenshot(str(target)):
            raise RuntimeError(f"截图失败：{target}")
        return target
