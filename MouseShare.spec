from pathlib import Path

project_root = Path(SPECPATH)

a = Analysis(
    [str(project_root / "run_mouse_share.py")],
    pathex=[str(project_root / "src")],
    binaries=[],
    datas=[
        (
            str(project_root / "src/mouseshare/ui/assets"),
            "mouseshare/ui/assets",
        ),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MouseShare",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name="MouseShare",
)

app = BUNDLE(
    coll,
    name="MouseShare.app",
    bundle_identifier="com.mouseshare.desktop",
)