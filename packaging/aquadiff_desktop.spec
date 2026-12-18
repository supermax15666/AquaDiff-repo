# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for AquaDiff-Bench v1.1 standalone Windows desktop application.

Uses a zero-.NET / zero-CLR native Edge/Chrome App Window launcher so the packaged
executable starts reliably on any Windows 10/11 PC (even after downloading from
GitHub Releases with Mark-of-the-Web).
"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

REPO_ROOT = Path(SPECPATH).resolve().parent

datas = [
    (str(REPO_ROOT / "assets"), "assets"),
    (str(REPO_ROOT / "aquadiff" / "web" / "static"), "aquadiff/web/static"),
    (
        str(REPO_ROOT / "examples" / "fo_case_study" / "FO_flux_ABCE_57_conditions.csv"),
        "examples/fo_case_study",
    ),
    (str(REPO_ROOT / "LICENSE"), "."),
    (str(REPO_ROOT / "DATA_LICENSE.md"), "."),
]
binaries = []
hiddenimports = [
    "sklearn.gaussian_process",
    "sklearn.gaussian_process.kernels",
    "sklearn.linear_model",
    "sklearn.ensemble",
    "sklearn.tree",
    "sklearn.dummy",
    "sklearn.pipeline",
    "sklearn.preprocessing",
    "sklearn.compose",
    "sklearn.base",
    "sklearn.utils._typedefs",
    "sklearn.utils._heap",
    "sklearn.utils._sorting",
    "sklearn.utils._vector_sentinel",
    "sklearn.neighbors._partition_nodes",
    "scipy.special.cython_special",
    "scipy.linalg.cython_blas",
    "scipy.linalg.cython_lapack",
    "joblib",
    "duckdb",
]
hiddenimports += collect_submodules("sklearn.ensemble")
hiddenimports += collect_submodules("sklearn.tree")
hiddenimports += collect_submodules("sklearn._loss")

a = Analysis(
    [str(REPO_ROOT / "aquadiff" / "desktop.py")],
    pathex=[str(REPO_ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "matplotlib",
        "pandas",
        "tkinter",
        "webview",
        "pythonnet",
        "clr_loader",
        "bottle",
        "PyQt5",
        "PyQt6",
        "PySide2",
        "PySide6",
        "IPython",
        "jupyter",
        "notebook",
        "pytest",
    ],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AquaDiff-Bench",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(REPO_ROOT / "assets" / "branding" / "aquadiff_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="AquaDiff-Bench",
)
