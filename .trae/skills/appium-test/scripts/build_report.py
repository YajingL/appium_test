#!/usr/bin/env python
"""把 JUnit 结果与设备故障日志聚合成 HTML 报告与 summary.json。

分组维度为「平台 × 类别 × 等级」，每组给出用例数、失败数、成功率，
失败用例附失败原因与失败日志 / 故障截图路径。
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from html import escape
from pathlib import Path

CATEGORY_LABELS = {"smoke": "冒烟", "functional": "功能", "stability": "稳定性", "performance": "性能"}
LEVEL_LABELS = {"level0": "0 级", "level1": "1 级", "level2": "2 级"}


def _label(mapping, key):
    return mapping.get(key, key or "未标注")


def load_results(root):
    """读取 conftest 落盘的 reports/results*.json：每台设备一个文件，多设备并行时合并统计。"""
    paths = sorted(root.glob("results*.json"))
    if not paths:
        raise SystemExit(f"{root} 下没有 results*.json，先跑 pytest（conftest 会在结束时落盘）")
    cases = []
    for path in paths:
        cases.extend(json.loads(path.read_text(encoding="utf-8")))
    return cases


def build_html(summary):
    rows = []
    for group in summary["groups"]:
        bad = " class=\"bad\"" if group["failed"] else ""
        rows.append(
            f"<tr><td>{escape(group['platform'])}</td><td>{escape(group['serial'])}</td>"
            f"<td>{escape(group['category_label'])}</td>"
            f"<td>{escape(group['level_label'])}</td><td>{group['tests']}</td>"
            f"<td>{group['passed']}</td><td{bad}>{group['failed']}</td><td>{group['skipped']}</td>"
            f"<td{bad}>{group['pass_rate']}%</td></tr>"
        )

    blocks = []
    for case in summary["failures"]:
        evidence = "".join(f"<li><code>{escape(path)}</code></li>" for path in case["evidence"]) or "<li>无</li>"
        blocks.append(
            f"<div class=\"fail\"><h3>[{escape(case['platform'])} / {escape(case.get('serial') or 'local')}] "
            f"{escape(case['category_label'])}{escape(case['level_label'])}　{escape(case['name'])}</h3>"
            f"<p><b>失败原因</b>　{escape(case.get('reason') or '未记录')}</p>"
            f"<p><b>失败日志与故障截图</b></p><ul>{evidence}</ul>"
            f"<details><summary>完整堆栈</summary><pre>{escape(case['message'])[:2000]}</pre></details></div>"
        )

    log_items = "".join(
        f"<li><b>{escape(e['platform'])}</b> {escape(str(e['device']))} 崩溃 {e['crash_count']} 条"
        + (f"<br><code>{escape(e['crashes'][0])[:200]}</code>" if e.get("crashes") else "")
        + (f"<br>跳过原因：{escape(e['skipped'])}" if e.get("skipped") else "")
        + f"<br>日志文件：<code>{escape(str(e.get('path', '')))}</code>"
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
pre{{background:#f6f8fa;padding:8px;white-space:pre-wrap}}
.fail{{border-left:4px solid #cf222e;padding-left:12px;margin:16px 0}}
</style></head><body>
<h1>Appium 跨平台测试报告</h1>
<p>生成时间 {escape(summary['generated_at'])}　用例 {summary['totals']['tests']} 条，
通过 {summary['totals']['passed']}，失败 {summary['totals']['failed']}，
跳过 {summary['totals']['skipped']}，成功率 {summary['totals']['pass_rate']}%，
设备日志崩溃 {summary['logs']['crash_total']} 条</p>
<h2>分平台 / 设备 SN / 类别 / 等级结果</h2>
<table><tr><th>平台</th><th>设备 SN</th><th>类别</th><th>等级</th><th>用例</th><th>通过</th><th>失败</th><th>跳过</th><th>成功率</th></tr>
{''.join(rows)}</table>
<h2>失败用例（原因 + 证据路径）</h2>
{''.join(blocks) or "<p>无失败用例</p>"}
<h2>设备故障日志</h2><ul>{log_items}</ul>
</body></html>
"""


def main():
    parser = argparse.ArgumentParser(description="聚合测试结果与设备日志，生成报告")
    parser.add_argument("--reports", default="reports", help="产物根目录，默认 reports")
    args = parser.parse_args()

    root = Path(args.reports).resolve()
    cases = load_results(root)

    groups, failures, totals = {}, [], {"tests": 0, "passed": 0, "failed": 0, "skipped": 0}
    for case in cases:
        serial = case.get("serial") or "local"
        case["serial"] = serial
        key = (case.get("platform", ""), serial, case.get("category", ""), case.get("level", ""))
        stat = groups.setdefault(
            key,
            {"platform": key[0], "serial": key[1], "category": key[2], "level": key[3], "tests": 0,
             "passed": 0, "failed": 0, "skipped": 0},
        )
        stat["tests"] += 1
        totals["tests"] += 1
        if case["status"] == "passed":
            stat["passed"] += 1
            totals["passed"] += 1
        elif case["status"] == "skipped":
            stat["skipped"] += 1
            totals["skipped"] += 1
        else:
            stat["failed"] += 1
            totals["failed"] += 1
            case["category_label"] = _label(CATEGORY_LABELS, case.get("category", ""))
            case["level_label"] = _label(LEVEL_LABELS, case.get("level", ""))
            failures.append(case)

    group_list = []
    for stat in sorted(groups.values(), key=lambda s: (s["platform"], s["serial"], s["category"], s["level"])):
        executed = max(stat["tests"] - stat["skipped"], 1)
        stat["pass_rate"] = round(stat["passed"] * 100 / executed, 1)
        stat["category_label"] = _label(CATEGORY_LABELS, stat["category"])
        stat["level_label"] = _label(LEVEL_LABELS, stat["level"])
        group_list.append(stat)

    logs_summary_path = root / "logs" / "summary.json"
    logs = {"entries": [], "crash_total": 0}
    if logs_summary_path.exists():
        logs = json.loads(logs_summary_path.read_text(encoding="utf-8"))
        logs["crash_total"] = sum(e.get("crash_count", 0) for e in logs.get("entries", []))

    executed = max(totals["tests"] - totals["skipped"], 1)
    totals["pass_rate"] = round(totals["passed"] * 100 / executed, 1)
    report_path = root / "report.html"
    summary = {
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "totals": totals,
        "groups": group_list,
        "failures": failures,
        "logs": logs,
        "report": str(report_path),
    }
    report_path.write_text(build_html(summary), encoding="utf-8")
    summary_path = root / "summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    for group in group_list:
        print(
            f"{group['platform']} {group['serial']} {group['category_label']}测试 {group['level_label']}："
            f"共 {group['tests']} 条，失败 {group['failed']}，成功率 {group['pass_rate']}%"
        )
    print(f"合计 {totals['tests']} 条，失败 {totals['failed']}，成功率 {totals['pass_rate']}%，"
          f"日志崩溃 {logs['crash_total']} 条")
    print(f"报告: {report_path}")
    print(f"摘要: {summary_path}")


if __name__ == "__main__":
    main()
