# -*- coding: utf-8 -*-
"""從雲端（X: 槽同步的資料夾）更新程式。

更新資料夾裡放：
  最新版.json                      版本、日期、更新內容、每個分割檔的大小與 SHA-256
  盤面配置軟體_vX.Y.Z.part01 ...   EXE 切成的分割檔（雲端一次只能放小檔，所以切開）

流程：檢查 → 把分割檔接回 EXE（每片和整個檔都比對 SHA-256）→ 另開一個「換檔小幫手」
（就是目前這支程式的複本，加 --swap 參數）→ 本程式結束 → 小幫手等本程式關掉後，
把舊 EXE 改名成「盤面配置軟體_上一版.exe」、放上新 EXE、重開 → 新版開起來後清掉暫存。
零件庫、專案、匯出、備份、設定都在 EXE 旁邊的資料夾，換 EXE 不會動到。"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

MANIFEST = "最新版.json"
PREV_NAME = "盤面配置軟體_上一版.exe"
TMP_DIR = "更新暫存"
RESULT = "更新結果.json"
PART_MB = 6  # 每個分割檔最大 6 MB


def ver_tuple(v):
    n = [int(x) for x in re.findall(r"\d+", str(v or ""))[:3]]
    return tuple(n + [0] * (3 - len(n)))


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def default_folders():
    """雲端同步到 X: 槽時常見的位置（使用者也可以在畫面上自己選）"""
    rel = os.path.join("工作", "AI做軟體用", "盤面配置軟體", "更新")
    out = []
    for drive in ["X:\\"]:
        for mid in ["", "我的雲端硬碟", "My Drive"]:
            out.append(os.path.join(drive, mid, rel) if mid else os.path.join(drive, rel))
    return out


def find_folder(saved):
    if saved and os.path.isfile(os.path.join(saved, MANIFEST)):
        return saved
    for d in default_folders():
        if os.path.isfile(os.path.join(d, MANIFEST)):
            return d
    return saved or ""


def read_manifest(folder):
    p = os.path.join(folder, MANIFEST)
    with open(p, "r", encoding="utf-8-sig") as f:
        m = json.load(f)
    if not m.get("version") or not m.get("parts") or not m.get("sha256"):
        raise ValueError("最新版.json 內容不完整")
    return m


def check(folder, current):
    """回傳 {state, ...}：no_folder 找不到資料夾、no_manifest 沒有最新版.json、bad 檔案壞了、
    latest 已是最新、syncing 雲端還在同步、newer 可以更新"""
    if not folder or not os.path.isdir(folder):
        return {"state": "no_folder", "folder": folder or "", "tried": default_folders()}
    if not os.path.isfile(os.path.join(folder, MANIFEST)):
        return {"state": "no_manifest", "folder": folder}
    try:
        m = read_manifest(folder)
    except Exception as ex:  # noqa
        return {"state": "bad", "folder": folder, "reason": "最新版.json 讀不了：%s" % ex}
    info = {"folder": folder, "version": m["version"], "date": m.get("date", ""), "notes": m.get("notes", []), "size": m.get("size", 0), "current": current}
    if ver_tuple(m["version"]) <= ver_tuple(current):
        info["state"] = "latest"
        return info
    ready = 0
    missing = []
    for p in m["parts"]:
        fp = os.path.join(folder, p["name"])
        if os.path.isfile(fp) and os.path.getsize(fp) == p["size"]:
            ready += 1
        else:
            missing.append(p["name"])
    info.update({"ready": ready, "total": len(m["parts"]), "missing": missing})
    info["state"] = "syncing" if missing else "newer"
    return info


def prepare(folder, exe_dir):
    """把分割檔接成新的 EXE，放在 更新暫存\\；每一片和整個檔都比對 SHA-256"""
    m = read_manifest(folder)
    tmp = os.path.join(exe_dir, TMP_DIR)
    os.makedirs(tmp, exist_ok=True)
    out = os.path.join(tmp, "新版_v%s.exe" % m["version"])
    h = hashlib.sha256()
    with open(out, "wb") as w:
        for p in m["parts"]:
            fp = os.path.join(folder, p["name"])
            if not os.path.isfile(fp) or os.path.getsize(fp) != p["size"]:
                raise ValueError("分割檔 %s 還沒同步好" % p["name"])
            data = open(fp, "rb").read()
            if hashlib.sha256(data).hexdigest() != p["sha256"]:
                raise ValueError("分割檔 %s 內容不對（檔案壞了或還在同步）" % p["name"])
            w.write(data)
            h.update(data)
    if h.hexdigest() != m["sha256"]:
        os.remove(out)
        raise ValueError("接好的新版 EXE 比對不符，沒有更新")
    return out, m["version"]


def start_swap(exe_path, source, mode, pid, from_ver, to_ver, ppid=0):
    """複製一份目前的 EXE 當換檔小幫手，交給它等本程式結束後換檔、重開"""
    exe_dir = os.path.dirname(exe_path)
    tmp = os.path.join(exe_dir, TMP_DIR)
    os.makedirs(tmp, exist_ok=True)
    helper = os.path.join(tmp, "換檔小幫手_%d.exe" % int(time.time()))
    shutil.copyfile(exe_path, helper)
    # 單一 EXE 是「外層啟動程式＋內層 Python」兩個程序，兩個都關了 EXE 檔才放得開
    args = [helper, "--swap", mode, "--pid", str(pid), "--ppid", str(ppid or 0), "--target", exe_path, "--source", source, "--from", from_ver, "--to", to_ver]
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen(args, cwd=exe_dir, close_fds=True, creationflags=flags)
    return helper


def _wait_pid(pid, timeout=60):
    end = time.time() + timeout
    if os.name != "nt":
        while time.time() < end:
            try:
                os.kill(pid, 0)
            except OSError:
                return True
            time.sleep(0.3)
        return False
    import ctypes
    SYNCHRONIZE = 0x00100000
    h = ctypes.windll.kernel32.OpenProcess(SYNCHRONIZE, False, pid)
    if not h:
        return True
    r = ctypes.windll.kernel32.WaitForSingleObject(h, int(timeout * 1000))
    ctypes.windll.kernel32.CloseHandle(h)
    return r == 0


def _retry(fn, tries=40):
    last = None
    for _ in range(tries):
        try:
            return fn()
        except OSError as ex:
            last = ex
            time.sleep(0.5)
    raise last


def run_swap(argv):
    """換檔小幫手：python 端的 --swap update|rollback 參數"""
    a = dict(zip(argv[1::2], argv[2::2]))
    mode = a.get("--swap", "update")
    target, source = a["--target"], a["--source"]
    exe_dir = os.path.dirname(target)
    prev = os.path.join(exe_dir, PREV_NAME)
    res = {"mode": mode, "from": a.get("--from", ""), "to": a.get("--to", ""), "ok": False, "time": time.strftime("%Y-%m-%d %H:%M:%S")}

    def note(msg):  # 每一步都記在 EXE 旁邊的 更新紀錄.log，出問題時查得到
        try:
            with open(os.path.join(exe_dir, "更新紀錄.log"), "a", encoding="utf-8") as f:
                f.write("%s [%s %s→%s] %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), mode, res["from"], res["to"], msg))
        except OSError:
            pass
    note("換檔小幫手開始")
    try:
        for k in ("--pid", "--ppid"):
            pid = int(a.get(k, "0") or 0)
            if pid and not _wait_pid(pid):
                raise RuntimeError("舊的程式 60 秒還沒關掉")
        note("舊程式已關掉")
        if mode == "update":
            if os.path.exists(prev):
                _retry(lambda: os.remove(prev))
            _retry(lambda: os.replace(target, prev))
            try:
                _retry(lambda: shutil.copyfile(source, target))
            except Exception:
                os.replace(prev, target)  # 放新檔失敗就把舊的放回去
                raise
        else:  # rollback：目前的版本和上一版對調，之後還可以再換回來
            swap = target + ".swap"
            _retry(lambda: os.replace(target, swap))
            try:
                _retry(lambda: os.replace(prev, target))
            except Exception:
                os.replace(swap, target)
                raise
            _retry(lambda: os.replace(swap, prev))
        res["ok"] = True
        note("換檔完成")
    except Exception as ex:  # noqa
        res["error"] = str(ex)
        note("換檔失敗：%s" % ex)
    try:
        with open(os.path.join(exe_dir, RESULT), "w", encoding="utf-8") as f:
            json.dump(res, f, ensure_ascii=False)
    except OSError:
        pass
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0
    try:
        subprocess.Popen([target], cwd=exe_dir, close_fds=True, creationflags=flags)
        note("已重開 %s" % os.path.basename(target))
    except Exception as ex:  # noqa
        note("重開失敗：%s" % ex)
    return 0


def after_start(exe_dir):
    """新版開起來後：讀更新結果、在背景清掉暫存（小幫手可能還在結束中）"""
    res = None
    p = os.path.join(exe_dir, RESULT)
    if os.path.exists(p):
        try:
            res = json.load(open(p, encoding="utf-8"))
        except Exception:  # noqa
            res = None
        try:
            os.remove(p)
        except OSError:
            pass

    def clean():
        tmp = os.path.join(exe_dir, TMP_DIR)
        for _ in range(60):
            if not os.path.isdir(tmp):
                return
            shutil.rmtree(tmp, ignore_errors=True)
            time.sleep(1)
    import threading
    threading.Thread(target=clean, daemon=True).start()
    return res


def make_package(exe, version, out_dir, notes=None, date=None):
    """發布用：把 EXE 切成 6 MB 的分割檔＋最新版.json（放到雲端的「更新」資料夾）"""
    os.makedirs(out_dir, exist_ok=True)
    data = open(exe, "rb").read()
    step = PART_MB * 1024 * 1024
    parts = []
    for i in range(0, len(data), step):
        name = "盤面配置軟體_v%s.part%02d" % (version, i // step + 1)
        chunk = data[i:i + step]
        with open(os.path.join(out_dir, name), "wb") as f:
            f.write(chunk)
        parts.append({"name": name, "size": len(chunk), "sha256": hashlib.sha256(chunk).hexdigest()})
    m = {"version": version, "date": date or time.strftime("%Y-%m-%d"), "notes": notes or [], "size": len(data),
         "sha256": hashlib.sha256(data).hexdigest(), "parts": parts}
    with open(os.path.join(out_dir, MANIFEST), "w", encoding="utf-8") as f:
        json.dump(m, f, ensure_ascii=False, indent=1)
    return m
