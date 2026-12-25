---
name: appium-test
description: 用 Appium 与 Airtest 编写并运行跨平台自动化测试，覆盖 Android、iOS、Windows、Linux。当用户要新增用例、连接设备、编写元素定位、调试启动参数或排查测试失败时使用。不用于手工测试与纯接口测试。
---

# Appium + Airtest 跨平台自动化测试

本项目用两套引擎互补：Appium 负责基于控件树的稳定交互（Android、iOS、Windows），Airtest 负责图像识别与无法取控件树的场景（Android、iOS、Windows、Linux）。

## 分工原则

| 平台 | 首选引擎 | 原因 | 备选 |
| --- | --- | --- | --- |
| Android | Appium + uiautomator2 | 控件定位稳定、支持断言与等待 | Airtest 图像识别兜底 |
| iOS | Appium + XCUITest（WebDriverAgent） | 唯一可用的 iOS 控件树方案，需 macOS 执行机 | Airtest 图像识别兜底 |
| Windows | Appium + Windows Driver（WinAppDriver） | UIA 控件树、可跨窗口定位 | Airtest `Windows:///` + Poco |
| Linux | Airtest / pyatspi / xdotool | Appium 无官方 Linux 驱动 | 自定义 Airtest Device |

同一用例内不要混用两套引擎操作同一控件；图像识别只作为入口跳转或校验快照。

## 目录约定

```text
appium_test/
├── skill.md
├── config/devices.yaml     # 设备与启动参数
├── utils/driver_factory.py # 按平台返回 Appium driver 或 Airtest device
├── pages/<平台>/           # 页面对象，一屏一文件，按平台分目录
├── cases/                  # pytest 用例，test_<平台>_<模块>.py
├── assets/                 # Airtest 截图模板（仅此目录放图片）
└── reports/                # 运行产物，勿提交
```

新增代码放上述目录，不要在 `appium_test/` 根下平铺脚本。`test.py` 仅作手动冒烟入口。

## 环境准备

```bash
pip install Appium-Python-Client pytest airtest pocoui pyyaml
npm i -g appium
appium driver install uiautomator2
appium driver install xcuitest
appium driver install --source=npm appium-windows-driver
appium driver list --installed
```

前置条件不满足时先报告缺什么，不要跳过校验继续跑：

- Android：`adb devices` 能看到设备，`adb shell getprop ro.build.version.release` 返回版本号。
- iOS：必须有 macOS 执行机 + Xcode；模拟器用 `xcrun simctl list devices booted` 确认已启动，真机用 `xcrun xctrace list devices` 能看到 UDID。Windows 开发机不能执行 iOS 用例，只能编排后在 macOS 机器上跑。
- Windows：WinAppDriver 已安装并在 `127.0.0.1:4723`（或独立端口）监听，且已开启开发者模式。
- Linux：`DISPLAY` 存在且可连接 X11；无 GUI 会话时用例直接判定不可执行。

## 启动参数模板

Android：

```python
{"platformName": "Android", "appium:automationName": "UiAutomator2",
 "appium:deviceName": "<serial>", "appium:appPackage": "<pkg>",
 "appium:appActivity": "<activity>", "appium:noReset": True,
 "appium:newCommandTimeout": 120}
```

iOS 模拟器：

```python
{"platformName": "iOS", "appium:automationName": "XCUITest",
 "appium:deviceName": "iPhone 15", "appium:platformVersion": "17.5",
 "appium:app": "<.app 绝对路径>", "appium:noReset": True,
 "appium:newCommandTimeout": 120}
```

iOS 真机在模拟器参数基础上追加 `appium:udid`、`appium:xcodeOrgId`（Team ID）、`appium:xcodeSigningId: iPhone Developer`，并使用已签名的 `.ipa`；首次连接需在设备上手动信任开发者证书，WDA 首轮编译耗时明显，`appium:newCommandTimeout` 加大到 300。

Windows：

```python
{"platformName": "Windows", "appium:automationName": "Windows",
 "appium:app": "<exe 绝对路径>", "appium:deviceName": "WindowsPC"}
```

Airtest 连接串：Android `Android://127.0.0.1:5037/<serial>`，iOS 真机 `iOS://<udid>`（依赖 WebDriverAgent，非 macOS 无法连接），Windows `Windows:///`，Linux 通过自定义 Device 或 `pyatspi` 获取控件，图像识别用 `Template` 指向 `assets/` 下的模板图。

启动参数统一从 `config/devices.yaml` 读取，用例内禁止硬编码 serial、udid、包名、bundle id、exe 路径。

## 编写用例

- 每个用例只验证一个行为，命名 `test_<平台>_<模块>_<行为>`，平台取值 `android` / `ios` / `windows` / `linux`。
- iOS 有独立 bundle id，页面对象按平台拆分时不要复用 Android 的 id 映射；同一业务方法允许在 `pages/<平台>/` 下各实现一份。
- 定位优先 `id` / `accessibility_id`，其次 `xpath` 中稳定的文本或层级；禁止依赖绝对层级和坐标。
- 交互前显式等待：Appium 用 `WebDriverWait` + `expected_conditions`，Airtest 用 `exists()` / `wait()` 后再 `touch()`，禁止 `sleep` 充当同步手段（临时等待 `sleep` 不超过 1 秒需注释原因）。
- 页面对象只暴露业务方法（如 `login(user, pwd)`），断言留在用例层。
- 图片模板放 `assets/`，命名 `<平台>_<页面>_<元素>.png`，分辨率与目标设备一致。

## 执行与产物

```bash
appium server -p 4723 --log appium_test/reports/appium.log   # 另一终端常驻
pytest appium_test/cases -m android -v
pytest appium_test/cases -m ios -v         # 仅在 macOS 执行机运行
pytest appium_test/cases -m windows -v
pytest appium_test/cases -m linux -v
python appium_test/test.py                                    # 冒烟
```

用 `pytest.ini` 或 `pyproject.toml` 注册 `android` / `ios` / `windows` / `linux` 四个 marker，未注册会告警。

失败处理固定要求：抓屏存 `reports/<平台>/<用例名>.png`，附当前页面控件树（Appium `page_source`）或 Airtest log 路径，再抛出原始异常。

## 排查顺序

1. 会话起不来 → 看 Appium 日志里的 capability 报错与设备连通性；Android 检查 `adb devices` 和 uiautomator2 server 安装状态，iOS 检查 WDA 是否编译成功（Xcode 版本、签名配置、`appium:xcodeOrgId`）与 `simctl` 里模拟器是否 booted，Windows 检查 WinAppDriver 进程与端口。
2. 元素找不到 → 打印 `page_source` 或 Airtest `hierarchy`，确认真实属性名；WebView / 自绘控件改用 Airtest 图像识别。
3. 偶发失败 → 先补显式等待或重试单步操作，不要加大全局超时掩盖问题。
4. Linux 无驱动可用 → 不要尝试安装不存在的 Appium Linux driver，改走 `pyatspi` / `xdotool` 或自定义 Airtest Device。
5. iOS 元素定位不准 → 优先 `accessibility_id`（对应控件 `name`）和 `-ios predicate string`，避免 xpath 深层级；WDA 卡住时先 `appium driver run xcuitest reset` 或重启 WebDriverAgent。

## 完成前检查

- 新用例在目标平台实跑通过，失败路径也已覆盖。
- 无硬编码设备参数、坐标、绝对路径。
- `reports/` 未被提交，模板图与断言文案一致。
