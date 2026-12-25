from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

import pytest
import requests

from genshin_gacha_export.api import ApiError, Client, endpoint
from genshin_gacha_export.app import run
from genshin_gacha_export.config import Config
from genshin_gacha_export.models import Banner, History
from genshin_gacha_export.sources import extract_url

PAGE = b'{"data":{"list":[{"uid":"1","id":"9","name":"test","rank_type":"3","gacha_type":"301","item_type":"weapon","time":"2024-01-01 00:00:00"}]}}'
EMPTY = b'{"data":{"list":[]}}'


def test_source() -> None:
    url = "https://gs.hoyoverse.com/?webview_gacha=1&game_biz=hk4e_global"
    assert extract_url("abc " + url) == url
    assert urlsplit(endpoint(url)).hostname == "hk4e-api-os.hoyoverse.com"
    assert (
        urlsplit(endpoint("https://webstatic.mihoyo.com/?x=1")).hostname
        == "public-operation-hk4e.mihoyo.com"
    )


def test_pagination() -> None:
    session = Mock(spec=requests.Session)
    session.get.side_effect = [Mock(content=PAGE), Mock(content=EMPTY)]
    with patch("genshin_gacha_export.api.sleep"):
        result = Client("https://example.org/?a=b%2Bc", session).fetch_pool(Banner.CHARACTER)
    assert result[0].id == "9"
    params = parse_qs(urlsplit(session.get.call_args.args[0]).query)
    assert params["end_id"] == ["9"] and params["page"] == ["2"] and params["a"] == ["b+c"]


@pytest.mark.parametrize("content", [PAGE, EMPTY, b'{"data":null,"message":"authkey timeout"}'])
def test_failed_fetch(content: bytes) -> None:
    session = Mock(spec=requests.Session)
    session.get.return_value.content = content
    with patch("genshin_gacha_export.api.sleep"), pytest.raises(ApiError):
        Client("https://example.org/?x=1", session).fetch()


def test_run_offline(tmp_path: Path) -> None:
    Config(
        check_update=False, update_items=False, url="https://example.org/?a=b", show_report=True
    ).save(tmp_path / "config.json")
    responses = [EMPTY, EMPTY, EMPTY, PAGE, EMPTY, EMPTY, EMPTY]
    with (
        patch("requests.Session.get", side_effect=[Mock(content=data) for data in responses]),
        patch("genshin_gacha_export.api.sleep"),
        patch("webbrowser.open_new_tab") as browser,
    ):
        run(tmp_path)
    browser.assert_called_once_with((tmp_path / "gacha-report.html").as_uri())
    saved = History.model_validate_json((tmp_path / "gacha-data-1.json").read_bytes())
    assert saved.logs[Banner.CHARACTER][0].id == "9"
    assert len(list((tmp_path / "archive").glob("*.json"))) == 1
    assert next(tmp_path.glob("gacha-export-*.xlsx")).is_file()
    assert next(tmp_path.glob("uigf-gacha-data-*.json")).is_file()


def test_api_timezone() -> None:
    session = Mock(spec=requests.Session)
    session.get.return_value.content = b'{"data":{"region_time_zone":-5,"list":[]}}'
    client = Client("https://example.org/?a=b", session)
    assert client.fetch_pool(Banner.CHARACTER) == ()
    assert client.timezone == -5


def test_cloud_log_order(tmp_path: Path) -> None:
    import os

    from genshin_gacha_export.sources import cloud_logs

    sdk = tmp_path / "HoYoverse/GenshinImpactCloudGame/config/logs/NativeSDK.log"
    sdk.parent.mkdir(parents=True)
    sdk.touch()
    os.utime(sdk, (1, 1))
    daily = tmp_path / "GenshinImpactCloudGame/logs"
    daily.mkdir(parents=True)
    for n in range(11):
        path = daily / f"GenshinImpactCloudGame_{n}.log"
        path.touch()
        os.utime(path, (10 + n, 10 + n))
    logs = cloud_logs(tmp_path)
    assert len(logs) == 11
    assert logs[0].name == "GenshinImpactCloudGame_10.log"
    assert logs[-1] == sdk
