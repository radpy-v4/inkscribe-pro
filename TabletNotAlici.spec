# -*- mode: python ; coding: utf-8 -*-
import os
import glob
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

datas = []
binaries = []
hiddenimports = []

# Pynput (Global Keyboard & Mouse Hooks fallback & Unicode typing)
tmp_ret = collect_all('pynput')
datas += tmp_ret[0]
binaries += tmp_ret[1]
hiddenimports += tmp_ret[2]

# PIL (Pillow)
tmp_ret = collect_all('PIL')
datas += tmp_ret[0]
binaries += tmp_ret[1]
hiddenimports += tmp_ret[2]

# Keyring (Windows Credential Manager — exclude keyring.testing so pytest isn't bundled)
datas += copy_metadata('keyring')
hiddenimports += collect_submodules('keyring.backends')

# WinRT Native API (Windows Ink + InkPoint Pressure)
try:
    import winrt
    for winrt_dir in list(winrt.__path__):
        for p in glob.glob(os.path.join(winrt_dir, "*.pyd")):
            binaries.append((p, 'winrt'))
        for d in glob.glob(os.path.join(winrt_dir, "*.dll")):
            binaries.append((d, 'winrt'))
        for sub in ['windows', 'runtime', 'system']:
            sub_path = os.path.join(winrt_dir, sub)
            if os.path.exists(sub_path):
                datas.append((sub_path, f'winrt/{sub}'))
except Exception as e:
    print(f"WinRT toplama uyarısı: {e}")

# Varsayılan örnek konfigürasyon ve SVG/uygulama ikonları
if os.path.exists('config.example.json'):
    datas += [('config.example.json', '.')]
if os.path.isdir('assets'):
    datas += [('assets', 'assets')]

hiddenimports += [
    'PySide6.QtCore',
    'PySide6.QtGui',
    'PySide6.QtWidgets',
    'PySide6.QtSvg',
    'winrt',
    'winrt._winrt',
    'winrt.system',
    'winrt.runtime',
    'winrt.windows',
    'winrt.windows.foundation',
    'winrt.windows.foundation.collections',
    'winrt.windows.foundation.numerics',
    'winrt.windows.storage.streams',
    'winrt.windows.ui',
    'winrt.windows.ui.input',
    'winrt.windows.ui.input.inking',
    'queue',
    'pynput.keyboard._win32',
    'pynput.mouse._win32',
    'keyring',
    'keyring.backends',
    'keyring.backends.Windows',
]

# Gereksiz ağır Qt modüllerini, test araçlarını ve Tkinter'ı hariç tut (küçük .exe boyutu için)
excludes = [
    'tkinter',
    '_tkinter',
    'pystray',
    'pytest',
    '_pytest',
    'pygments',
    'keyring.testing',
    'PyQt6',
    'PySide6.QtWebEngineCore',
    'PySide6.QtWebEngineWidgets',
    'PySide6.QtWebChannel',
    'PySide6.QtQuick',
    'PySide6.QtQuickWidgets',
    'PySide6.QtQml',
    'PySide6.QtMultimedia',
    'PySide6.QtMultimediaWidgets',
    'PySide6.Qt3DCore',
    'PySide6.Qt3DRender',
    'PySide6.QtSql',
    'PySide6.QtNetwork',
    'PySide6.QtOpenGL',
    'PySide6.QtOpenGLWidgets',
    'PySide6.QtPdf',
    'PySide6.QtPdfWidgets',
    'PySide6.QtSvgWidgets',
    'PySide6.QtBluetooth',
    'PySide6.QtCharts',
    'PySide6.QtDataVisualization',
    'PySide6.QtGraphs',
    'PySide6.QtPositioning',
    'PySide6.QtSensors',
    'PySide6.QtSerialPort',
    'PySide6.QtWebSockets',
    'PySide6.QtTest',
    'PySide6.QtDBus',
    'PySide6.QtPrintSupport',
]

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='TabletNotAlici',
    icon='assets/app_icon.ico' if os.path.exists('assets/app_icon.ico') else None,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
