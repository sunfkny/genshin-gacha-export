import json
import re
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from genshin_gacha_export.app import export
from genshin_gacha_export.config import Config
from genshin_gacha_export.exports import report, uigf
from genshin_gacha_export.models import Banner, History, Rank, Wish
from genshin_gacha_export.storage import archive, merge_records, save_history


def wish(identifier: str, rank: Rank = "3") -> Wish:
    return Wish(
        uid="123",
        id=identifier,
        time="2024-03-01 10:11:12",
        name="<测试>",
        item_type="角色",
        rank_type=rank,
        gacha_type=Banner.CHARACTER_SECOND,
    )


def sample() -> History:
    return History(uid="123", logs={Banner.CHARACTER: (wish("10"), wish("9", "5"), wish("8", "4"))})


def test_same_second() -> None:
    local = (wish("9"),)
    fetched = (wish("10"), wish("10"), wish("9"))
    result = merge_records(local, fetched)
    assert result == (wish("10"), wish("9"))
    assert merge_records(result, fetched) == result


def test_legacy_multiplicity() -> None:
    old = (wish(""), wish(""))
    fetched = (wish("3"), wish("2"), wish("1"))
    result = merge_records(old, fetched)
    assert len(result) == 3
    assert merge_records(result, fetched) == result


def test_history_roundtrip() -> None:
    history = sample()
    raw = history.model_dump_json()
    assert '"gacha-log"' in raw and '"gacha-type"' in raw
    assert History.model_validate_json(raw) == history


@pytest.mark.parametrize("change", ['"rank_type":"6"', '"uid":"456"', '"gacha_type":"302"'])
def test_invalid_records(change: str) -> None:
    raw = sample().model_dump_json()
    key = change.split(":")[0]

    with pytest.raises(ValidationError):
        History.model_validate_json(re.sub(key + r':"\d+"', change, raw, count=1))


def test_corrupt_history_preserved(tmp_path: Path) -> None:
    path = tmp_path / "gachaData-123.json"
    path.write_bytes(b"{")
    with pytest.raises(ValidationError):
        save_history(tmp_path, sample(), "1")
    assert path.read_bytes() == b"{"


def test_archive_collision(tmp_path: Path) -> None:
    path = tmp_path / "gachaData-123-1.json"
    path.write_bytes(b"a")
    archive(tmp_path)
    path.write_bytes(b"b")
    archive(tmp_path)
    assert path.read_bytes() == b"b"
    assert (tmp_path / "archive" / path.name).read_bytes() == b"a"


def test_exports(tmp_path: Path) -> None:
    data = sample()
    before = data.model_dump_json()
    export(tmp_path, Config(show_report=False, update_items=False), data)
    with ZipFile(next(tmp_path.glob("gacha-export-*.xlsx"))) as book:
        assert book.testzip() is None
        assert "原始数据" in book.read("xl/workbook.xml").decode()
        sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet3.xml"))
        assert sheet.findtext(".//{*}c[@r='G3']/{*}v") == "2"
        assert sheet.findtext(".//{*}c[@r='G4']/{*}v") == "1"
    doc = json.loads(next(tmp_path.glob("uigf-gacha-data-*.json")).read_bytes())
    assert [w["id"] for w in doc["hk4e"][0]["list"]] == ["8", "9", "10"]
    assert doc["hk4e"][0]["list"][0]["uigf_gacha_type"] == "301"
    html = report.render(data, datetime.now())
    assert "&lt;测试&gt;@2" in html and "<测试>" not in html
    assert data.model_dump_json() == before


def test_synthetic_ids() -> None:
    history = History(uid="123", logs={Banner.CHARACTER: (wish(""), wish("1000000000000000001"))})
    assert [w.id for w in uigf.convert(history, datetime.now()).records] == [
        "1000000000000000001",
        "1000000000000000002",
    ]


def test_config(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_bytes(b'{"FLAG_AUTO_ARCHIVE":false,"custom":42}')
    settings = Config.load(path)
    assert not settings.auto_archive and Config().auto_archive
    settings.save(path)
    saved = json.loads(path.read_bytes())
    assert saved["custom"] == 42 and saved["FLAG_USE_CAPTURE_BINARY"] == "CaptureApp.exe"
    with pytest.raises(ValidationError):
        Config.model_validate_json('{"FLAG_CHECK_UPDATE":"false"}')


def test_migrate_history(tmp_path: Path) -> None:
    old = tmp_path / "gachaData-123.json"
    raw = (
        sample()
        .model_dump_json()
        .replace("gacha-log", "gachaLog")
        .replace("gacha-type", "gachaType")
    )
    old.write_text(raw, encoding="utf8")
    fresh = History(uid="123", logs={Banner.CHARACTER: (wish("11"), wish("10"))})
    for stamp in ("1", "2"):
        merged = save_history(tmp_path, fresh, stamp)
        assert [w.id for w in merged.logs[Banner.CHARACTER]] == ["11", "10", "9", "8"]
    assert old.read_text(encoding="utf8") == raw
    assert (tmp_path / "gacha-data-123.json").exists()
    assert (tmp_path / "gacha-data-123-2.json").exists()


@pytest.mark.parametrize(
    "name",
    [
        "UIGF_gachaData-123-1.json",
        "uigf-gacha-data-123-1.json",
        "gachaExport-123-1.xlsx",
        "gacha-export-123-1.xlsx",
    ],
)
def test_archive_names(tmp_path: Path, name: str) -> None:
    (tmp_path / name).touch()
    archive(tmp_path)
    assert (tmp_path / "archive" / name).exists()


@pytest.mark.parametrize(
    ("uid", "offset", "expected"),
    [("612345678", None, -5), ("712345678", None, 1), ("812345678", None, 8), ("612345678", 0, 0)],
)
def test_uigf(uid: str, offset: int | None, expected: int) -> None:
    record = wish("123").model_copy(update={"uid": uid, "name": "冷刃"})
    data = History(uid=uid, timezone=offset, logs={Banner.CHARACTER: (record,)})
    doc = json.loads(uigf.convert(data, datetime.now()).model_dump_json())
    assert set(doc) == {"info", "hk4e"}
    assert doc["info"]["version"] == "v4.2"
    account = doc["hk4e"][0]
    assert account["uid"] == uid and account["timezone"] == expected
    assert account["list"][0]["item_id"] == "11301"
    assert account["list"][0]["gacha_type"] == "400"
    assert account["list"][0]["uigf_gacha_type"] == "301"
