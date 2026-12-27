# -*- coding: utf-8 -*-
"""把原始碼做成 EXE：python build.py（需要先 pip install -r requirements.txt pyinstaller）
做好的程式在 dist\\盤面配置軟體.exe"""
import os, subprocess, sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa
    pass
H = os.path.dirname(os.path.abspath(__file__))
A = os.path.join(H, "app")
sep = ";" if os.name == "nt" else ":"
if not os.path.exists(os.path.join(A, "app.ico")):
    subprocess.check_call([sys.executable, os.path.join(H, "tools", "make_icon.py")])
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
       "--name", "盤面配置軟體", "--icon", os.path.join(A, "app.ico"),
       "--add-data", os.path.join(A, "ui") + sep + "ui",
       "--add-data", os.path.join(A, "data") + sep + "data",
       "--add-data", os.path.join(A, "app.ico") + sep + ".",
       "--collect-all", "webview", "--collect-submodules", "ezdxf", "--collect-submodules", "reportlab",
       "--paths", A, os.path.join(A, "main.py")]
print(" ".join(cmd)); subprocess.check_call(cmd, cwd=H)
print("完成：", os.path.join(H, "dist", "盤面配置軟體.exe"))
