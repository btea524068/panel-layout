# -*- coding: utf-8 -*-
"""更新功能的邏輯測試（不用 Windows）：python tests/test_updater.py"""
import os, sys, json, shutil, tempfile, hashlib, subprocess, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))
import updater  # noqa

ok = bad = 0


def T(name, cond, info=None):
    global ok, bad
    if cond:
        ok += 1
    else:
        bad += 1
        print("✗", name, info if info is not None else "")


tmp = tempfile.mkdtemp()
try:
    fake = os.path.join(tmp, "新.exe")
    data = os.urandom(13 * 1024 * 1024 + 12345)
    open(fake, "wb").write(data)
    up = os.path.join(tmp, "更新")
    m = updater.make_package(fake, "1.0.3", up, ["測試更新"])
    T("切成 3 片、每片不超過 6 MB", len(m["parts"]) == 3 and all(p["size"] <= 6 * 1024 * 1024 for p in m["parts"]), [p["size"] for p in m["parts"]])
    T("版本比較", updater.ver_tuple("1.0.10") > updater.ver_tuple("1.0.9") and updater.ver_tuple("v1.2") == (1, 2, 0))
    T("沒有資料夾", updater.check(os.path.join(tmp, "沒有"), "1.0.2")["state"] == "no_folder")
    os.makedirs(os.path.join(tmp, "空"))
    T("沒有最新版.json", updater.check(os.path.join(tmp, "空"), "1.0.2")["state"] == "no_manifest")
    T("已是最新", updater.check(up, "1.0.3")["state"] == "latest")
    T("舊版也算最新（不會降版）", updater.check(up, "1.1.0")["state"] == "latest")
    r = updater.check(up, "1.0.2")
    T("有新版", r["state"] == "newer" and r["version"] == "1.0.3" and r["notes"] == ["測試更新"], r)
    # 同步中：少一片
    p2 = os.path.join(up, m["parts"][1]["name"]); shutil.move(p2, p2 + ".x")
    r = updater.check(up, "1.0.2")
    T("少一片＝還在同步", r["state"] == "syncing" and r["ready"] == 2 and r["total"] == 3, r)
    shutil.move(p2 + ".x", p2)
    # 片壞掉（大小一樣、內容不同）
    exe_dir = os.path.join(tmp, "程式"); os.makedirs(exe_dir)
    raw = bytearray(open(p2, "rb").read()); raw[100] ^= 0xFF; open(p2, "wb").write(bytes(raw))
    try:
        updater.prepare(up, exe_dir); T("壞掉的片要擋下來", False)
    except ValueError as ex:
        T("壞掉的片要擋下來", "內容不對" in str(ex), str(ex))
    raw[100] ^= 0xFF; open(p2, "wb").write(bytes(raw))
    out, ver = updater.prepare(up, exe_dir)
    T("接回來的檔一模一樣", open(out, "rb").read() == data and ver == "1.0.3")
    # 最新版.json 壞掉
    bad_dir = os.path.join(tmp, "壞"); os.makedirs(bad_dir); open(os.path.join(bad_dir, updater.MANIFEST), "w").write("{亂")
    T("最新版.json 壞掉", updater.check(bad_dir, "1.0.2")["state"] == "bad")
    # 換檔：update 再 rollback（用假的 EXE 檔，pid 用一個已結束的程序）
    target = os.path.join(exe_dir, "盤面配置軟體.exe"); open(target, "wb").write(b"OLD")
    p = subprocess.Popen([sys.executable, "-c", "pass"]); p.wait()
    import subprocess as sp
    real = sp.Popen
    sp.Popen = lambda *a, **k: None  # 不要真的去開程式
    try:
        updater.run_swap(["x", "--swap", "update", "--pid", str(p.pid), "--target", target, "--source", out, "--from", "1.0.2", "--to", "1.0.3"])
        res = json.load(open(os.path.join(exe_dir, updater.RESULT), encoding="utf-8"))
        T("更新後換成新檔、舊檔留成上一版", res["ok"] and open(target, "rb").read() == data and open(os.path.join(exe_dir, updater.PREV_NAME), "rb").read() == b"OLD", res)
        updater.run_swap(["x", "--swap", "rollback", "--pid", str(p.pid), "--target", target, "--source", os.path.join(exe_dir, updater.PREV_NAME), "--from", "1.0.3", "--to", "1.0.2"])
        res = json.load(open(os.path.join(exe_dir, updater.RESULT), encoding="utf-8"))
        T("回上一版後兩個檔對調", res["ok"] and open(target, "rb").read() == b"OLD" and open(os.path.join(exe_dir, updater.PREV_NAME), "rb").read() == data, res)
        # 放新檔失敗時把舊的放回去
        updater.run_swap(["x", "--swap", "update", "--pid", str(p.pid), "--target", target, "--source", os.path.join(tmp, "不存在.exe"), "--from", "1.0.2", "--to", "1.0.3"])
        res = json.load(open(os.path.join(exe_dir, updater.RESULT), encoding="utf-8"))
        T("新檔放不上去時舊程式還在", (not res["ok"]) and open(target, "rb").read() == b"OLD" and res.get("error"), res)
    finally:
        sp.Popen = real
    r = updater.after_start(exe_dir)
    T("重開後讀到更新結果並刪掉", r is not None and not os.path.exists(os.path.join(exe_dir, updater.RESULT)))
    T("預設資料夾含 X: 工作\\AI做軟體用\\盤面配置軟體\\更新", any(d.endswith(os.path.join("工作", "AI做軟體用", "盤面配置軟體", "更新")) for d in updater.default_folders()))
    # 所有開檔／存檔視窗的檔案類型都要符合 pywebview 的格式（「說明 (*.副檔名)」），不然視窗開不出來
    import re
    pat = r'^([\w ]+)\((\*(?:\.(?:\w+|\*))*(?:;\*(?:\.(?:\w+|\*))*)*)\)$'
    src = open(os.path.join(os.path.dirname(updater.__file__), "main.py"), encoding="utf-8").read()
    fts = re.findall(r'_ask_open\(path, \("([^"]+)"', src) + [f for t in re.findall(r'file_types=\("([^"]+)"(?:, "([^"]+)")?', src) for f in t if f]
    T("找到檔案類型字串", len(fts) >= 7, fts)
    badft = [f for f in fts if "%s" not in f and not re.search(pat, f)]
    T("檔案類型格式都對", not badft, badft)
finally:
    shutil.rmtree(tmp, ignore_errors=True)
print("通過", ok, "失敗", bad)
sys.exit(1 if bad else 0)
