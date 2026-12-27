---
name: appium-test
description: 用 Appium 与 Airtest 编写并运行 Android、iOS、Windows、Linux 跨平台自动化测试，用例按平台目录分层为冒烟测试、功能测试、稳定性压力测试、性能测试并划分 0 到 2 级，覆盖元素定位、图像识别、设备级系统接口（如 Android 开关蓝牙与 WLAN）、故障日志采集、分组测试报告与通知推送。当用户要新增或运行用例、只跑某平台某类别某等级、排查测试失败时使用。不用于手工测试与纯接口测试。
---

# Appium + Airtest 跨平台自动化测试

两套引擎互补：Appium 走控件树（Android、iOS、Windows），Airtest 走图像识别与取不到控件树的场景（四平台）。UI 级操作与设备级操作严格分层，设备级一律走系统接口，不模拟点击开关。

多设备：同一平台可配置多台设备，只执行当前在线可识别的 SN，未连接的自动跳过；多台同时跑用 pytest-xdist 并行，同设备用例固定同一 worker；结果、故障截图、故障日志全部按设备 SN 分别呈现与落盘。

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
├── utils/driver_factory.py           # 唯一 driver 出口：按平台返回 Appium driver / Airtest device，含前置校验
├── platforms/<平台>/ui.py            # 通用 UI 能力：拉起、清数据、点击、输入、存在判断、滚动、滑动、截图、图像识别
├── platforms/<平台>/<vendor>_business.py  # 厂商业务（如 honor_business.py / oppo_business.py）：开关文案、文件路径、应用界面操作
├── platforms/<平台>/device.py        # 该平台设备级操作（蓝牙、WLAN 等系统接口）
├── cases/                            # pytest 用例，按平台目录分层
├── assets/                           # Airtest 模板图，仅此目录放图片
└── reports/                          # 产物，勿提交
```

driver 只从 `utils/driver_factory.py` 取，不在用例里直接 `webdriver.Remote`。各平台差异明显，不集中到公共工具里：UI 级放 `platforms/<平台>/ui.py`，设备级放 `platforms/<平台>/device.py`，厂商业务流放 `platforms/<平台>/<vendor>_business.py`（由 `utils/driver_factory.py` 的 `for_vendor()` 路由），四个平台各一套，互不引用。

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

多设备配置：平台段的 `capabilities` 是公共模板，`devices` 列表逐台写 `serial`，差异项写在该设备的 `capabilities` 里覆盖（如 iOS 的 `appium:udid`、不同 `server_url`）：

```yaml
android:
  server_url: http://127.0.0.1:4723
  capabilities: {appium:platformName: Android, appium:automationName: UiAutomator2}
  devices:
    - serial: A59G015913000124
      vendor: honor
    - serial: 3B6F4JE910B8YEEC
      vendor: oppo
      # shareName: 分享面板里这台设备显示的对端名称，不填则用 SN 匹配
```

- `devices` 列表只放基本设备信息：`serial`、`vendor`（honor / oppo，决定 `for_vendor()` 路由到哪个厂商模块）、可选 `shareName`、可选 `capabilities` 覆盖。业务文案与文件路径不写进 yaml，放对应 `platforms/android/<vendor>_business.py`。
- `driver_factory.online_serials(platform)` 用 `adb devices` 过滤出在线设备，只把在线 SN 参数化进用例；配置了 3 台只识别 2 台，就只跑这 2 台，第三台不出现在报告里。
- `get_device(platform, serial)` 返回「公共模板 + 指定 SN 覆盖」的合并视图并注入 `appium:deviceName`（iOS 注入 `appium:udid`）；`create_driver(platform, serial)` 可同时为两台设备各建一个 driver，双机用例靠它并行持有两个会话。
- `device.py` 的设备级函数都接受可选 `serial=`（不传取当前上下文设备）；UI 侧用 `ui.serial_of(driver)` 从会话反解 SN，双机操作时 adb 不会打错设备。
- 不写 `devices` 列表的平台（Windows / Linux 单机）回退为单设备，行为与原来一致。

Airtest 连接串：`Android://127.0.0.1:5037/<serial>`、`iOS://<udid>`、`Windows:///`、Linux 用自定义 Device。

## UI 级操作

