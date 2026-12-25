from pathlib import Path

from xlsxwriter import Workbook

from ..models import History
from .uigf import Export


def write(path: Path, history: History, export: Export) -> None:
    with Workbook(str(path), {"strings_to_formulas": False, "strings_to_urls": False}) as book:
        title = book.add_format({"bold": True, "bg_color": "#dbd7d3", "border": 1, "align": "left"})
        content = book.add_format(
            {"bg_color": "#ebebeb", "border": 1, "border_color": "#c4c2bf", "align": "left"}
        )
        for pool, records in history.pools():
            sheet = book.add_worksheet(pool.title_cn)
            sheet.set_column(0, 0, 22)
            sheet.set_column(1, 4, 16)
            sheet.write_row(
                0, 0, ["时间", "名称", "类别", "星级", "祈愿类型", "总次数", "保底内"], title
            )
            sheet.freeze_panes(1, 0)
            pity = 0
            for row, w in enumerate(reversed(records), 1):
                pity += 1
                sheet.write_row(
                    row,
                    0,
                    [
                        w.time,
                        w.name,
                        w.item_type,
                        int(w.rank_type),
                        w.gacha_type.title_cn,
                        row,
                        pity,
                    ],
                    content,
                )
                if w.rank_type == "5":
                    pity = 0
            if records:
                for rank, color in ((5, "#bd6932"), (4, "#a256e1"), (3, "#8e8e8e")):
                    style = book.add_format({"color": color, "bold": rank > 3})
                    sheet.conditional_format(
                        1,
                        0,
                        len(records),
                        6,
                        {"type": "formula", "criteria": f"=$D2={rank}", "format": style},
                    )
        raw = book.add_worksheet("原始数据")
        raw.write_row(
            0,
            0,
            [
                "count",
                "gacha_type",
                "id",
                "item_id",
                "item_type",
                "lang",
                "name",
                "rank_type",
                "time",
                "uid",
                "uigf_gacha_type",
            ],
        )
        for row, w in enumerate(export.records, 1):
            raw.write_row(
                row,
                0,
                [
                    w.count,
                    w.gacha_type.value,
                    w.id,
                    w.item_id,
                    w.item_type,
                    w.lang,
                    w.name,
                    w.rank_type,
                    w.time,
                    w.uid,
                    w.uigf_gacha_type.value,
                ],
            )
