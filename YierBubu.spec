# -*- mode: python ; coding: utf-8 -*-
"""Build one portable executable using the supplied idle GIF as the window icon."""
from pathlib import Path
from PIL import Image

root = Path(SPECPATH)
assets = root / "图片资源" / "assets"
app_icon = root / "build" / "yier.ico"
app_icon.parent.mkdir(exist_ok=True)
with Image.open(next((assets / "yier").glob("*_B064.gif"))) as im:
    im.convert("RGBA").save(app_icon, format="ICO")

a = Analysis(
    [str(root / "run.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[(str(assets / role / "*.gif"), f"图片资源/assets/{role}") for role in ("yier", "bubu", "pair")],
    hiddenimports=[],
    excludes=["tkinter", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtTest"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="一二与布布",
    debug=False, strip=False, upx=False,
    console=False, icon=str(app_icon),
)
