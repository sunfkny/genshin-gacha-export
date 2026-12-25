import tomllib
from pathlib import Path

import pytest

from genshin_gacha_export.version import VERSION, release_tag


@pytest.mark.parametrize(
    ("project", "expected"),
    [
        ("1.2.3", "v1.2.3"),
        ("1.2.3.1010000", "v1.2.3.01010000"),
        ("1.2.3.12011230", "v1.2.3.12011230"),
    ],
)
def test_release_tag(project: str, expected: str) -> None:
    assert release_tag(project) == expected


def test_installed_version_matches_project() -> None:
    with (Path(__file__).parents[1] / "pyproject.toml").open("rb") as source:
        project = tomllib.load(source)["project"]["version"]
    assert VERSION == release_tag(project)
