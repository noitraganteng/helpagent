# -*- mode: python ; coding: utf-8 -*-
"""Lean single-file PyInstaller build for HelpAgent."""

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [("assets", "assets")] + collect_data_files("rapidocr_onnxruntime")
hiddenimports = (
    collect_submodules("keyring.backends")
    + collect_submodules("rapidocr_onnxruntime")
    + collect_submodules("sqlalchemy.dialects.sqlite")
    + [
        "app.ai.client",
        "app.ai.generator",
        "app.core.screen_reader",
        "app.ui.screen_overlay",
        "httpx",
        "keyring",
        "numpy",
        "pydantic",
        "pypdf",
        "shiboken6",
    ]
)

# Qt modules the app never imports. Keeping them out also keeps their plugin
# trees and translations out of the bundle.
excludes = [
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DExtras",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtCharts",
    "PySide6.QtConcurrent",
    "PySide6.QtDataVisualization",
    "PySide6.QtDBus",
    "PySide6.QtDesigner",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtHelp",
    "PySide6.QtHttpServer",
    "PySide6.QtLocation",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtNfc",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtPositioning",
    "PySide6.QtPrintSupport",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtSensors",
    "PySide6.QtSerialBus",
    "PySide6.QtSerialPort",
    "PySide6.QtSpatialAudio",
    "PySide6.QtSql",
    "PySide6.QtStateMachine",
    "PySide6.QtTest",
    "PySide6.QtTextToSpeech",
    "PySide6.QtUiTools",
    "PySide6.QtWebChannel",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebSockets",
    "PySide6.QtXml",
    "torch",
    "torchaudio",
    "torchvision",
    "functorch",
    "numba",
    "llvmlite",
    "scipy",
    "matplotlib",
    "networkx",
    "sympy",
    "pandas",
    "IPython",
    "jupyter",
    "notebook",
    "pytest",
    "_pytest",
    "onnxruntime.transformers",
    "onnxruntime.quantization",
    "onnxruntime.tools",
    "onnxruntime.backend",
    "onnxruntime.datasets",
    "onnxruntime.training",
]

a = Analysis(
    ["main.py"],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=["hooks"],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

# onnxruntime ships optional CUDA/TensorRT providers that are unusable in a
# CPU-only portable build. OpenCV's videoio FFmpeg DLLs are irrelevant for
# still-image OCR. Dropping them saves hundreds of megabytes.
_DROP_BINARY = (
    "onnxruntime_providers_cuda",
    "onnxruntime_providers_tensorrt",
    "opencv_videoio_ffmpeg",
    "opengl32sw.dll",
    "d3dcompiler_47.dll",
    "pyside6/qt6qml",
    "pyside6/qt6quick",
    "pyside6/qt6pdf",
    "pyside6/qt6network",
    "pyside6/qt6opengl",
    "pyside6/qt6virtualkeyboard",
)
_QT_PLUGINS = (
    "pyside6/plugins/platforms/qwindows.dll",
    "pyside6/plugins/imageformats/qjpeg.dll",
    "pyside6/plugins/imageformats/qsvg.dll",
    "pyside6/plugins/imageformats/qico.dll",
    "pyside6/plugins/iconengines/qsvgicon.dll",
)


def _keep_binary(entry) -> bool:
    dest = entry[0].replace("\\", "/").lower()
    if any(token in dest for token in _DROP_BINARY):
        return False
    if dest.startswith("pyside6/plugins/") and not dest.endswith(_QT_PLUGINS):
        return False
    return True


a.binaries = [entry for entry in a.binaries if _keep_binary(entry)]

# Only the Windows platform, SVG/ICO image, and SVG icon plugins are used.
# Everything else in the PySide6 plugin tree belongs to modules we excluded.
_filtered_datas = []
for entry in a.datas:
    dest = entry[0].replace("\\", "/").lower()
    if "/plugins/" in dest and dest.startswith("pyside6/"):
        if not dest.endswith(_QT_PLUGINS):
            continue
    if dest.endswith(".qm"):
        continue
    _filtered_datas.append(entry)
a.datas = _filtered_datas

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="HelpAgent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon="assets/helpagent.ico",
)
