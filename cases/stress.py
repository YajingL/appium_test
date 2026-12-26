"""稳定性压测的公共轮次执行器。"""


def run_rounds(actions, rounds, pass_rate):
    """逐个动作重复执行 rounds 次，返回成功率；最低项低于阈值即断言失败。"""
    stats = {}
    for name, action in actions.items():
        success = 0
        for _ in range(rounds):
            try:
                if action():
                    success += 1
            except Exception:  # 单轮异常计入失败，不中断整轮压测
                pass
        stats[name] = success / rounds

    detail = "，".join(f"{name} {rate:.0%}" for name, rate in stats.items())
    worst = min(stats.items(), key=lambda item: item[1])
    assert worst[1] >= pass_rate, f"{rounds} 轮成功率未达 {pass_rate:.0%}：{detail}；最低项 {worst[0]}"
    return stats
