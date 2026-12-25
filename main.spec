from PyInstaller.utils.hooks import copy_metadata

analysis = Analysis(
    ["main.py"],
    datas=copy_metadata("genshin-gacha-export") + [("genshin_gacha_export/exports/items.json", "genshin_gacha_export/exports")],
    excludes=["genshin_gacha_export.capture"],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="genshin-gacha-export",
    console=True,
    icon="ys.ico",
)
