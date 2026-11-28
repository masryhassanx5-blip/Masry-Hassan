@echo off
REM Masri Format - build script (run on Windows)
REM Needs in this folder: masri_format.py, installer.iss, ffmpeg.exe, ffprobe.exe
REM Needs installed: Python 3.10+  and  Inno Setup 6

if not exist ffmpeg.exe (
  echo ERROR: put ffmpeg.exe and ffprobe.exe in this folder first.
  pause & exit /b 1
)
if not exist ffprobe.exe (
  echo ERROR: ffprobe.exe is missing.
  pause & exit /b 1
)

python -m pip install --upgrade pip
pip install PySide6 pyinstaller || (pause & exit /b 1)

pyinstaller --noconfirm --noconsole --onedir --name MasriFormat ^
  --add-binary "ffmpeg.exe;." --add-binary "ffprobe.exe;." masri_format.py || (pause & exit /b 1)

set ISCC="%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist %ISCC% set ISCC="%ProgramFiles%\Inno Setup 6\ISCC.exe"
%ISCC% installer.iss || (pause & exit /b 1)

echo.
echo Done. Installer: installer_output\MasriFormat_Setup.exe
pause
