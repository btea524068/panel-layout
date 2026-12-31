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
DIST = os.path.join(H, "dist")
if not os.path.exists(os.path.join(A, "app.ico")):
    subprocess.check_call([sys.executable, os.path.join(H, "tools", "make_icon.py")])
# 測試「檢查更新」用：python build.py --version 1.0.99 --dist dist_new 做一支版本號不同的 EXE
if "--version" in sys.argv:
    import re, shutil
    ver = sys.argv[sys.argv.index("--version") + 1]
    DIST = os.path.join(H, sys.argv[sys.argv.index("--dist") + 1]) if "--dist" in sys.argv else os.path.join(H, "dist_" + ver)
    tmp = os.path.join(H, "build_ver", "app")
    shutil.rmtree(os.path.dirname(tmp), ignore_errors=True)
    shutil.copytree(A, tmp)
    for f, pat, rep in [("main.py", r'APP_VERSION = "[^"]+"', 'APP_VERSION = "%s"' % ver), (os.path.join("ui", "js", "data.js"), r"PL\.VERSION = '[^']+'", "PL.VERSION = '%s'" % ver)]:
        fp = os.path.join(tmp, f); t = open(fp, encoding="utf-8").read(); t2 = re.sub(pat, rep, t)
        assert t2 != t, "改不到版本號：" + f
        open(fp, "w", encoding="utf-8").write(t2)
    A = tmp
sep = ";" if os.name == "nt" else ":"
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed", "--distpath", DIST,
       "--workpath", os.path.join(H, "build" if DIST.endswith("dist") else "build_ver_work"),
       "--name", "盤面配置軟體", "--icon", os.path.join(A, "app.ico"),
       "--add-data", os.path.join(A, "ui") + sep + "ui",
       "--add-data", os.path.join(A, "data") + sep + "data",
       "--add-data", os.path.join(A, "app.ico") + sep + ".",
       "--collect-all", "webview", "--collect-submodules", "ezdxf", "--collect-submodules", "reportlab",
       "--paths", A, os.path.join(A, "main.py")]
print(" ".join(cmd)); subprocess.check_call(cmd, cwd=H)
print("完成：", os.path.join(DIST, "盤面配置軟體.exe"))
