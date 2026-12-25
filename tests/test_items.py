import json
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from genshin_gacha_export.app import export
from genshin_gacha_export.config import Config
from genshin_gacha_export.exports import items
from genshin_gacha_export.models import Banner, History, Wish


def updated() -> bytes:
    return (
        items.ItemDictionary(items.bundled().root | {"测试武器": 12345}).model_dump_json().encode()
    )


def test_refresh_interval(tmp_path: Path) -> None:
    with (
        patch.object(
            items, "time", side_effect=[0, items.CHECK_INTERVAL - 1, items.CHECK_INTERVAL]
        ),
        patch("requests.get", return_value=Mock(content=updated())) as get,
    ):
        for _ in range(3):
            assert items.load_items(tmp_path, check_updates=True).lookup("测试武器") == "12345"
    assert get.call_count == 2


def test_offline_retry(tmp_path: Path) -> None:
    with (
        patch.object(
            items, "time", side_effect=[0, items.RETRY_INTERVAL - 1, items.RETRY_INTERVAL]
        ),
        patch("requests.get", side_effect=[requests.Timeout(), Mock(content=updated())]) as get,
    ):
        for _ in range(2):
            assert items.load_items(tmp_path, check_updates=True) == items.bundled()
        assert items.load_items(tmp_path, check_updates=True).lookup("测试武器") == "12345"
    assert get.call_count == 2


def test_cache_unwritable(tmp_path: Path) -> None:
    with (
        patch("requests.get", return_value=Mock(content=updated())),
        patch.object(items, "write_json", side_effect=PermissionError()),
    ):
        assert items.load_items(tmp_path, check_updates=True).lookup("测试武器") == "12345"


def test_disabled_and_corrupt(tmp_path: Path) -> None:
    (tmp_path / items.CACHE_NAME).write_bytes(b"{")
    with patch("requests.get") as get:
        assert items.load_items(tmp_path, check_updates=False) == items.bundled()
        get.assert_not_called()


def test_keep_stale_cache(tmp_path: Path) -> None:
    with (
        patch.object(items, "time", side_effect=[0, items.CHECK_INTERVAL]),
        patch("requests.get", side_effect=[Mock(content=updated()), requests.ConnectionError()]),
    ):
        initial = items.load_items(tmp_path, check_updates=True)
        assert items.load_items(tmp_path, check_updates=True) == initial
        assert initial.lookup("测试武器") == "12345"


@pytest.mark.parametrize(
    "invalid", [b"{}", b"<html>", b'{"a":false}', '{"冷刃":11301,"琴":10000003}'.encode()]
)
def test_ci_rejects_bad_data(tmp_path: Path, invalid: bytes) -> None:
    path = tmp_path / "items.json"
    original = items.BUNDLED.read_bytes()
    path.write_bytes(original)
    with (
        patch.object(items, "BUNDLED", path),
        patch("requests.get", return_value=Mock(content=invalid)),
    ):
        items.refresh_bundle()
    assert path.read_bytes() == original


def test_export_uses_cached_dictionary(tmp_path: Path) -> None:
    wish = Wish(
        uid="123",
        id="1",
        name="测试武器",
        item_type="武器",
        rank_type="3",
        time="2026-01-01 00:00:00",
        gacha_type=Banner.STANDARD,
    )
    history = History(uid="123", logs={Banner.STANDARD: (wish,)})
    with patch("requests.get", return_value=Mock(content=updated())) as get:
        items.load_items(tmp_path, check_updates=True)
        export(tmp_path, Config(show_report=False, write_xlsx=False), history)
        get.assert_called_once()
    data = json.loads(next(tmp_path.glob("uigf-gacha-data-*.json")).read_bytes())
    assert data["hk4e"][0]["list"][0]["item_id"] == "12345"
