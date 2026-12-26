---
name: appium-test
description: 用 Appium 与 Airtest 编写并运行 Android、iOS、Windows、Linux 跨平台自动化测试，覆盖元素定位、图像识别、设备级系统接口（如 Android 开关蓝牙）、故障日志采集、测试报告与通知推送。当用户要新增或运行用例、连接设备、排查测试失败时使用。不用于手工测试与纯接口测试。
---

# Appium + Airtest 跨平台自动化测试

两套引擎互补：Appium 走控件树（Android、iOS、Windows），Airtest 走图像识别与取不到控件树的场景（四平台）。UI 级操作与设备级操作严格分层，设备级一律走系统接口，不模拟点击开关。

## 分工原则

| 平台 | UI 级首选 | 设备级通道 | 备选 |
| --- | --- | --- | --- |
| Android | Appium + uiautomator2 | `adb shell`（`svc`、`cmd`、`settings`、`dumpsys`） | Airtest 图像识别 |
| iOS | Appium + XCUITest（WDA） | `xcrun simctl`（模拟器）；真机蓝牙等无 CLI，需 XCTest 权限 | Airtest 图像识别 |
| Windows | Appium + Windows Driver | PowerShell（服务、`Get-PnpDevice`、`netsh`） | Airtest `Windows:///` + Poco |
| Linux | Airtest / pyatspi | `rfkill`、`bluetoothctl`、`nmcli`、`systemctl` | xdotool |

同一用例内不要用两套引擎操作同一控件。设备级接口的具体命令查 `references/platform-device-apis.md`，不要凭记忆拼参数。

## 目录与环境

```text
appium_test/
├── .trae/skills/appium-test/         # 本技能：SKILL.md + scripts + references
├── config/devices.yaml               # 设备与启动参数，换设备只改这里
├── utils/driver_factory.py           # 按平台返回 Appium driver / Airtest device，含前置校验
├── utils/device_actions.py           # 设备级操作，如蓝牙、WiFi、飞行模式
├── pages/<平台>/                     # 页面对象，一屏一文件
├── cases/                            # pytest 用例，test_<平台>_<模块>.py
├── assets/                           # Airtest 模板图，仅此目录放图片
└── reports/                          # 产物，勿提交
```

```bash
pip install -r requirements.txt
npm i -g appium && appium driver install uiautomator2
```

iOS 需 macOS 执行机 + Xcode；Windows 需 WinAppDriver 与开发者模式；Linux 需可用 X11（`DISPLAY`）。

前置条件不满足先报告缺什么，不要跳过校验继续跑：

- Android：`adb devices` 有在线设备，`adb shell getprop ro.build.version.release` 有返回。
- iOS：`xcrun simctl list devices booted` 有已启动模拟器；真机 `xcrun xctrace list devices` 能看到 UDID。
- Windows：WinAppDriver 在 `config/devices.yaml` 的 `winappdriver_url` 监听。
- Linux：`DISPLAY` 存在且可连。

## 启动参数

统一从 `config/devices.yaml` 读取，用例内禁止硬编码 serial、udid、包名、bundle id、exe 路径。`appium:noReset` 为 true 时补 `appium:forceAppLaunch: true`，否则应用已在后台时不会真正拉起。iOS 真机追加 `udid`、`xcodeOrgId`、`xcodeSigningId`，`newCommandTimeout` 取 300。

Airtest 连接串：`Android://127.0.0.1:5037/<serial>`、`iOS://<udid>`、`Windows:///`、Linux 用自定义 Device。

## UI 级操作

定位优先 `id` / `accessibility_id`，其次 xpath 中稳定文本，禁止绝对层级与坐标。交互前显式等待：Appium 用 `WebDriverWait` + `expected_conditions`，Airtest 先 `exists()` / `wait()` 再 `touch()`。`sleep` 只在确有动画余量时用且不超过 1 秒并注释原因。

图像识别是兜底：WebView、自绘控件、跨进程弹窗取不到控件树时才用。模板图放 `assets/`，命名 `<平台>_<页面>_<元素>.png`，分辨率与目标设备一致；识别阈值默认 0.8，失败时先把当前截图存 `reports/` 再判定。

页面对象只暴露业务方法（如 `login(user, pwd)`），断言留在用例层。

## 设备级操作

