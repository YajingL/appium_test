# Appium 环境自动安装及启动脚本 (PowerShell) - 修复版
# 功能：检查 Node.js, Appium, 驱动程序，并自动启动 Appium Server
# 设置编码，防止中文乱码
$OutputEncoding = [System.Text.Encoding]::UTF8
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

function Write-Log {
    param(
        [string]$message,
        [string]$type = "Info"
    )
    $color = "White"
    if ($type -eq "Error") { $color = "Red" }
    elseif ($type -eq "Success") { $color = "Green" }
    elseif ($type -eq "Warning") { $color = "Yellow" }
    Write-Host "[$type] $message" -ForegroundColor $color
}

# 失败时不要闪退：先打印原因并等回车，避免窗口直接关闭看不到错误
function Wait-Exit {
    # 非交互场景（计划任务、管道调用）没有 stdin，直接跳过等待
    if (-not [Console]::IsInputRedirected) {
        Read-Host "按回车键关闭窗口"
    }
}

function Stop-Script {
    param(
        [string]$message
    )
    Write-Log -message $message -type "Error"
    Wait-Exit
    exit 1
}

# 1. 检查 Node.js 是否安装
Write-Log -message "正在检查 Node.js 环境..." -type "Info"
if (!(Get-Command node -ErrorAction SilentlyContinue)) {
    Stop-Script "未检测到 Node.js，请先前往 https://nodejs.org/ 下载并安装。"
} else {
    $nodeVersion = node -v
    Write-Log -message "Node.js 已安装: $nodeVersion" -type "Success"
}

# 2. 检查 npm 是否可用
if (!(Get-Command npm -ErrorAction SilentlyContinue)) {
    Stop-Script "未检测到 npm，请检查 Node.js 安装是否完整。"
}

# 3. 检查 Appium 是否安装 (支持 Appium 2.x)
Write-Log -message "正在检查 Appium 安装情况..." -type "Info"
$appiumInstalled = $false

# ✅ 修复：使用 -ErrorAction Stop + 简化 try-catch，避免在 try 内嵌套复杂逻辑
$checkResult = appium -v 2>$null
if ($checkResult) {
    Write-Log -message "检测到已安装 Appium 版本: $checkResult" -type "Success"
    $appiumInstalled = $true
}

if (-not $appiumInstalled) {
    Write-Log -message "未检测到 Appium，准备开始安装..." -type "Warning"
    Write-Log -message "正在通过 npm 安装 Appium (最新版)..." -type "Info"
    npm install -g appium
    if ($LASTEXITCODE -eq 0) {
        Write-Log -message "Appium 安装成功！" -type "Success"
    } else {
        Stop-Script "Appium 安装失败，请检查网络连接或运行权限。"
    }
}

# 4. 检查 Appium 驱动 (Appium 2.x 必须手动安装驱动)
Write-Log -message "正在检查 Appium 驱动程序 (uiautomator2)..." -type "Info"
$drivers = appium driver list --installed 2>&1
if ($drivers -match "uiautomator2") {
    Write-Log -message "检测到 uiautomator2 驱动已安装。" -type "Success"
} else {
    Write-Log -message "未检测到 uiautomator2 驱动，正在尝试安装..." -type "Warning"
    appium driver install uiautomator2
    if ($LASTEXITCODE -eq 0) {
        Write-Log -message "uiautomator2 驱动安装成功！" -type "Success"
    } else {
        Write-Log -message "驱动安装失败，可能需要手动安装。" -type "Warning"
    }
}

# 5. 检查 ANDROID_HOME（Appium 启动 Android 会话必需，缺了会直接报错）
Write-Log -message "正在检查 ANDROID_HOME..." -type "Info"
if ($env:ANDROID_HOME) {
    Write-Log -message "ANDROID_HOME 已设置: $env:ANDROID_HOME" -type "Success"
} else {
    $adbCmd = Get-Command adb -ErrorAction SilentlyContinue
    if ($adbCmd) {
        $sdkRoot = Split-Path (Split-Path $adbCmd.Source -Parent) -Parent
        if (Test-Path (Join-Path $sdkRoot "platform-tools")) {
            $env:ANDROID_HOME = $sdkRoot
            $env:ANDROID_SDK_ROOT = $sdkRoot
            Write-Log -message "未检测到 ANDROID_HOME，按 adb 位置推断为: $sdkRoot" -type "Warning"
        }
    }
    if (-not $env:ANDROID_HOME) {
        Stop-Script "未检测到 ANDROID_HOME，请先安装 Android SDK 并设置该环境变量。"
    }
}

# 6. 检查端口占用（已有 Appium 在跑时直接启动会报错并立刻退出，导致窗口闪退）
Write-Log -message "正在检查 4723 端口..." -type "Info"
$busyPort = Get-NetTCPConnection -LocalPort 4723 -State Listen -ErrorAction SilentlyContinue
if ($busyPort) {
    Stop-Script "4723 端口已被占用（PID: $(($busyPort | Select-Object -First 1).OwningProcess)），请先停止已有 Appium 进程或换端口启动。"
}
Write-Log -message "4723 端口空闲。" -type "Success"

# 7. 启动 Appium Server
Write-Log -message "------------------------------------------" -type "Success"
Write-Log -message "环境准备就绪，正在启动 Appium Server..." -type "Success"
Write-Log -message "提示: 按 Ctrl+C 可以停止服务。" -type "Warning"
Write-Log -message "------------------------------------------" -type "Success"

# 启动 appium 并保持控制台打开；异常退出时暂停，避免窗口闪退
appium
Write-Log -message "Appium 已退出（退出码 $LASTEXITCODE）。" -type "Warning"
Wait-Exit