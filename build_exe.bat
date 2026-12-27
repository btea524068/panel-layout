@echo off
chcp 65001 >nul
cd /d %~dp0
echo 安裝需要的套件...
python -m pip install -r requirements.txt pyinstaller
python build.py
echo.
echo 做好的程式在 dist\盤面配置軟體.exe
pause