每个平台的 `platforms/<平台>/` 分三层，职责不要混：

| 文件 | 职责 | 不该出现的东西 |
| --- | --- | --- |
| `ui.py` | 通用 UI 能力：拉起应用、点击、输入文本、判断元素存在、滚动、滑动、截图、图像识别 | 具体页面的业务文案与流程 |
| `<vendor>_business.py` | 厂商业务动作：设置页导航、关于手机、荣耀车联、荣耀/一加分享与互传 | 断言与 marker |
| `device.py` | 设备级系统接口（adb / simctl / PowerShell / rfkill），含通用 WLAN 连接、清业务数据、基线复位 | UI 交互 |

- Android：`ui.py` 用 xpath 文本或 `content-desc` 定位，滚动用 `mobile: swipeGesture`（`driver.swipe` 已废弃），拉起用 `mobile: startActivity`（客户端 6.x 未暴露 `start_activity`），回桌面用 `mobile: pressKey` 的 `KEYCODE_HOME`；元素在定位后可能被页面重建，`_click` 捕获 `StaleElementReferenceException` 后重新定位再点。
- iOS：`ui.py` 用 `accessibility_id`，其次 `-ios predicate string`。
- Windows：`ui.py` 用 `name` / `automation_id`。
- Linux：`ui.py` 包 Airtest device，`assets/linux_<页面>_<元素>.png` 做图像识别。

定位优先 `id` / `accessibility_id`，其次 xpath 中稳定文本，禁止绝对层级与坐标。交互前显式等待：Appium 用 `WebDriverWait` + `expected_conditions`，Airtest 先 `exists()` / `wait()` 再 `touch()`。`sleep` 只在确有动画余量时用且不超过 1 秒并注释原因。

图像识别是兜底：WebView、自绘控件、跨进程弹窗取不到控件树时才用（`ui.match_image`）。模板图放 `assets/`，命名 `<平台>_<页面>_<元素>.png`，分辨率与目标设备一致；识别阈值默认 0.8，失败时先把当前截图存 `reports/` 再判定。

厂商业务动作只写在 `platforms/android/<vendor>_business.py`，用例用 `for_vendor()` 取到当前设备的厂商模块再组合流程、自己做断言；`ui.py` 与 `device.py` 各厂商共用，换业务不换底层。

## 设备级操作

设备级状态（蓝牙、WLAN、飞行模式、定位、亮度、时间）走系统接口，不点 UI 开关。实现在 `platforms/<平台>/device.py`，函数签名各平台自定但语义一致：`get_bluetooth()` / `set_bluetooth(enable)` / `get_wlan()` / `set_wlan(enable)`。

- Android：`CHANNELS` 表按通道优先级排列，先 `cmd bluetooth_manager` / `cmd wifi set-wifi-enabled enabled|disabled`，回读不符再回退 `svc`；回读统一 `settings get global <key>`，注意 `cmd wifi` 的取值是 `enabled` / `disabled` 而非 `enable` / `disable`。
- iOS 模拟器只做 `simctl` 真实支持的能力（boot、privacy grant、status_bar），蓝牙与 WLAN 直接抛 `NotImplementedError`，不要伪造成功。
- Windows 用 PowerShell 改 `bthserv` 服务与 `netsh interface`，需要管理员权限时先报错退出而不是静默失败。
- Linux 用 `rfkill` / `bluetoothctl` / `nmcli`，回读 `rfkill list bluetooth` 与 `nmcli radio wifi`。

所有 `set_*` 必须回读校验并通过返回值反映最终状态，用例结束的 fixture 里恢复原值。

## 用例分层：平台 × 类别 × 等级

用例按平台建目录，目录内按「类别 + 等级」拆文件，每个用例打三组 marker：平台、类别、等级。三者缺一不可，`cases/conftest.py` 会在收集阶段直接报错。

```text
cases/<平台>/
├── test_smoke.py                  # smoke：设备与驱动基本可用，最短链路
├── test_functional_level0.py      # functional + level0：核心功能点，失败即阻塞
├── test_functional_level1.py      # functional + level1：进阶功能点（含 UI 业务流）
├── test_stability_level0.py       # stability + level0：0 级功能动作多轮压测
├── test_stability_level1.py       # stability + level1：1 级功能动作多轮压测
├── test_performance_level0.py     # performance + level0：核心路径耗时（冷启动、亮屏）
├── test_performance_level1.py     # performance + level1：关键操作耗时（元素查询、开关）
└── test_performance_level2.py     # performance + level2：重复测量平均耗时与抖动
```

