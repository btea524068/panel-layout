@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ==== 盤面配置軟體：從原始碼做 EXE ====
echo 一般使用不需要這個檔，直接開「盤面配置軟體_v版本.zip」裡的 EXE 就好。
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo 找不到 Python。請先安裝 Python 3.12（安裝時勾選 Add python.exe to PATH），再點這個檔一次。
  pause
  exit /b 1
)
echo [1/2] 安裝需要的套件...
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 (
  echo 套件安裝失敗，請確認網路連線後再試一次。
  pause
  exit /b 1
)
echo [2/2] 做 EXE（約 1～3 分鐘）...
python build.py
if errorlevel 1 (
  echo 做 EXE 失敗，上面的訊息是原因。
  pause
  exit /b 1
)
echo.
echo 完成：dist\盤面配置軟體.exe
pause
