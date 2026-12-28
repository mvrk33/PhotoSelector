# Makes dist/PhotoSelector.exe. Run it with build.ps1 -Target windows.
import re
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

root = Path(SPECPATH).parent
source = root / "src"
version = re.search(r'__version__ = "(.+?)"', (source / "photo_selector/__init__.py").read_text())[1]
numbers = tuple(int(part) for part in version.split(".")) + (0,)

info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("FileDescription", "Photo Selector"),
            StringStruct("FileVersion", version),
            StringStruct("OriginalFilename", "PhotoSelector.exe"),
            StringStruct("ProductName", "Photo Selector"),
            StringStruct("ProductVersion", version),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

analysis = Analysis(
    [str(root / "PhotoSelector.py")],
    pathex=[str(source)],
    datas=[(str(source / "photo_selector/assets/icon.png"), "photo_selector/assets")],
    excludes=["tkinter", "PIL", "numpy", "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick"],
)

# Parts of Qt that the app does not use. They would double the size of the file.
UNUSED = re.compile(r"opengl32sw|Qt6(Network|Pdf|Qml|Quick|VirtualKeyboard|OpenGL)|translations|tls|networkinformation|generic", re.I)
analysis.binaries = [item for item in analysis.binaries if not UNUSED.search(item[0])]
analysis.datas = [item for item in analysis.datas if not UNUSED.search(item[0])]

EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    name="PhotoSelector",
    icon=str(source / "photo_selector/assets/icon.ico"),
    version=info,
    console=False,
    upx=False,
)