等级口径：`level0` 核心链路（失败阻塞发版）、`level1` 进阶链路（不阻塞但需修复）、`level2` 边缘与异常场景（按需执行）。四类（冒烟 / 功能 / 稳定性 / 性能）都要覆盖 0/1/2 的可执行分级，同类同级的用例放进同一个文件，新增用例先想清类别与等级再选文件。

稳定性用例的轮数与阈值走环境变量，默认 100 轮、成功率 90%：`APPIUM_STRESS_ROUNDS`、`APPIUM_STRESS_PASS_RATE`。压测单轮异常计入失败但不中断整轮，最后按最低项判定并打印各项成功率。

性能用例阈值同样可覆盖：`APPIUM_MAX_COLD_START_MS`（默认 5000）、`APPIUM_MAX_WAKE_MS`（默认 2000）、`APPIUM_MAX_QUERY_MS`（元素/状态查询，默认 3000~5000）、`APPIUM_MAX_TOGGLE_MS`（开关耗时，默认 8000）；2 级性能重复次数与抖动上限：`APPIUM_PERF_ROUNDS`（Android 3，其它平台 10）、`APPIUM_PERF_JITTER`（默认 0.5）。

## 用例基线复位

Android 每条用例执行前与结束后都走同一套固定标准：`platforms/android/device.py` 的 `reset_baseline(serial=None)`，由 `cases/conftest.py` 的 autouse fixture `_android_baseline` 自动触发（单机不传 SN 即当前设备）：回桌面 → `pm clear` 业务应用数据 → 关蓝牙并清配对 → 关 WLAN 并清测试网络。新增需要清数据的业务应用，加进 `config/devices.yaml` 的 `android.businessPackages`，不要在用例里写死包名。

多机协同用例（`multi_device` marker）不走自动基线，改用 conftest 的两个通用 fixture，按 SN 逐台执行同一套标准：`baseline_reset`（返回 `device.reset_baseline`，`baseline_reset(sn)` 复位指定设备）、`evidence`（返回 `save_driver_evidence`，`evidence((drv_a, drv_b), "用例名")` 把每台设备的截图与控件树按 SN 落盘）。

`config/devices.yaml` 的 `android.wifiNetworks` 放可连接的网络（`ssid` / `password` / `security`），可配多个：用例按 `ssid` 取密码连接（`device.wifi_network("Xiaomi_46DC")`），需要切换网络时指定另一个 `ssid`。基线只清 `wifiNetworks` 里列出的测试网络，不动用户其它已保存网络。

## Android 参考用例

| 类别 / 等级 | 用例 | 关键断言 |
| --- | --- | --- |
| 冒烟 0 级 | 亮灭屏 | `dumpsys power` 的 `mWakefulness` 灭屏非 Awake、亮屏为 Awake，结束恢复亮屏并解锁 |
| 冒烟 0 级 | 打开设置应用后回桌面 | 启动后焦点在 `com.android.settings`，按 Home 后焦点切走 |
| 冒烟 0 级 | 会话可用 | `session_id` 与 `page_source` 均有值 |
| 功能 0 级 | 开蓝牙 / 关蓝牙 / 开 WLAN / 关 WLAN | `set_*` 返回值与 `settings get global` 回读都等于目标值，`finally` 复原 |
| 功能 1 级 | 蓝牙扫描列表 | 开蓝牙后 `bluetooth_bonded_devices()` 返回可解析地址列表，无配对设备时 skip 并写明原因 |
| 功能 1 级 | WLAN 已连接名称 | 按 `wifiNetworks` 连接后 `WifiInfo: SSID` 与 `Wifi is connected to` 一致，扫描列表非空 |
| 功能 1 级 | WLAN 重连 | 关 WLAN、删连接数据后按配置重连，SSID 不变 |
| 功能 1 级 | 设置页找「关于手机」 | 下拉定位到条目、点击、截图落盘（`reports/android/<SN>/about_phone.png`），前台包名不变 |
| 功能 1 级 | 首次同意荣耀车辆服务 | 设置 → 更多连接 → 荣耀车联 →「同意」→ 权限弹窗「确定」，结束不再显示协议弹窗 |
| 功能 1 级 | 注销荣耀车联服务 | 三个点 → 设置 → 关于 → 停止荣耀车联服务 →「停止服务」，重启后重新要求同意 |
| 功能 1 级 | 注销后需重新同意 | 同意 → 注销 → 再次进入仍弹协议，证明服务确实停止 |
| 稳定性 0 级 | 0 级功能动作各压 N 轮 | 每项成功率 ≥ 90%，最低项不达标即失败并给出各项成功率 |
| 稳定性 1 级 | 1 级功能动作各压 N 轮 | 同上，覆盖蓝牙扫描、WLAN 名称（每轮先按配置连通）、WLAN 重连 |
| 性能 0 级 | 冷启动、亮屏耗时 | `am start -W` 的 `TotalTime`（缺失时取 `WaitTime`）、亮屏耗时不超过阈值 |
| 性能 1 级 | 元素查询、打开蓝牙耗时 | 定位「更多连接」耗时、`set_bluetooth(True)` 耗时不超过阈值 |
| 性能 2 级 | 重复冷启动 / 亮灭屏 | 平均耗时不超过阈值，抖动 `(max-min)/avg` 不超过 `APPIUM_PERF_JITTER` |

