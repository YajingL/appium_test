#!/usr/bin/env python
"""把 JUnit 结果与设备故障日志聚合成 HTML 报告与 summary.json。"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from html import escape
from pathlib import Path
from xml.etree import ElementTree


def parse_junit(path):
    """解析单个 JUnit XML，返回用例结果列表。"""
    platform = path.stem.replace("junit-", "").replace("junit_", "") or "unknown"
    cases = []
    try:
        root = ElementTree.parse(path).getroot()
    except ElementTree.ParseError as exc:
        return platform, cases, f"JUnit 解析失败：{exc}"

    for case in root.iter("testcase"):
        status = "passed"
        message = ""
        for child in case:
            if child.tag in ("failure", "error"):
                status = child.tag
                message = (child.get("message") or child.text or "").strip().splitlines()
                message = message[0] if message else ""
                break
            if child.tag == "skipped":
                status = "skipped"
                break
        cases.append(
            {
                "platform": platform,
                "name": f"{case.get('classname', '')}::{case.get('name', '')}".strip(":"),
                "time": float(case.get("time") or 0),
                "status": status,
                "message": message,
            }
        )
    return platform, cases, None


def build_html(summary):
    rows = []
    for name, stat in summary["platforms"].items():
        rows.append(
            f"<tr><td>{escape(name)}</td><td>{stat['tests']}</td><td>{stat['passed']}</td>"
            f"<td class=\"bad\">{stat['failed']}</td><td>{stat['skipped']}</td></tr>"
        )
    failure_items = "".join(
        f"<li><b>{escape(f['platform'])}</b> {escape(f['name'])}<br><code>{escape(f['message'])[:400]}</code></li>"
        for f in summary["failures"]
    ) or "<li>无失败用例</li>"
    log_items = "".join(
        f"<li><b>{escape(e['platform'])}</b> {escape(str(e['device']))} 崩溃 {e['crash_count']} 条"
        + (f"<br><code>{escape(e['crashes'][0])[:200]}</code>" if e["crashes"] else "")
        + (f"<br>跳过原因：{escape(e['skipped'])}" if e.get("skipped") else "")
        + "</li>"
        for e in summary["logs"]["entries"]
    ) or "<li>未采集到日志</li>"

    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>Appium 跨平台测试报告</title>
<style>
body{{font-family:system-ui,"Microsoft YaHei",sans-serif;margin:32px;color:#1f2328}}
table{{border-collapse:collapse;margin:12px 0 24px}}
th,td{{border:1px solid #d0d7de;padding:6px 14px;text-align:left}}
th{{background:#f6f8fa}}.bad{{color:#cf222e;font-weight:600}}
code{{background:#f6f8fa;padding:1px 4px;border-radius:4px}}
</style></head><body>
<h1>Appium 跨平台测试报告</h1>
<p>生成时间 {escape(summary['generated_at'])}　用例 {summary['totals']['tests']} 个，
通过 {summary['totals']['passed']}，失败 {summary['totals']['failed']}，跳过 {summary['totals']['skipped']}，
设备日志崩溃 {summary['logs']['crash_total']} 条</p>
<h2>分平台结果</h2>
<table><tr><th>平台</th><th>用例</th><th>通过</th><th>失败</th><th>跳过</th></tr>{''.join(rows)}</table>
<h2>失败用例</h2><ul>{failure_items}</ul>
<h2>设备故障日志</h2><ul>{log_items}</ul>
</body></html>
"""


def main():
    parser = argparse.ArgumentParser(description="聚合测试结果与设备日志，生成报告")
    parser.add_argument("--reports", default="reports", help="产物根目录，默认 reports")
    args = parser.parse_args()

    root = Path(args.reports).resolve()
    junit_files = sorted(root.glob("junit-*.xml"))
    if not junit_files:
        raise SystemExit(f"{root} 下没有 junit-*.xml，先跑 pytest --junit-xml=reports/junit-<平台>.xml")

    platforms, failures, parse_errors = {}, [], []
    for path in junit_files:
        platform, cases, error = parse_junit(path)
        if error:
            parse_errors.append(error)
            continue
        stat = platforms.setdefault(platform, {"tests": 0, "passed": 0, "failed": 0, "skipped": 0})
        for case in cases:
            stat["tests"] += 1
            if case["status"] == "passed":
                stat["passed"] += 1
            elif case["status"] == "skipped":
                stat["skipped"] += 1
            else:
                stat["failed"] += 1
                failures.append(case)

    logs_summary_path = root / "logs" / "summary.json"
    logs = {"entries": [], "crash_total": 0}
    if logs_summary_path.exists():
        logs = json.loads(logs_summary_path.read_text(encoding="utf-8"))
        logs["crash_total"] = sum(e.get("crash_count", 0) for e in logs.get("entries", []))

    totals = {
        "tests": sum(s["tests"] for s in platforms.values()),
        "passed": sum(s["passed"] for s in platforms.values()),
        "failed": sum(s["failed"] for s in platforms.values()),
        "skipped": sum(s["skipped"] for s in platforms.values()),
    }
    report_path = root / "report.html"
    summary = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "totals": totals,
        "platforms": platforms,
        "failures": failures,
        "logs": logs,
        "parse_errors": parse_errors,
        "report": str(report_path),
    }
    report_path.write_text(build_html(summary), encoding="utf-8")
    summary_path = root / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"用例 {totals['tests']}，失败 {totals['failed']}，跳过 {totals['skipped']}，日志崩溃 {logs['crash_total']} 条")
    print(f"报告: {report_path}")
    print(f"摘要: {summary_path}")


if __name__ == "__main__":
    main()
