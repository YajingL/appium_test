#!/usr/bin/env python
"""把 reports/summary.json 推送到飞书群机器人或通用 webhook。

渠道从参数或环境变量读取：FEISHU_WEBHOOK、NOTIFY_WEBHOOK。两者都没有时只打印正文并退出 0。
"""

from __future__ import annotations

import argparse
import json
import os
import urllib.error
import urllib.request
from pathlib import Path


def build_message(summary):
    totals = summary["totals"]
    lines = [
        f"Appium 跨平台测试：共 {totals['tests']} 条用例，失败 {totals['failed']}，"
        f"跳过 {totals['skipped']}，通过 {totals['passed']}，成功率 {totals['pass_rate']}%"
    ]

    for group in summary.get("groups", []):
        lines.append(
            f"- {group['platform']} {group.get('serial', 'local')} {group['category_label']}测试 {group['level_label']}："
            f"共 {group['tests']} 条，失败 {group['failed']}，成功率 {group['pass_rate']}%"
        )

    crash_entries = [e for e in summary.get("logs", {}).get("entries", []) if e.get("crash_count")]
    if crash_entries:
        lines.append("")
        lines.append(f"设备故障日志：崩溃 {summary['logs']['crash_total']} 条")
        for entry in crash_entries[:5]:
            lines.append(f"- {entry['platform']} {entry['device']}：{entry['crash_count']} 条，{entry.get('path', '')}")
    else:
        lines.append("")
        lines.append("设备故障日志：未发现崩溃关键字")

    failures = summary.get("failures", [])
    if failures:
        lines.append("")
        lines.append("失败用例：")
        for case in failures[:10]:
            lines.append(
                f"- [{case['platform']} / {case.get('serial', 'local')}] {case['category_label']}测试 "
                f"{case['level_label']} {case['name']}"
            )
            lines.append(f"  失败原因：{(case.get('reason') or '未记录')[:200]}")
            evidence = "、".join(case.get("evidence") or []) or "无"
            lines.append(f"  失败日志与截图：{evidence}")
        if len(failures) > 10:
            lines.append(f"- 其余 {len(failures) - 10} 个见报告")
    else:
        lines.append("")
        lines.append("无失败用例")

    if summary.get("report"):
        lines.append("")
        lines.append(f"报告：{summary['report']}")
    return "\n".join(lines)


def post_json(url, payload, timeout=15):
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json; charset=utf-8"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = response.read().decode("utf-8", errors="replace")
        return response.status, body


def send_feishu(url, text):
    status, body = post_json(url, {"msg_type": "text", "content": {"text": text}})
    if status != 200:
        return False, f"飞书返回 HTTP {status}: {body[:200]}"
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return True, f"飞书返回非 JSON: {body[:200]}"
    code = payload.get("code", payload.get("StatusCode", 0))
    if code not in (0, None):
        return False, f"飞书返回错误码 {code}: {payload.get('msg', '')}"
    return True, "飞书已发送"


def main():
    parser = argparse.ArgumentParser(description="推送测试报告通知")
    parser.add_argument("--summary", default="reports/summary.json")
    parser.add_argument("--feishu", default=os.environ.get("FEISHU_WEBHOOK", ""))
    parser.add_argument("--webhook", default=os.environ.get("NOTIFY_WEBHOOK", ""))
    parser.add_argument("--dry-run", action="store_true", help="只打印正文，不发请求")
    args = parser.parse_args()

    summary_path = Path(args.summary)
    if not summary_path.exists():
        raise SystemExit(f"缺少 {summary_path}，先跑 build_report.py")

    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    text = build_message(summary)

    if args.dry_run or not (args.feishu or args.webhook):
        print(text)
        if not (args.feishu or args.webhook):
            print("\n未配置 FEISHU_WEBHOOK / NOTIFY_WEBHOOK，仅落盘未推送")
        return

    failed = []
    if args.feishu:
        ok, detail = send_feishu(args.feishu, text)
        print(detail)
        if not ok:
            failed.append("feishu")
    if args.webhook:
        try:
            status, body = post_json(args.webhook, {"text": text, "summary": summary})
            print(f"webhook 返回 HTTP {status}: {body[:200]}")
            if status >= 300:
                failed.append("webhook")
        except urllib.error.URLError as exc:
            print(f"webhook 请求失败：{exc}")
            failed.append("webhook")

    if failed:
        raise SystemExit(f"通知发送失败：{', '.join(failed)}")


if __name__ == "__main__":
    main()
