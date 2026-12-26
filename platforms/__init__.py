"""按平台分目录存放 UI 级与设备级接口。

driver / device 仍统一由 utils.driver_factory 创建，这里只放各平台差异大的操作实现：
- <平台>/ui.py     UI 级：元素定位、图像识别、页面动作
- <平台>/device.py 设备级：系统接口，如蓝牙、WLAN 开关
"""

PLATFORMS = ("android", "ios", "windows", "linux")
