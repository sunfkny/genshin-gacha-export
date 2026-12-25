from collections import Counter
from datetime import datetime
from html import escape

from ..models import Banner, History, Wishes


def percent(count: int, total: int) -> str:
    return f"{round(count * 100 / total, 2)}%" if total else "0.0%"


def tooltip(items: Counter[str]) -> str:
    return escape("\n".join(f"{name}x{n}" for name, n in items.items()))


def banner_html(pool: Banner, records: Wishes) -> str:
    total = len(records)
    start = f" 开始于 {records[-1].time}" if records else ""
    rows = []
    history = ""
    for rank in ("5", "4", "3"):
        hits = [(i, w) for i, w in enumerate(reversed(records), 1) if w.rank_type == rank]
        items = Counter(w.name for _, w in hits)
        last = hits[-1][0] if hits else 0
        n = len(hits)
        rate = percent(n, last) if rank != "3" else ""
        pity = str(total - last) if rank != "3" else ""
        rows.append(
            f'<tr><td>{rank}星</td><td title="{tooltip(items)}">{n}</td><td>{percent(n, total)}</td><td>{rate}</td><td>{pity}</td></tr>'
        )
        if rank == "5" and hits:
            previous = 0
            names = []
            for index, wish in hits:
                names.append(f"{escape(wish.name)}@{index - previous}")
                previous = index
            history = (
                f"<p>5星平均出货次数: {round(last / n, 2)}<br>5星历史记录: {' '.join(names)}</p>"
            )
    types = Counter(f"{w.rank_type}星{w.item_type}" for w in records)
    return f"""<section><h2>{pool.title_cn}<small>{start}</small></h2>
    <table><thead><tr><th>星级</th><th>数量</th><th>基础概率</th><th>综合概率</th><th>距上次</th></tr></thead>
    <tbody>{"".join(rows)}<tr><td>总计</td><td title="{tooltip(types)}">{total}</td><td colspan="3"></td></tr></tbody></table>{history}</section>"""


def render(history: History, now: datetime) -> str:
    body = "".join(banner_html(pool, records) for pool, records in history.pools())
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>原神抽卡记录导出工具 抽卡报告</title>
<style>
body{{font:16px/1.6 system-ui;color:#24292e;margin:2rem}}
main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,32rem),1fr));gap:2rem}}
section{{overflow:auto}}small{{font-size:12px;font-weight:400}}
table{{border-collapse:collapse;white-space:nowrap}}td,th{{border:1px solid #dfe2e5;padding:6px 13px}}
tr:nth-child(even){{background:#f6f8fa}}[title],details{{cursor:pointer}}
</style></head><body><h1>原神抽卡记录导出工具 抽卡报告</h1>
导出时间: {now:%Y-%m-%d %H:%M:%S}
<details open><summary>UID（点击显示或隐藏）</summary>{history.uid}</details>
基础概率 = 物品数 / 总数<br>综合概率 = 物品数 / (总数 - 距上次)
<main>{body}</main></body></html>"""