设备级状态（蓝牙、WiFi、飞行模式、定位、亮度、时间）走系统接口，不点 UI 开关。实现放 `utils/device_actions.py`，按平台分发，函数签名统一为 `set_bluetooth(platform, enable)` 这类形式，内部读 `config/devices.yaml` 取 serial。

- Android 命令形如 `adb -s <serial> shell svc bluetooth enable`，权限不足时回退 `cmd bluetooth_manager` 或 `settings put`，并把实际生效的通道写进日志。
- iOS 模拟器只能改 `simctl` 暴露的能力；蓝牙此类无接口，直接报「该平台不支持脚本化」，不要伪造成功。
- Windows 用 PowerShell 改服务与设备状态，需要管理员权限时先报错退出而不是静默失败。

改完状态要回读校验（如 `adb shell settings get global bluetooth_on`），并在用例结束的 fixture 里恢复原值。

## 执行

```bash
appium server -p 4723 --log reports/appium.log      # 另开终端常驻
pytest cases -m android -v --junit-xml=reports/junit-android.xml
pytest cases -m ios -v --junit-xml=reports/junit-ios.xml
pytest cases -m windows -v --junit-xml=reports/junit-windows.xml
pytest cases -m linux -v --junit-xml=reports/junit-linux.xml
```

失败时固定动作：存截图到 `reports/<平台>/<用例名>.png`、导出当前控件树（`driver.page_source`）或 Airtest log 路径，再抛原始异常。不要吞异常。

## 跑完三步：日志 → 报告 → 通知

每个平台跑完都要执行，缺一步不算完成。

```bash
# 1. 采集所有已连接设备的故障日志（可一次跑全平台，缺设备的平台记为 skipped 而非失败）
python .trae/skills/appium-test/scripts/collect_logs.py --platform all --out reports
#    单平台：--platform android [--serial <serial>]

# 2. 聚合 JUnit 结果与日志，生成 HTML 报告与 summary.json
python .trae/skills/appium-test/scripts/build_report.py --reports reports
#    产出 reports/report.html、reports/summary.json

# 3. 推送通知（不传渠道则只落盘）
python .trae/skills/appium-test/scripts/notify.py --summary reports/summary.json --dry-run
FEISHU_WEBHOOK=https://open.feishu.cn/open-apis/bot/v2/hook/xxx \
NOTIFY_WEBHOOK=https://example.com/hook \
python .trae/skills/appium-test/scripts/notify.py --summary reports/summary.json
```

脚本契约：

- `collect_logs.py` 写 `reports/logs/<平台>_<设备>_<类型>.txt` 与 `reports/logs/summary.json`，每项含 `platform`、`device`、`log_file`、`crash_count`、`crashes`，不可用时写 `skipped` 及原因。Android 的 `crash_count` 取 `logcat -b crash`，全量 logcat 只作上下文留档，不参与计数。
- `build_report.py` 读 `reports/junit-*.xml` 与 `reports/logs/summary.json`，写 `reports/summary.json`（`totals`、`platforms`、`failures`、`logs`、`report`）与 `reports/report.html`。
- `notify.py` 只读 `reports/summary.json`，缺 webhook 时打印将发送的正文并退出 0，网络失败退出 1 且不回滚报告。

失败用例必须出现在通知正文里，含用例名与首行错误信息；日志里 `crash_count` 大于 0 时在正文顶部标注设备与崩溃条数。

## 排查顺序

1. 会话起不来：看 `reports/appium.log` 的 capability 报错与设备连通性。Android 查 `adb devices` 与 uiautomator2 server 安装状态；iOS 查 WDA 编译、签名与 `simctl` booted；Windows 查 WinAppDriver 进程与端口。
2. 元素找不到：打印 `page_source` 或 Airtest hierarchy 确认真实属性名，再决定改用图像识别。
3. 偶发失败：补显式等待或重试单步，不放宽全局超时。
4. 设备级操作无效：先用同一条命令在终端手动执行，确认权限与通道，再回读状态校验；不要靠猜参数。
5. iOS 定位不准：优先 `accessibility_id` 与 `-ios predicate string`，避免深层 xpath；WDA 卡住先 `appium driver run xcuitest reset`。

## 完成前检查

- 新用例在目标平台实跑通过，失败路径也覆盖。
- 无硬编码设备参数、坐标、绝对路径；设备级改动已在 fixture 里复原。
- `collect_logs.py`、`build_report.py`、`notify.py` 三步都跑过，`reports/report.html` 与 `reports/summary.json` 存在。
- `reports/`、`.venv*/` 未被提交。
