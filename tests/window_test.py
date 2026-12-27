# -*- coding: utf-8 -*-
"""直接點開 EXE（WebView2 視窗）：確認視窗開得起來、畫面載入、不會閃退，截整個桌面"""
import os, subprocess, sys, time, glob
exe, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(os.path.join(out, "shots"), exist_ok=True)
work = os.path.join(out, "exe_run"); os.makedirs(work, exist_ok=True)
import shutil
dst = os.path.join(work, os.path.basename(exe)); shutil.copy(exe, dst)
p = subprocess.Popen([dst], cwd=work)
time.sleep(25)
alive = p.poll() is None
try:
    from PIL import ImageGrab
    ImageGrab.grab().save(os.path.join(out, "shots", "00_EXE視窗.png"))
except Exception as ex:  # noqa
    print("截圖失敗", ex)
title = ""
try:
    import ctypes
    from ctypes import wintypes
    titles = []
    cb = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    def f(h, l):
        n = ctypes.windll.user32.GetWindowTextLengthW(h)
        if n and ctypes.windll.user32.IsWindowVisible(h):
            b = ctypes.create_unicode_buffer(n + 1); ctypes.windll.user32.GetWindowTextW(h, b, n + 1); titles.append(b.value)
        return True
    ctypes.windll.user32.EnumWindows(cb(f), 0)
    title = [t for t in titles if "盤面配置" in t]
except Exception as ex:  # noqa
    title = "讀不到：%s" % ex
subprocess.call(["taskkill", "/F", "/T", "/PID", str(p.pid)])
logs = "".join(open(f, encoding="utf-8", errors="replace").read() for f in glob.glob(os.path.join(work, "*.log")))
made = sorted(os.listdir(work))
ok = alive and bool(title)
with open(os.path.join(out, "EXE視窗測試.md"), "w", encoding="utf-8") as f:
    f.write("# 直接點開 EXE\n\n- 25 秒後程式還在執行：%s\n- 視窗標題：%s\n- 程式資料夾內容：%s\n- logger.log：%s\n" % (alive, title, made, logs[-1500:] or "（沒有錯誤紀錄）"))
print("EXE 視窗", "通過" if ok else "失敗", title, made)
sys.exit(0 if ok else 1)
