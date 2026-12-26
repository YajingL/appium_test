"""iOS UI 级操作：优先 accessibility_id，其次 predicate string。"""

from pathlib import Path

from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.ui import WebDriverWait

WAIT = 15


class IosScreen:
    """iOS 页面对象基类，业务方法在子类里按页面实现。"""

    def __init__(self, driver):
        self.driver = driver
        self.wait = WebDriverWait(driver, WAIT)

    def open(self, bundle_id):
        self.driver.activate_app(bundle_id)
        return self

    def by_accessibility(self, name):
        return self.wait.until(
            ec.presence_of_element_located((AppiumBy.ACCESSIBILITY_ID, name))
        )

    def tap(self, name):
        self.by_accessibility(name).click()
        return name

    def text_of(self, name):
        return self.by_accessibility(name).text

    def screenshot(self, path):
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not self.driver.save_screenshot(str(target)):
            raise RuntimeError(f"截图失败：{target}")
        return target