设备级用例不请求 `driver` fixture，直接调 `platforms/android/device.py`；UI 级用例通过 `driver` fixture 拿会话，业务流程走 `for_vendor()` 取到的厂商模块。`driver` fixture 会先解锁：PIN 取环境变量 `APPIUM_ANDROID_PIN` 或 `config/devices.yaml` 的 `android.lockscreenPin`，取不到且设备在锁屏时用例 skip 并说明原因，不要伪造通过。

## 执行

```bash
appium server -p 4723 --log reports/appium.log      # 另开终端常驻
pytest cases/android -v                              # 整个平台
pytest cases/android -m functional                   # 某平台的某个类别
pytest cases/android -m level0                       # 某平台的某个等级
pytest cases/android -m "functional and level0"      # 类别 + 等级组合
pytest cases -m "smoke and level0"                   # 跨平台的某类别某等级
pytest cases/android -m "functional and level2"      # 双机互传：honor + oppo 同时在线才执行，缺一台自动 skip
pytest cases/android -m level0 -n 2 --dist loadgroup # 多台在线设备并行（worker 数 = 在线设备数）
```

多机协同用例（如 `cases/android/test_functional_level2.py` 双机互传）打 `multi_device` marker：不按 SN 参数化、一轮只跑一次，conftest 的自动基线复位对它不生效，改用 `baseline_reset` 与 `evidence` 两个通用 fixture 按 SN 逐台复位与留证；双机 driver 用 `create_driver("android", serial=...)` 分别创建，失败时两台各存一份截图与控件树到 `reports/android/<SN>/`。荣耀端链路（荣耀分享开关、图库分享面板）已实测；OPPO 端的开关文案、接收按钮与接收目录需在 OPPO 真机联调后校准 `oppo_business.py` 的常量。

`-m` 可任意组合平台 / 类别 / 等级三组 marker；要精确到单条用例仍用 `-k`。压测前先确认设备在线，稳定性能耗时会改变真实设备状态，本地自检可用 `APPIUM_STRESS_ROUNDS=3` 缩短。

并行约定：`conftest.py` 按在线 SN 参数化用例，并给每条用例打 `xdist_group=<SN>`，`--dist loadgroup` 保证同一台设备的用例在同一 worker 串行执行，不同设备并行互不干扰；`-n` 不超过在线设备数才有意义。并行时各 worker 只写自己的 `reports/results_<SN>.json`，不自动重建报告，跑完后手动执行一次 `build_report.py` 合并（见下文三步）。

用例必须用 `pytest` 执行，不要 `python cases/.../test_xxx.py` 直接跑：`pythonpath = .`（pytest.ini）、marker 校验、`driver` 等 fixture 与结果落盘都依赖 pytest 启动流程，直接跑会报 `ModuleNotFoundError: No module named 'platforms'`。

失败时固定动作：存截图到 `reports/<平台>/<SN>/<用例名>.png`、导出控件树（`driver.page_source`）、设备级失败补 `reports/<平台>/<SN>/<用例名>_device_state.txt`，再抛原始异常。不要吞异常，证据路径会写进报告与通知。

## 跑完三步：日志 → 报告 → 通知

每个平台跑完都要执行，缺一步不算完成。

```bash
# 1. 采集所有已连接设备的故障日志（可一次跑全平台，缺设备的平台记为 skipped 而非失败）
python .trae/skills/appium-test/scripts/collect_logs.py --platform all --out reports
#    单平台：--platform android [--serial <serial>]

# 2. 聚合结果与日志，生成 HTML 报告与 summary.json
python .trae/skills/appium-test/scripts/build_report.py --reports reports
#    产出 reports/report.html、reports/summary.json

# 3. 推送通知（不传渠道则只落盘）
python .trae/skills/appium-test/scripts/notify.py --summary reports/summary.json --dry-run
FEISHU_WEBHOOK=https://open.feishu.cn/open-apis/bot/v2/hook/xxx \
NOTIFY_WEBHOOK=https://example.com/hook \
python .trae/skills/appium-test/scripts/notify.py --summary reports/summary.json
```

脚本契约：

- `cases/conftest.py` 在整轮 pytest 结束时按设备 SN 分别写 `reports/results_<SN>.json`（含 platform/serial/category/level/status/reason/evidence）；串行执行时自动调用 `build_report.py` 重建 `reports/report.html` 与 `reports/summary.json`，报告始终对应当前这一轮结果；并行（pytest -n）时 worker 不重建报告，需手动跑一次 `build_report.py`。`python` 直接跑用例或中途 Ctrl+C 不会刷新报告。
- `collect_logs.py` 对每台在线设备各采一份：`reports/logs/<平台>_<SN>_{logcat,crash,dropbox}.txt` 与 `reports/logs/summary.json`，每项含 `platform`、`device`（SN）、`log_file`、`crash_count`、`crashes`，不可用时写 `skipped` 及原因。Android 的 `crash_count` 取 `logcat -b crash`，全量 logcat 只作上下文留档，不参与计数。
- `build_report.py` 合并 `reports/results*.json` 与 `reports/logs/summary.json`，按「平台 + 设备 SN + 类别 + 等级」分组，写 `reports/summary.json`（`totals`、`groups`、`failures`、`logs`、`report`）与 `reports/report.html`；报告表格有「设备 SN」列，失败块标题带 SN 并附失败原因与证据路径。
- `notify.py` 只读 `reports/summary.json`，缺 webhook 时打印将发送的正文并退出 0，网络失败退出 1 且不回滚报告。

失败用例必须出现在通知正文里，含用例名与首行错误信息；日志里 `crash_count` 大于 0 时在正文顶部标注设备与崩溃条数。

## 排查顺序

1. 会话起不来：看 `reports/appium.log` 的 capability 报错与设备连通性。Android 查 `adb devices` 与 uiautomator2 server 安装状态；iOS 查 WDA 编译、签名与 `simctl` booted；Windows 查 WinAppDriver 进程与端口。
2. 元素找不到：打印 `page_source` 或 Airtest hierarchy 确认真实属性名，再决定改用图像识别。
3. 偶发失败：补显式等待或重试单步，不放宽全局超时。
4. 设备级操作无效：先用同一条命令在终端手动执行，确认权限与通道，再回读状态校验；不要靠猜参数。
5. iOS 定位不准：优先 `accessibility_id` 与 `-ios predicate string`，避免深层 xpath；WDA 卡住先 `appium driver run xcuitest reset`。

## 完成前检查

- 新用例在目标平台实跑通过，失败路径也覆盖；每条用例都带且只带一个平台、类别、等级 marker。
- 无硬编码设备参数、坐标、绝对路径；设备级改动已在 fixture 里复原；锁屏 PIN 从配置或环境变量读，不写死在用例里。
- `collect_logs.py`、`build_report.py`、`notify.py` 三步都跑过，`reports/results_<SN>.json`、`reports/report.html`、`reports/summary.json` 存在，报告分组与失败证据都带设备 SN。
- `reports/`、`.venv*/` 未被提交。
