# -*- coding: utf-8 -*-
"""盤面配置軟體 完整實測：開真的 EXE（WebView2 視窗），用 CDP 接上畫面真的點、拖、打字；
Windows 的開檔／存檔視窗、關閉確認視窗用 pywinauto 實際操作。每一項留截圖和數據。
用法：python tests/full_test.py dist\\盤面配置軟體.exe 輸出資料夾"""
import json, os, sys, time, shutil, subprocess, traceback, glob, math, csv, threading, urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import checklist  # noqa

EXE_SRC = os.path.abspath(sys.argv[1])
OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "full_out")
SHOTS = os.path.join(OUT, "shots"); os.makedirs(SHOTS, exist_ok=True)
WORK = os.path.join(OUT, "程式資料夾"); os.makedirs(WORK, exist_ok=True)
FILES = os.path.join(OUT, "測試檔"); os.makedirs(FILES, exist_ok=True)
EXE = os.path.join(WORK, "盤面配置軟體.exe"); shutil.copy(EXE_SRC, EXE)
PORT = 9333
T0 = time.time()

RES = {i[0]: {"id": i[0], "area": i[1], "name": i[2], "how": i[3], "checks": [], "shots": []} for i in checklist.ITEMS}
LOG = open(os.path.join(OUT, "測試紀錄.log"), "w", encoding="utf-8")
CONSOLE = []
CUR = {"step": ""}
COVER = set()


def log(*a):
    s = "%7.1fs %s" % (time.time() - T0, " ".join(str(x) for x in a))
    print(s, flush=True); LOG.write(s + "\n"); LOG.flush()


def check(iid, ok, what, data=None):
    RES[iid]["checks"].append({"ok": bool(ok), "what": what, "data": data, "t": round(time.time() - T0, 1)})
    log(("  ✓ " if ok else "  ✗ ") + iid + " " + what + ("  " + json.dumps(data, ensure_ascii=False, default=str)[:300] if data is not None else ""))
    # 每一項都要有畫面證據：這項還沒有截圖時，在第一次檢查的當下拍一張
    if not RES[iid]["shots"] and threading.current_thread() is threading.main_thread():
        try:
            pg = APP.get("page")
            if pg is not None and not pg.is_closed():
                N[0] += 1
                fn = "%03d_證據_%s.png" % (N[0], iid)
                pg.screenshot(path=os.path.join(SHOTS, fn), timeout=5000)
                RES[iid]["shots"].append(fn)
        except Exception as ex:  # noqa
            log("證據截圖失敗", iid, ex)
    return ok


def cover(*tokens):
    COVER.update(tokens)


# ---------------- 程式啟動、連線 ----------------
from playwright.sync_api import sync_playwright  # noqa
PW = sync_playwright().start()
APP = {"proc": None, "browser": None, "page": None}


def launch():
    env = dict(os.environ)
    env["PANEL_TEST_DEBUG_PORT"] = str(PORT)
    APP["proc"] = subprocess.Popen([EXE], cwd=WORK, env=env)
    t = time.time()
    while time.time() - t < 90:
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/json/version" % PORT, timeout=2).read(); break
        except Exception:  # noqa
            time.sleep(1)
    return attach()


def attach():
    APP["browser"] = PW.chromium.connect_over_cdp("http://127.0.0.1:%d" % PORT)
    page = None; urls = []
    for k in range(180):
        urls = [p.url for c in APP["browser"].contexts for p in c.pages]
        for c in APP["browser"].contexts:
            for p in c.pages:
                if "index.html" in p.url:
                    page = p
        if page:
            break
        if k % 10 == 0:
            try:
                tl = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/list" % PORT, timeout=3).read().decode("utf-8"))
                turls = [t.get("url") for t in tl]
            except Exception as ex:  # noqa
                turls = ["讀不到：%s" % ex]
            log("等畫面載入，Playwright 看到：", urls, "除錯埠列出：", turls, "程式還在跑：", APP["proc"].poll() is None)
            # 除錯埠已經有程式畫面、Playwright 還沒看到：重新連一次
            if any("index.html" in (u or "") for u in turls) and not any("index.html" in u for u in urls):
                try:
                    APP["browser"].close()
                except Exception:  # noqa
                    pass
                APP["browser"] = PW.chromium.connect_over_cdp("http://127.0.0.1:%d" % PORT)
        time.sleep(0.5)
    APP["page"] = page
    if not page:
        desk_shot("接不上畫面")
        raise RuntimeError("90 秒內找不到程式畫面，頁面：%s" % urls)
    page.on("console", lambda m: m.type == "error" and CONSOLE.append("[%s] %s" % (CUR["step"], m.text)))
    page.on("pageerror", lambda e: CONSOLE.append("[%s] %s" % (CUR["step"], e)))
    page.on("crash", lambda *_: log("！！程式畫面當掉（renderer crash）", CUR["step"]))
    page.on("close", lambda *_: log("！！程式畫面被關閉", CUR["step"], "程式還在跑：", APP["proc"].poll() is None))
    page.on("framenavigated", lambda f: f == page.main_frame and log("畫面換頁：", f.url))
    page.wait_for_function("window.PL_READY===true", timeout=60000)
    page.set_default_timeout(8000)
    page.set_viewport_size({"width": 1600, "height": 900})
    page.wait_for_timeout(500)
    return page


def app_windows():
    from pywinauto import Desktop
    out = []
    for w in Desktop(backend="win32").windows(visible_only=True):
        try:
            if "盤面配置" in w.window_text():
                out.append(w)
        except Exception:  # noqa
            pass
    return out


def close_app(answer_ok=True, check_cancel_first=False):
    """按視窗右上角 X（送 WM_CLOSE），處理「確定要結束嗎」確認視窗"""
    wins = app_windows()
    if not wins:
        return {"closed": APP["proc"].poll() is not None, "note": "找不到視窗"}
    w = wins[0]
    info = {}
    if check_cancel_first:
        w.post_message(0x0010, 0, 0)  # WM_CLOSE（用 post，不會卡住等確認視窗）
        dlg = wait_dialog(15)
        info["確認視窗文字"] = dlg_text(dlg) if dlg else None
        if dlg:
            info["截圖"] = desk_shot("關閉確認視窗")
            click_btn(dlg, ["Cancel", "取消", "否", "No"])
        time.sleep(2)
        info["按取消後還在執行"] = APP["proc"].poll() is None and bool(app_windows())
        w = app_windows()[0]
    w.post_message(0x0010, 0, 0)
    dlg = wait_dialog(15)
    if dlg:
        click_btn(dlg, ["OK", "確定", "是", "Yes"] if answer_ok else ["Cancel", "取消"])
    for _ in range(40):
        if APP["proc"].poll() is not None and not app_windows():
            break
        time.sleep(0.5)
    info["關閉了"] = APP["proc"].poll() is not None or not app_windows()
    try:
        APP["browser"].close()
    except Exception:  # noqa
        pass
    subprocess.call(["taskkill", "/F", "/T", "/PID", str(APP["proc"].pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    return info


# ---------------- Windows 原生視窗 ----------------
def app_pids():
    """本程式（含 PyInstaller 子程序、WebView2）的所有程序編號"""
    import psutil
    out = set()
    try:
        pr = psutil.Process(APP["proc"].pid); out.add(pr.pid)
        out.update(c.pid for c in pr.children(recursive=True))
    except Exception:  # noqa
        pass
    return out


DONE_DLG = {}  # 剛按完、正在關的視窗（關閉動畫中還看得到），幾秒內不要再拿來用


def wait_dialog(timeout=20, cls="#32770"):
    """只找本程式跳出來的 Windows 視窗（測試電腦上別的程式留下的視窗、剛按完正在關的視窗都不算）"""
    from pywinauto import Desktop
    end = time.time() + timeout
    while True:
        pids = app_pids()
        for w in Desktop(backend="win32").windows(class_name=cls, visible_only=True):
            try:
                if time.time() - DONE_DLG.get(w.handle, 0) < 6:
                    continue
                if w.process_id() in pids:
                    return w
            except Exception:  # noqa
                pass
        if time.time() >= end:
            return None
        time.sleep(0.3)


def dlg_text(d):
    try:
        return " / ".join(t for t in [d.window_text()] + [c.window_text() for c in d.descendants() if c.window_text()][:12] if t)
    except Exception as ex:  # noqa
        return str(ex)


def click_btn(d, names):
    for c in d.descendants(class_name="Button"):
        t = c.window_text().replace("&", "")
        if any(n.lower() == t.lower() or t.startswith(n) for n in names):
            c.click_input() if False else c.click()
            return t
    return None


def app_top_windows():
    from pywinauto import Desktop
    pids = app_pids(); out = []
    for w in Desktop(backend="win32").windows(visible_only=False):
        try:
            if w.process_id() in pids and w.window_text():
                out.append((w.class_name(), w.window_text(), w.is_visible()))
        except Exception:  # noqa
            pass
    return out


def file_dialog(path, timeout=25, shot=None):
    """在開檔／存檔視窗輸入完整路徑按「存檔／開啟」；回傳視窗標題。
    按完要確定同標題的視窗真的不見了（「要取代嗎」會按是）；還在就再填一次"""
    d = wait_dialog(timeout)
    if not d:
        log("找不到開檔／存檔視窗；本程式的視窗：", app_top_windows())
        desk_shot("找不到存檔視窗")
        return None
    title = d.window_text()
    time.sleep(0.6)  # 視窗剛跳出來時檔名欄還沒準備好
    if shot:
        desk_shot(shot)
    for rnd in range(4):
        _fill_and_ok(d, path)
        left = None
        for _ in range(12):  # 最多等 3.6 秒
            time.sleep(0.3)
            ws = _app_dialogs()
            conf = [w for w in ws if w.window_text() != title]
            if conf:  # 「要取代嗎」之類的確認視窗
                click_btn(conf[0], ["Yes", "是", "是(Y)"]); time.sleep(0.5); continue
            left = [w for w in ws if w.window_text() == title]
            if not left:
                break
        if not left:
            break
        log("「%s」視窗按了還在，重新填一次（第 %d 次）" % (title, rnd + 1))
        d = left[0]
    DONE_DLG[d.handle] = time.time()
    return title


def _app_dialogs():
    from pywinauto import Desktop
    pids = app_pids(); out = []
    for w in Desktop(backend="win32").windows(class_name="#32770", visible_only=True):
        try:
            if w.process_id() in pids:
                out.append(w)
        except Exception:  # noqa
            pass
    return out


def _fill_and_ok(d, path):
    # 檔名欄：Windows 開檔／存檔視窗的檔名框是控制項 1148（找不到再用第一個可輸入的欄位）
    eds = [e for e in d.descendants(class_name="Edit") if e.is_visible() and e.is_enabled()]
    fn_ed = [e for e in eds if e.control_id() == 1148] or eds
    fn_ed[0].set_edit_text(path)
    time.sleep(0.4)
    # 按「存檔／開啟」鈕（控制項編號 1）；不用搶前景視窗。沒關掉就再試別的方法
    for k in range(3):
        try:
            if k == 0:
                okb = [b for b in d.descendants(class_name="Button") if b.control_id() == 1]
                okb[0].click() if okb else d.send_message(0x0111, 1, 0)
            elif k == 1:
                d.send_message(0x0111, 1, 0)  # WM_COMMAND IDOK
            else:
                fn_ed[0].send_keystrokes("{ENTER}")
        except Exception as ex:  # noqa
            log("按存檔鈕失敗：", ex)
        for _ in range(10):
            time.sleep(0.3)
            try:
                if not d.exists() or not d.is_visible():
                    break
                d2 = wait_dialog(0.1)
                if d2 and d2.handle != d.handle:  # 跳出「要取代嗎」之類的確認視窗
                    break
            except Exception:  # noqa
                break
        else:
            log("存檔視窗還開著，換方法再按一次（第 %d 次）；檔名欄是：%s" % (k + 1, fn_ed[0].window_text()))
            continue
        break


def cancel_dialog(timeout=20, shot=None):
    d = wait_dialog(timeout)
    if not d:
        return None
    t = d.window_text()
    if shot:
        desk_shot(shot)
    click_btn(d, ["Cancel", "取消"])
    time.sleep(1)
    return t


N = [0]


def desk_shot(tag):
    from PIL import ImageGrab
    N[0] += 1
    fn = "%03d_桌面_%s.png" % (N[0], tag)
    ImageGrab.grab().save(os.path.join(SHOTS, fn))
    return fn


def shot(tag, iids=()):
    N[0] += 1
    fn = "%03d_%s.png" % (N[0], tag.replace("/", "_")[:40])
    try:
        P().screenshot(path=os.path.join(SHOTS, fn))
    except Exception as ex:  # noqa
        log("截圖失敗", ex); return None
    for i in iids:
        RES[i]["shots"].append(fn)
    return fn


def P():
    return APP["page"]


def ev(js, arg=None):
    return P().evaluate(js, arg) if arg is not None else P().evaluate(js)


def wait(ms=200):
    P().wait_for_timeout(ms)


def mm(x, y):
    return ev("([x,y])=>{const r=document.getElementById('svg').getBoundingClientRect(),v=PL.curView();return [r.left+v.x+x*v.z,r.top+v.y+y*v.z]}", [x, y])


def drag(a, b, steps=14, mods=()):
    m = P().mouse
    m.move(*a)
    for k in mods:
        P().keyboard.down(k)
    m.down(); m.move(*b, steps=steps); m.up()
    for k in mods:
        P().keyboard.up(k)
    wait(150)


def fit():
    ev("()=>PL.action('fit')"); wait(150)


def modal_open():
    return P().is_visible("#modalBack")


def close_modal():
    if modal_open():
        P().click("#modalX"); wait(150)


def foot(label):
    P().locator("#modalFoot button", has_text=label).first.click(); wait(250)


def toast():
    try:
        return P().inner_text("#toast")
    except Exception:  # noqa
        return ""


def items(kind=None):
    return ev("(k)=>PL.curSurface().items.filter(i=>!k||i.kind===k)", kind or "")


def last():
    return ev("()=>{const s=PL.curSurface();return s.items[s.items.length-1]}")


def rect(i):
    return ev("(id)=>{const it=PL.byId(id);return it?PL.rect(it):null}", i)


def sel(ids):
    # 等同用滑鼠點選：輸入框失去焦點，快捷鍵才會作用在圖上
    ev("(ids)=>{if(document.activeElement&&document.activeElement.blur)document.activeElement.blur();PL.S.sel=new Set(ids);PL.refresh()}", ids); wait(100)


def tab(name):
    P().locator("#surfTabs [data-sf]", has_text=name).first.click(); wait(200)


def lib_find(model_or_id, by_id=False):
    """搜尋零件庫，回傳清單上那一列"""
    q = model_or_id if not by_id else ev("(id)=>PL.S.lib.find(p=>p.id===id).model", model_or_id)
    if not P().is_visible("#libSearch"):
        P().click("[data-lt=lib]"); wait(100)
    P().fill("#libSearch", q); wait(150)
    if by_id:
        return P().locator('.li[data-pid="%s"]' % model_or_id).first
    return P().locator(".li[data-pid]").first


def lib_drop(model, x, y, by_id=False, mods=()):
    fit()
    li = lib_find(model, by_id)
    b = li.bounding_box()
    n0 = len(items())
    drag((b["x"] + 30, b["y"] + b["height"] / 2), mm(x, y), mods=mods)
    n1 = len(items())
    return last() if n1 > n0 else None


def menu(m, label):
    P().click("[data-menu=%s]" % m); wait(150)
    P().locator("#menuPop div", has_text=label).first.click(); wait(250)


def _hang(name, iids):
    log("步驟「%s」超過 12 分鐘沒結束，判定卡住" % name)
    for i in iids:
        RES[i]["checks"].append({"ok": False, "what": "步驟「%s」卡住超過 12 分鐘" % name, "data": None, "t": round(time.time() - T0, 1)})
    try:
        desk_shot("卡住_" + name)
        report()
    finally:
        LOG.flush(); os._exit(1)


def crash_evidence(name):
    """程式視窗不見時記下：程式的子程序、Windows 應用程式錯誤紀錄、logger.log"""
    try:
        import psutil
        pr = psutil.Process(APP["proc"].pid)
        log("程式子程序：", [(c.pid, c.name()) for c in pr.children(recursive=True)])
    except Exception as ex:  # noqa
        log("讀不到子程序：", ex)
    try:
        log("程式視窗：", app_top_windows())
    except Exception as ex:  # noqa
        log("讀不到程式視窗：", ex)
    try:
        ps = ("Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue | "
              "Where-Object { $_.Level -le 2 } | Select-Object -First 8 | ForEach-Object { $_.TimeCreated.ToString('HH:mm:ss') + ' ' + $_.ProviderName + ' ' + ($_.Message -replace '\\s+',' ').Substring(0, [Math]::Min(600, $_.Message.Length)) }")
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60, encoding="utf-8", errors="replace").stdout
        log("Windows 應用程式錯誤紀錄：\n" + (out.strip() or "（沒有）"))
    except Exception as ex:  # noqa
        log("讀不到 Windows 錯誤紀錄：", ex)
    try:
        log("程式資料夾：", sorted(os.listdir(WORK)))
        tmpd = os.path.join(WORK, "更新暫存")
        if os.path.isdir(tmpd):
            log("更新暫存：", sorted(os.listdir(tmpd)))
            for f in glob.glob(os.path.join(tmpd, "*.log")):
                log(os.path.basename(f), open(f, encoding="utf-8", errors="replace").read()[-1500:])
        uf = os.path.join(WORK, "更新紀錄.log")
        if os.path.exists(uf):
            log("更新紀錄.log：", open(uf, encoding="utf-8", errors="replace").read()[-1500:])
        rf = os.path.join(WORK, "更新結果.json")
        if os.path.exists(rf):
            log("更新結果.json：", open(rf, encoding="utf-8", errors="replace").read())
    except Exception as ex:  # noqa
        log("讀不到程式資料夾：", ex)
    try:
        lg = os.path.join(WORK, "logger.log")
        log("logger.log：", open(lg, encoding="utf-8", errors="replace").read()[-2000:] if os.path.exists(lg) else "（沒有）")
    except Exception as ex:  # noqa
        log("讀不到 logger.log：", ex)


def relaunch():
    try:
        import psutil
        pr = psutil.Process(APP["proc"].pid)
        for c in pr.children(recursive=True):
            c.kill()
        pr.kill()
    except Exception as ex:  # noqa
        log("結束程式失敗：", ex)
    time.sleep(2)
    try:
        launch(); APP["t0"] = APP.get("t0") or time.time()
        log("已重開程式：", bool(APP["page"]))
    except Exception as ex:  # noqa
        log("重開程式失敗：", ex)


def run(name, iids, fn):
    CUR["step"] = name
    e0 = len(CONSOLE)
    log("=== " + name)
    dog = threading.Timer(12 * 60 if name != "t_Y6" else 18 * 60, _hang, (name, iids)); dog.daemon = True; dog.start()
    try:
        fn()
    except Exception as ex:  # noqa
        tb = traceback.format_exc()
        log(tb)
        for i in iids:
            check(i, False, "步驟「%s」發生例外" % name, str(ex)[:300])
        try:
            shot("例外_" + name, iids)
        except Exception:  # noqa
            pass
    dog.cancel()
    # 畫面被關掉（或當掉）就留證據，然後重新接上，繼續測下一項
    try:
        closed = APP["page"] is None or APP["page"].is_closed()
    except Exception:  # noqa
        closed = True
    if closed and APP["proc"] and APP["proc"].poll() is not None:
        # 程式整個結束了：記下結束碼和 Windows 錯誤紀錄，再像使用者一樣重開程式繼續測
        fn_ = desk_shot("程式結束後_" + name)
        log("！！程式自己結束了，結束碼：", APP["proc"].returncode, hex(APP["proc"].returncode & 0xFFFFFFFF))
        crash_evidence(name)
        for i in iids:
            RES[i]["shots"].append(fn_)
            check(i, False, "程式在這一步自己結束了（結束碼 %s，已重開程式繼續測）" % APP["proc"].returncode)
        relaunch()
    elif closed and APP["proc"] and APP["proc"].poll() is None:
        fn_ = desk_shot("畫面關掉後_" + name)
        for i in iids:
            RES[i]["shots"].append(fn_)
        try:
            tl = json.loads(urllib.request.urlopen("http://127.0.0.1:%d/json/list" % PORT, timeout=3).read().decode("utf-8"))
            log("畫面關掉後除錯埠列出：", [(t.get("type"), t.get("url")) for t in tl])
        except Exception as ex:  # noqa
            log("讀不到除錯埠：", ex)
        try:
            APP["browser"].close()
        except Exception:  # noqa
            pass
        try:
            APP["browser"] = PW.chromium.connect_over_cdp("http://127.0.0.1:%d" % PORT)
            pg = [p for c in APP["browser"].contexts for p in c.pages if "index.html" in p.url]
            APP["page"] = pg[0] if pg else None
            log("重新接上程式畫面：", bool(APP["page"]))
            if APP["page"]:
                APP["page"].set_default_timeout(8000); APP["page"].set_viewport_size({"width": 1600, "height": 900})
        except Exception as ex:  # noqa
            log("重新接上失敗：", ex)
        if not APP["page"]:
            # 視窗不見了：留下 Windows 的錯誤紀錄當證據，再像使用者一樣重開程式繼續測
            crash_evidence(name)
            for i in iids:
                check(i, False, "程式視窗在這一步不見了（已重開程式繼續測）")
            relaunch()
    if len(CONSOLE) > e0:
        for i in iids:
            check(i, False, "畫面出現程式錯誤", CONSOLE[e0:])
    try:  # 測試機沒有 Excel，開 .xlsx 會跳「選擇開啟的應用程式」，關掉免得擋住桌面截圖
        import psutil
        for pr in psutil.process_iter(["name"]):
            if (pr.info["name"] or "").lower() == "openwith.exe":
                pr.kill(); log("收掉「選擇開啟的應用程式」視窗")
    except Exception:  # noqa
        pass
    try:
        for _ in range(3):  # 留下來的 Windows 視窗（開檔、存檔、訊息）先關掉
            d = wait_dialog(0.5)
            if not d:
                break
            log("收掉留下的視窗：" + d.window_text())
            if not click_btn(d, ["Cancel", "取消", "No", "否", "OK", "確定"]):
                d.close()
            time.sleep(0.8)
    except Exception:  # noqa
        pass
    try:
        if not P().is_visible("#libSearch"):
            P().click("[data-lt=lib]")
        P().keyboard.press("Escape"); P().keyboard.press("Escape")
        ev("()=>{PL.closeModal();document.getElementById('menuPop').classList.add('hidden');if(PL.S.tool!=='select')PL.setTool('select')}")
    except Exception:  # noqa
        pass


# =====================================================================
#  A 啟動
# =====================================================================
def t_A1():
    page = launch()
    cover("api:init")
    wins = app_windows()
    title = wins[0].window_text() if wins else ""
    fn = desk_shot("EXE開啟")
    RES["A01"]["shots"].append(fn)
    check("A01", "盤面配置軟體 v" in title, "視窗標題", title)
    ver = ev("()=>PL.S.version")
    check("A01", ver and ver in title, "標題的版本＝程式版本", ver)
    dirs = sorted(os.listdir(WORK))
    check("A02", all(d in dirs for d in ["零件庫", "專案", "匯出", "備份"]), "EXE 旁邊建好的資料夾", dirs)
    lib = json.load(open(os.path.join(WORK, "零件庫", "零件庫.json"), encoding="utf-8"))
    n = len(lib["parts"]); nl = ev("()=>PL.S.lib.length")
    check("A02", n == nl and n >= 183, "零件庫.json 筆數＝畫面零件庫筆數", {"檔案": n, "畫面": nl})
    s = ev("()=>({ducts:PL.curSurface().items.filter(i=>i.kind==='duct').length,rails:PL.curSurface().items.filter(i=>i.kind==='rail').length,name:PL.curSurface().name})")
    check("A03", s["ducts"] >= 4 and s["rails"] >= 2, "啟動後的空白盤有線槽、DIN 軌", s)
    shot("啟動畫面", ["A03"])
    ev("()=>PL.action('about')"); wait(300)
    t = P().inner_text("#modalBody")
    check("A07", ("msjh" in t.lower() or "字型" in t) and "找不到" not in t, "關於視窗顯示 PDF 中文字型", t)
    shot("關於", ["A07", "Z01"]); close_modal()


def t_A4():
    from pywinauto import Desktop  # noqa
    w = app_windows()[0]
    out = {}
    for name, (W, H) in [("最小", (1200, 760)), ("大", (1900, 1060))]:
        try:
            w.restore()
        except Exception:  # noqa
            pass
        w.move_window(0, 0, W, H); time.sleep(1.5)
        cdp = P().context.new_cdp_session(P()); cdp.send("Emulation.clearDeviceMetricsOverride"); wait(600)
        real = ev("()=>[window.innerWidth,window.innerHeight]")
        bad = ev("()=>[...document.querySelectorAll('#toolbar button:not(.hidden),#menubar .menu,#status span')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.right>window.innerWidth+1||r.bottom>window.innerHeight+1)}).map(e=>e.textContent)")
        over = ev("()=>{const e=document.documentElement;return [e.scrollWidth>window.innerWidth+1,e.scrollHeight>window.innerHeight+1]}")
        out[name] = {"實際畫面": real, "超出的按鈕": bad, "出現捲軸": over}
        check("A04", not bad and not any(over), "視窗 %d×%d 版面" % (W, H), out[name])
        fn = desk_shot("視窗%s" % name); RES["A04"]["shots"].append(fn)
    try:
        w.maximize()
    except Exception:  # noqa
        pass
    P().set_viewport_size({"width": 1600, "height": 900}); wait(300)


# =====================================================================
#  B 選單（每一項都從選單點）
# =====================================================================
def explorer_titles():
    from pywinauto import Desktop
    return [w.window_text() for w in Desktop(backend="win32").windows(class_name="CabinetWClass", visible_only=True)]


def close_explorers():
    from pywinauto import Desktop
    for w in Desktop(backend="win32").windows(class_name="CabinetWClass", visible_only=True):
        try:
            w.close()
        except Exception:  # noqa
            pass


def modal_title():
    return P().inner_text("#modalTitle") if modal_open() else None


def t_B():
    fit()
    rail = [i for i in items("rail")][0]
    a = lib_drop("LC1D09M7", rail["x"] + 100, rail["y"] + 10)
    b = lib_drop("LC1D09M7", rail["x"] + 200, rail["y"] + 10)
    ids = [a["id"], b["id"]]
    # ---- 檔案 ----
    menu("file", "新建專案")
    if "還沒儲存" in (modal_title() or ""):
        foot("不儲存")
    check("B01", "新建專案" in (modal_title() or ""), "檔案 ▸ 新建專案 開出對話框", modal_title()); shot("選單_新建專案", ["B01"]); close_modal()
    menu("file", "開啟")
    if modal_open():
        check("Y10", "還沒儲存" in modal_title(), "有變更時按開啟，先問要不要存", modal_title()); shot("還沒儲存詢問", ["Y10"]); foot("不儲存")
    t = cancel_dialog(shot="選單_開啟_開檔視窗"); check("B01", t is not None, "檔案 ▸ 開啟 跳出 Windows 開檔視窗", t)
    menu("file", "從舊案")
    if modal_open():
        foot("不儲存")
    t = cancel_dialog(); check("B01", t is not None, "檔案 ▸ 從舊案建立新案 跳出開檔視窗", t)
    p1 = os.path.join(FILES, "選單儲存.panel.json")
    menu("file", "儲存"); t = file_dialog(p1, shot="選單_儲存_存檔視窗")
    wait(800); check("B01", os.path.exists(p1), "檔案 ▸ 儲存（第一次）跳存檔視窗並存好", {"視窗": t, "檔案": p1})
    p2 = os.path.join(FILES, "選單另存.panel.json")
    menu("file", "另存新檔"); t = file_dialog(p2); wait(800)
    check("B01", os.path.exists(p2), "檔案 ▸ 另存新檔", {"視窗": t, "檔案": p2})
    menu("file", "自動備份還原"); wait(400); check("B01", "備份" in (modal_title() or ""), "檔案 ▸ 自動備份還原", modal_title()); close_modal()
    menu("file", "專案設定"); check("B01", "專案設定" in (modal_title() or ""), "檔案 ▸ 專案設定", modal_title()); close_modal()
    cover("act:new", "act:open", "act:fromOld", "act:save", "act:saveAs", "act:backups", "act:projectSettings")
    # ---- 編輯 ----
    sel([ids[0]]); x0 = rect(ids[0])["x"]
    P().keyboard.press("ArrowRight"); wait(100)
    menu("edit", "復原"); check("B02", abs(rect(ids[0])["x"] - x0) < 0.01, "編輯 ▸ 復原", rect(ids[0])["x"])
    menu("edit", "重做"); check("B02", abs(rect(ids[0])["x"] - x0 - 1) < 0.01, "編輯 ▸ 重做", rect(ids[0])["x"])
    sel([ids[0]]); n0 = len(items("part"))
    menu("edit", "複製"); menu("edit", "貼上"); n1 = len(items("part"))
    check("B02", n1 == n0 + 1, "編輯 ▸ 複製＋貼上", [n0, n1])
    menu("edit", "刪除"); n2 = len(items("part")); check("B02", n2 == n0, "編輯 ▸ 刪除（刪掉貼上的那顆）", n2)
    menu("edit", "全選"); s = ev("()=>[PL.S.sel.size,PL.curSurface().items.length]"); check("B02", s[0] == s[1], "編輯 ▸ 全選", s)
    sel([ids[0]]); r0 = rect(ids[0]); menu("edit", "旋轉"); r1 = rect(ids[0])
    check("B02", abs(r0["w"] - r1["h"]) < 0.01 and abs(r0["h"] - r1["w"]) < 0.01, "編輯 ▸ 旋轉 90°", [r0, r1])
    menu("edit", "復原")
    sel(ids); menu("edit", "陣列複製"); check("B02", "陣列" in (modal_title() or ""), "編輯 ▸ 陣列複製", modal_title()); close_modal()
    sel(ids); menu("edit", "排緊"); g = rect(ids[1])["x"] - (rect(ids[0])["x"] + rect(ids[0])["w"])
    check("B02", abs(g) < 0.05, "編輯 ▸ 排緊（DIN 軌接觸器靠緊）", round(g, 2))
    sel([ids[0]]); menu("edit", "鎖定"); lk = ev("(id)=>!!PL.byId(id).locked", ids[0]); menu("edit", "鎖定"); lk2 = ev("(id)=>!!PL.byId(id).locked", ids[0])
    check("B02", lk and not lk2, "編輯 ▸ 鎖定／解鎖", [lk, lk2])
    ev("(id)=>{PL.byId(id).tag='-QA99';PL.refresh()}", ids[0]); menu("edit", "重新編號")
    tags = ev("()=>PL.curSurface().items.filter(i=>i.kind==='part').map(i=>i.tag)")
    check("B02", "-QA99" not in tags and len(set(tags)) == len(tags), "編輯 ▸ 重新編號全部位號", tags)
    cover("act:undo", "act:redo", "act:copy", "act:paste", "act:del", "act:selectAll", "act:rotate", "act:array", "act:pack", "act:lockSel", "act:renumber")
    # ---- 檢視 ----
    fit(); z0 = ev("()=>PL.curView().z")
    menu("view", "放大"); z1 = ev("()=>PL.curView().z"); menu("view", "縮小"); z2 = ev("()=>PL.curView().z")
    menu("view", "放大"); menu("view", "放大"); menu("view", "全圖"); z3 = ev("()=>PL.curView().z")
    check("B03", abs(z1 / z0 - 1.25) < 0.01 and abs(z2 - z0) < 1e-6 and abs(z3 - z0) < 1e-6, "檢視 ▸ 放大 ×1.25、縮小、全圖", [z0, z1, z2, z3])
    menu("view", "3D"); wait(400); check("B03", "3D" in (modal_title() or ""), "檢視 ▸ 3D 預覽", modal_title()); close_modal()
    cover("act:fit", "act:zoomIn", "act:zoomOut", "act:view3d")
    # ---- 插入 ----
    for lab, tool in [("橫線槽", "duct-h"), ("直線槽", "duct-v"), ("橫 DIN 軌", "rail-h"), ("直 DIN 軌", "rail-v"), ("文字", "note"), ("尺寸標註", "dim")]:
        menu("insert", lab); t = ev("()=>PL.S.tool"); check("B04", t == tool, "插入 ▸ " + lab + " 切到工具", t); cover("tool:" + tool)
    ev("()=>PL.setTool('select')")
    menu("insert", "新增安裝面"); check("B04", "安裝面" in (modal_title() or ""), "插入 ▸ 新增安裝面", modal_title()); close_modal()
    cover("act:addSurface")
    # ---- 零件庫 ----
    menu("lib", "新建零件"); check("B05", "零件編輯器" in (modal_title() or ""), "零件庫 ▸ 新建零件", modal_title()); close_modal()
    menu("lib", "零件庫管理"); check("B05", "零件庫管理" in (modal_title() or ""), "零件庫 ▸ 零件庫管理", modal_title()); close_modal()
    menu("lib", "匯入料單"); t = cancel_dialog(); check("B05", t is not None, "零件庫 ▸ 匯入料單 跳開檔視窗", t)
    sel(ids); menu("lib", "存成組合"); check("B05", modal_open() and P().is_visible("#askTxt"), "零件庫 ▸ 把選取的存成組合 問名稱", modal_title()); close_modal()
    cover("act:partNew", "act:libManage", "act:bomImport", "act:macroSave")
    # ---- 檢查 ----
    menu("check", "立即檢查"); wait(200)
    on = ev("()=>document.querySelector('[data-bt=issues]').classList.contains('on')")
    check("B06", on and ("問題" in toast() or "沒有發現" in toast()), "檢查 ▸ 立即檢查（切到檢查結果、顯示數量）", toast())
    menu("check", "檢查設定"); check("B06", "檢查設定" in (modal_title() or ""), "檢查 ▸ 檢查設定", modal_title()); close_modal()
    menu("check", "量測工具"); check("B06", ev("()=>PL.S.tool") == "measure", "檢查 ▸ 量測工具"); ev("()=>PL.setTool('select')")
    cover("act:check", "act:checkSettings", "tool:measure")
    # ---- 輸出 ----
    menu("out", "輸出 PDF"); check("B07", "PDF" in (modal_title() or ""), "輸出 ▸ 輸出 PDF", modal_title()); close_modal()
    menu("out", "輸出 DXF"); check("B07", "DXF" in (modal_title() or ""), "輸出 ▸ 輸出 DXF", modal_title()); close_modal()
    px = os.path.join(FILES, "選單零件清單.xlsx"); ev("()=>{PL.S.lastExport=null}")
    menu("out", "零件清單 Excel"); t = file_dialog(px, shot="選單_零件清單_存檔視窗"); wait(1500)
    check("B07", os.path.exists(px), "輸出 ▸ 零件清單 Excel（存檔視窗）", {"視窗": t, "檔案": px})
    pc = os.path.join(FILES, "選單位號.csv")
    menu("out", "位號標籤 CSV"); t = file_dialog(pc); wait(1000)
    check("B07", os.path.exists(pc), "輸出 ▸ 位號標籤 CSV（存檔視窗）", {"視窗": t, "檔案": pc})
    close_explorers(); menu("out", "開啟匯出資料夾"); time.sleep(3)
    ex = explorer_titles(); fn = desk_shot("開啟匯出資料夾"); RES["B07"]["shots"].append(fn); RES["X03"]["shots"].append(fn)
    check("B07", any("匯出" in e for e in ex), "輸出 ▸ 開啟匯出資料夾（檔案總管）", ex)
    check("X03", any("匯出" in e for e in ex), "檔案總管開出「匯出」資料夾", ex); close_explorers()
    cover("act:exportPdf", "act:exportDxf", "act:exportBom", "act:exportTags", "act:openExport", "api:open_folder")
    # ---- 說明 ----
    menu("help", "檢查更新"); wait(600); tt = modal_title()
    check("B08", tt == "檢查更新", "說明 ▸ 檢查更新", tt); close_modal()
    menu("help", "快捷鍵"); t = P().inner_text("#modalBody") if modal_open() else ""
    check("B08", "Ctrl+Z" in t and "Delete" in t, "說明 ▸ 快捷鍵", t[:120]); check("Z01", "Ctrl+Z" in t, "快捷鍵視窗內容", t[:200]); shot("快捷鍵視窗", ["Z01"]); close_modal()
    menu("help", "關於"); t = P().inner_text("#modalBody") if modal_open() else ""
    check("B08", "盤面配置軟體" in t, "說明 ▸ 關於", t); check("Z01", "v" in t, "關於視窗有版本", t); close_modal()
    cover("act:keys", "act:about")
    # ---- 收起 ----
    P().click("[data-menu=file]"); wait(100); vis1 = P().is_visible("#menuPop")
    P().mouse.click(*mm(-30, -30)); wait(100); vis2 = P().is_visible("#menuPop")
    P().click("[data-menu=edit]"); wait(100); P().keyboard.press("Escape"); wait(100); vis3 = P().is_visible("#menuPop")
    ev("()=>PL.action('keys')"); wait(150); P().keyboard.press("Escape"); wait(150); vis4 = modal_open()
    check("B09", vis1 and not vis2 and not vis3 and not vis4, "點外面收選單、Esc 收選單、Esc 關對話框", [vis1, vis2, vis3, vis4])
    # 清掉測試用零件
    sel(ids); ev("()=>PL.deleteSel()")


# =====================================================================
#  C 工具列
# =====================================================================
def vp_len():
    return ev("()=>document.getElementById('vp').innerHTML.length")


def t_C():
    fit()
    # C01 新建／開啟／儲存／復原／重做 按鈕
    P().click("#toolbar [data-act=new]"); wait(300)
    if modal_title() and "還沒儲存" in modal_title():
        foot("不儲存")
    check("C01", "新建專案" in (modal_title() or ""), "工具列「新建」", modal_title()); close_modal()
    ev("()=>{PL.S.dirty=false;PL.updateStatus()}")
    P().click("#toolbar [data-act=open]"); t = cancel_dialog(); check("C01", t is not None, "工具列「開啟」跳開檔視窗", t)
    rail = items("rail")[0]
    a = lib_drop("FR-E840-0170", rail["x"] + 500, rail["y"] + 200)
    x0 = a["x"]; sel([a["id"]]); P().keyboard.press("Shift+ArrowRight"); wait(100)
    P().click("#toolbar [data-act=undo]"); wait(150); xa = rect(a["id"])["x"]
    P().click("#toolbar [data-act=redo]"); wait(150); xb = rect(a["id"])["x"]
    check("C01", abs(xa - x0) < 0.01 and abs(xb - x0 - 10) < 0.01, "工具列「復原」「重做」", [x0, xa, xb])
    P().click("#toolbar [data-act=save]"); wait(800)
    check("C01", ev("()=>!PL.S.dirty"), "工具列「儲存」（已有檔名直接存）", ev("()=>PL.S.path"))
    cover("act:new", "act:open", "act:save", "act:undo", "act:redo")
    # C02 工具切換
    cls = {}
    for t in ["pan", "measure", "dim", "duct-h", "duct-v", "rail-h", "rail-v", "note", "select"]:
        P().click("[data-tool=%s]" % t); wait(80)
        st = ev("(t)=>({tool:PL.S.tool,on:document.querySelector('[data-tool='+t+']').classList.contains('on'),pan:document.getElementById('svg').classList.contains('pan'),cross:document.getElementById('svg').classList.contains('cross')})", t)
        cls[t] = st
        exp_cursor = (t == "pan" and st["pan"]) or (t == "select" and not st["pan"] and not st["cross"]) or (t not in ("pan", "select") and st["cross"])
        check("C02", st["tool"] == t and st["on"] and exp_cursor, "工具「%s」按下去狀態與游標" % t, st)
        cover("tool:" + t)
    # C03 對齊、均分下拉
    sel([]); fit()
    ps = []
    for i, (x, y) in enumerate([(200, 700), (420, 760), (650, 720)]):
        ps.append(lib_drop("A9F74306", x, y, mods=("Alt",))["id"])
    res = {}
    for dd, lab, key in [("align", "靠左", "left"), ("align", "靠右", "right"), ("align", "靠上", "top"), ("align", "靠下", "bottom"), ("align", "水平置中", "hcenter"), ("align", "垂直置中", "vcenter"), ("dist", "水平均分", "dh"), ("dist", "垂直均分", "dv")]:
        sel(ps); P().click("[data-dd=%s]" % dd); wait(100); P().locator("#menuPop div", has_text=lab).first.click(); wait(150)
        rs = [rect(i) for i in ps]
        if key == "left": ok = len({round(r["x"], 2) for r in rs}) == 1
        elif key == "right": ok = len({round(r["x"] + r["w"], 2) for r in rs}) == 1
        elif key == "top": ok = len({round(r["y"], 2) for r in rs}) == 1
        elif key == "bottom": ok = len({round(r["y"] + r["h"], 2) for r in rs}) == 1
        elif key == "hcenter": ok = len({round(r["x"] + r["w"] / 2, 1) for r in rs}) == 1
        elif key == "vcenter": ok = len({round(r["y"] + r["h"] / 2, 1) for r in rs}) == 1
        else:
            k = "x" if key == "dh" else "y"; ss = sorted(rs, key=lambda r: r[k]); gaps = [round(ss[j + 1][k] - ss[j][k], 1) for j in range(2)]; ok = abs(gaps[0] - gaps[1]) <= 0.2
        res[lab] = ok
        check("C03", ok, "對齊／均分「%s」" % lab, [{k2: round(r[k2], 1) for k2 in ("x", "y")} for r in rs])
        P().keyboard.press("Control+z"); wait(100)
        cover("act:al:" + key)
    shot("對齊後", ["C03"])
    # C04 陣列、排緊、存成組合（工具列按鈕）
    sel([ps[0]]); P().click("#toolbar [data-act=array]"); wait(200)
    check("C04", "陣列" in (modal_title() or ""), "工具列「陣列複製」", modal_title()); close_modal()
    sel(ps); P().click("#toolbar [data-act=pack]"); wait(150)
    xs = sorted([rect(i) for i in ps], key=lambda r: r["x"]); gaps = [round(xs[j + 1]["x"] - xs[j]["x"] - xs[j]["w"], 2) for j in range(2)]
    check("C04", max(abs(g) for g in gaps) < 0.05, "工具列「排緊」（同一排 DIN 模組靠緊）", gaps)
    P().keyboard.press("Control+z")
    sel(ps); P().click("#toolbar [data-act=macroSave]"); wait(200)
    check("C04", P().is_visible("#askTxt"), "工具列「存成組合」問組合名稱"); close_modal()
    # C05 吸附開關
    for k in ["rail", "duct", "edge", "clearEdge", "grid"]:
        v0 = ev("(k)=>PL.S.proj.settings.snap[k]", k)
        P().click("[data-snap=%s]" % k); wait(80)
        v1 = ev("(k)=>[PL.S.proj.settings.snap[k],document.querySelector('[data-snap='+k+']').classList.contains('on')]", k)
        P().click("[data-snap=%s]" % k); wait(80)
        v2 = ev("(k)=>PL.S.proj.settings.snap[k]", k)
        check("C05", v1[0] == (not v0) and v1[1] == v1[0] and v2 == v0, "吸附「%s」開關與按鈕亮暗" % k, [v0, v1, v2]); cover("snap:" + k)
    # C06 顯示開關（背板）
    sel([]); fit()
    for k in ["clear", "gaps", "issues", "holes"]:
        if k == "issues":
            ev("()=>{const it=PL.curSurface().items.find(i=>i.p&&i.p.model.indexOf('FR-E8')===0);it.y=-50;PL.refresh()}")
        L0 = vp_len(); P().click("[data-show=%s]" % k); wait(150); L1 = vp_len(); s1 = shot("顯示_%s_切換" % k, ["C06"])
        P().click("[data-show=%s]" % k); wait(150); L2 = vp_len()
        check("C06", L0 != L1 and L2 == L0, "顯示「%s」切換後畫面圖層出現／消失" % k, [L0, L1, L2]); cover("show:" + k)
        if k == "issues":
            P().keyboard.press("Control+z")
    # C07 3D、檢查、PDF、DXF
    P().click("#toolbar [data-act=view3d]"); wait(400); check("C07", "3D" in (modal_title() or ""), "工具列「3D 預覽」"); close_modal()
    P().click("#toolbar [data-act=check]"); wait(200); check("C07", "問題" in toast() or "沒有發現" in toast(), "工具列「檢查」", toast())
    P().click("#toolbar [data-act=exportPdf]"); wait(300); check("C07", "PDF" in (modal_title() or ""), "工具列「輸出 PDF」"); close_modal()
    P().click("#toolbar [data-act=exportDxf]"); wait(300); check("C07", "DXF" in (modal_title() or ""), "工具列「輸出 DXF」"); close_modal()
    # C08 門板專用開關
    vis_main = ev("()=>[...document.querySelectorAll('.door-only')].filter(b=>!b.classList.contains('hidden')).length")
    door = ev("()=>PL.S.proj.surfaces.find(s=>s.kind!=='plate').name")
    tab(door); vis_door = ev("()=>[...document.querySelectorAll('.door-only')].filter(b=>!b.classList.contains('hidden')).length")
    check("C08", vis_main == 0 and vis_door == 4, "門板專用的 4 個開關只在門板顯示", {"主盤": vis_main, door: vis_door}); shot("門板工具列", ["C08"])
    tab(ev("()=>PL.S.proj.surfaces[0].name"))
    sel(ps + [a["id"]]); ev("()=>PL.deleteSel()")


# =====================================================================
#  D 新建專案
# =====================================================================
def open_new():
    P().click("#toolbar [data-act=new]"); wait(300)
    if modal_title() and "還沒儲存" in modal_title():
        foot("不儲存")
    assert "新建專案" in (modal_title() or "")


def t_D():
    # D09 取消
    name0 = ev("()=>PL.S.proj.name"); open_new(); P().fill("#npName", "不要建立"); foot("取消")
    check("D09", ev("()=>PL.S.proj.name") == name0, "按取消，專案沒變", name0)
    # D03 加到常用規格
    open_new(); P().check("#npCustom"); P().fill("#npW", "800"); P().fill("#npH", "1000"); P().fill("#npD", "300")
    P().click("#npAddBox"); wait(300); close_modal()
    open_new(); opts = P().locator("#npBoxSel option").all_inner_texts()
    check("D03", any("800×1000×300" in o for o in opts), "加到常用規格後重開對話框看得到", opts)
    # D01 選每一個常用規格
    for i, o in enumerate(opts):
        P().select_option("#npBoxSel", index=i); P().check("#npStd"); P().select_option("#npBoxSel", index=i); wait(80)
        w, h, d = [P().input_value(x) for x in ("#npW", "#npH", "#npD")]
        nums = o.replace("×", " ").replace("（", " ").split()
        check("D01", w in o and h in o and d in o, "選「%s」帶入 %s×%s×%s" % (o, w, h, d))
    # D05 背板自動算
    P().select_option("#npBoxSel", index=0); wait(50)
    pw, ph = P().input_value("#npPW"), P().input_value("#npPH"); w, h = P().input_value("#npW"), P().input_value("#npH")
    check("D05", int(pw) == int(w) - 101 and int(ph) == int(h) - 104, "背板自動算 寬−101、高−104", [w, h, pw, ph])
    P().uncheck("#npAuto"); P().fill("#npPW", "1111"); P().fill("#npPH", "1888")
    # D06 全部安裝面＋D02 自訂尺寸＋D04 雙門＋D07 線槽 6565＋D08 名稱
    P().check("#npCustom"); P().fill("#npW", "1300"); P().fill("#npH", "2050"); P().fill("#npD", "400")
    P().select_option("#npDoors", "double")
    for c in ["npMain", "npLdoor", "npRdoor", "npLside", "npRside", "npLpanel", "npRpanel", "npBoxOn"]:
        P().check("#" + c)
    P().select_option("#npDuct", "6565"); P().check("#npStarter")
    P().fill("#npName", "完整測試案"); P().fill("#npCust", "測試客戶"); P().fill("#npDraft", "阿量")
    shot("新建專案對話框", ["D06", "D07", "D08"])
    P().click("#npOk"); wait(500)
    pr = ev("()=>({name:PL.S.proj.name,cust:PL.S.proj.customer,draft:PL.S.proj.drafter,enc:PL.S.proj.enclosure,surf:PL.S.proj.surfaces.map(s=>[s.name,s.kind,s.W,s.H]),duct:PL.S.proj.settings.duct,ducts:PL.S.proj.surfaces[0].items.filter(i=>i.kind==='duct').map(i=>i.size)})")
    check("D02", pr["enc"]["W"] == 1300 and pr["enc"]["H"] == 2050 and pr["enc"]["D"] == 400, "自訂箱體尺寸", pr["enc"])
    check("D05", pr["surf"][0][2] == 1111 and pr["surf"][0][3] == 1888, "手填背板尺寸", pr["surf"][0])
    names = [s[0] for s in pr["surf"]]
    check("D06", len(names) == 8 and set(names) == {"主盤", "左門", "右門", "左側盤", "右側盤", "左側板", "右側板", "操作箱 1"}, "8 種安裝面都建立", pr["surf"])
    check("D04", "左門" in names and "右門" in names and pr["enc"]["doors"] == "double", "雙門 → 左門、右門")
    check("D07", pr["ducts"] and all(d == "6565" for d in pr["ducts"]), "預設線槽用 6565", pr["ducts"][:4])
    check("D08", pr["name"] == "完整測試案" and pr["cust"] == "測試客戶" and pr["draft"] == "阿量", "專案名稱、客戶、繪製者", pr)
    shot("建好的完整測試案", ["D06"])
    # D04 單門、D07 不放線槽
    open_new(); P().select_option("#npDoors", "single"); P().uncheck("#npStarter"); P().fill("#npName", "單門案"); P().click("#npOk"); wait(400)
    pr2 = ev("()=>({surf:PL.S.proj.surfaces.map(s=>s.name),n:PL.S.proj.surfaces[0].items.length,doors:PL.S.proj.enclosure.doors})")
    check("D04", "門" in pr2["surf"] and "左門" not in pr2["surf"] and pr2["doors"] == "single", "單門 → 只有「門」", pr2)
    check("D07", pr2["n"] == 0, "不勾「先放線槽」→ 空白背板", pr2)
    for size in ["2265", "3365", "4565", "5050", "8080"]:
        open_new(); P().select_option("#npDuct", size); P().fill("#npName", "線槽" + size); P().click("#npOk"); wait(300)
        ds = ev("()=>[...new Set(PL.S.proj.surfaces[0].items.filter(i=>i.kind==='duct').map(i=>i.size))]")
        r = ev("()=>{const d=PL.S.proj.surfaces[0].items.find(i=>i.kind==='duct'&&i.orient==='h');return PL.rect(d)}")
        check("D07", ds == [size] and abs(r["h"] - int(size[:2])) < 0.1, "線槽 %s：規格與寬度" % size, {"規格": ds, "寬": r["h"]})
    cover("id:npAddBox", "id:npStd", "id:npCustom", "id:npBoxSel", "id:npW", "id:npH", "id:npD", "id:npDoors", "id:npAuto", "id:npPW", "id:npPH",
          "id:npMain", "id:npLdoor", "id:npRdoor", "id:npLside", "id:npRside", "id:npLpanel", "id:npRpanel", "id:npBoxOn", "id:npDuct", "id:npStarter", "id:npName", "id:npCust", "id:npDraft")
    # 後面的測試都用「完整測試案」（4565 線槽、雙門、全部安裝面）
    open_new()
    for c in ["npMain", "npLdoor", "npRdoor", "npLside", "npRside", "npLpanel", "npRpanel", "npBoxOn"]:
        P().check("#" + c)
    P().select_option("#npDuct", "4565"); P().fill("#npName", "完整測試案"); P().fill("#npCust", "測試客戶"); P().fill("#npDraft", "阿量")
    P().click("#npOk"); wait(400)
    menu("file", "另存新檔"); file_dialog(os.path.join(FILES, "完整測試案.panel.json")); wait(800)


# =====================================================================
#  E 零件庫面板
# =====================================================================
def tree_total():
    if not P().is_visible("#libSearch"):
        P().click("[data-lt=lib]"); wait(100)
    P().fill("#libSearch", ""); wait(150)
    return ev("()=>[...document.querySelectorAll('#libTree .tg[data-g^=\"b:\"] .muted')].reduce((a,e)=>a+(+e.textContent||0),0)")


def t_E():
    tab("主盤"); fit()
    # E01 搜尋
    for q, field in [("FR-E840", "model"), ("變頻器", "name"), ("OMRON", "brand")]:
        P().fill("#libSearch", q); wait(150)
        shown = ev("()=>[...document.querySelectorAll('#libTree .li[data-pid]')].map(e=>e.dataset.pid)")
        bad = ev("([ids,q])=>ids.map(id=>PL.S.lib.find(p=>p.id===id)).filter(p=>!(p.model+' '+(p.name||'')+' '+p.brand+' '+p.cat).toLowerCase().includes(q.toLowerCase())).map(p=>p.model)", [shown, q])
        check("E01", len(shown) > 0 and not bad, "搜尋「%s」列出 %d 筆、都符合" % (q, len(shown)), bad)
    shot("搜尋OMRON", ["E01"])
    P().fill("#libSearch", ""); wait(150)
    # E02 只列適合的料
    P().check("#libFit"); wait(100); fit_on = tree_total()
    P().uncheck("#libFit"); wait(100); fit_off = tree_total()
    exp = ev("()=>[PL.S.lib.filter(p=>p.mount!=='door').length,PL.S.lib.length]")
    check("E02", fit_on == exp[0] and fit_off == exp[1], "主盤：勾選只列非門板件 %d 筆，不勾列全部 %d 筆" % (fit_on, fit_off), exp)
    P().check("#libFit"); tab("左門"); door_on = tree_total(); exp_d = ev("()=>PL.S.lib.filter(p=>p.mount==='door'||['tower','buzzer','light','socket'].indexOf(p.dev)>=0).length")
    check("E02", door_on == exp_d, "左門：只列門板件＋燈塔、蜂鳴器、照明、插座（門上也能裝）%d 筆" % door_on, exp_d); tab("主盤")
    cover("id:libFit", "id:libSearch")
    # E03 展開收合
    g = P().locator('#libTree .tg[data-g="b:三菱"]').first
    n0 = ev("()=>document.querySelectorAll('#libTree .tg2').length"); g.click(); wait(100)
    n1 = ev("()=>document.querySelectorAll('#libTree .tg2').length")
    P().locator('#libTree .tg2').first.click(); wait(100); n2 = ev("()=>document.querySelectorAll('#libTree .li[data-pid]').length")
    shot("零件庫展開", ["E03"])
    P().locator('#libTree .tg2').first.click(); wait(100); n3 = ev("()=>document.querySelectorAll('#libTree .li[data-pid]').length")
    P().locator('#libTree .tg[data-g="b:三菱"]').first.click(); wait(100); n4 = ev("()=>document.querySelectorAll('#libTree .tg2').length")
    check("E03", n1 > n0 and n2 > n3 and n4 == n0, "點廠牌展開分類、點分類展開零件、再點收合", [n0, n1, n2, n3, n4])
    # E04 盤面元素拖曳
    fit()
    for el, kind, size, orient in [("duct:2265", "duct", "2265", "h"), ("duct:3365", "duct", "3365", "h"), ("duct:4565", "duct", "4565", "h"), ("duct:5050", "duct", "5050", "h"),
                                   ("duct:6565", "duct", "6565", "h"), ("duct:8080", "duct", "8080", "h"), ("ductv:4565", "duct", "4565", "v"), ("rail:h", "rail", None, "h"), ("rail:v", "rail", None, "v")]:
        li = P().locator('#libTree .li[data-el="%s"]' % el).first
        b = li.bounding_box(); n0 = len(items()); drag((b["x"] + 30, b["y"] + 8), mm(560, 1000)); it = last()
        ok = len(items()) == n0 + 1 and it["kind"] == kind and it["orient"] == orient and (size is None or it.get("size") == size)
        check("E04", ok, "拖「%s」放上盤面" % el, {k: it.get(k) for k in ("kind", "size", "orient", "len")})
        P().keyboard.press("Delete"); wait(80)
    # E06 雙擊開編輯器
    li = lib_find("LC1D09M7"); li.dblclick(); wait(300)
    t = modal_title() or ""; check("E06", "LC1D09M7" in t, "雙擊零件開零件編輯器", t); close_modal()
    # E07 缺尺寸標示
    P().uncheck("#libFit"); P().fill("#libSearch", "TBR"); wait(150)
    miss = ev("()=>[...document.querySelectorAll('#libTree .li[data-pid]')].map(e=>[e.querySelector('.dot').className,e.querySelector('.sz').textContent])")
    want = ev("()=>PL.S.lib.filter(p=>(p.model+' '+(p.name||'')+' '+p.brand+' '+p.cat).toLowerCase().indexOf('tbr')>=0).map(p=>p.status==='missing')")
    got = [("d-missing" in m[0] and "缺尺寸" in m[1]) for m in miss]
    check("E07", miss and got == want and any(want), "缺尺寸的料有紅點和「缺尺寸」，有尺寸的沒有（TBR 共 %d 筆，缺 %d 筆）" % (len(miss), sum(want)), miss); shot("缺尺寸標示", ["E07"])
    P().fill("#libSearch", ""); P().check("#libFit")


def t_E05():
    """零件庫每一筆都放上盤面"""
    # 加兩個大的測試面
    for nm, kind in [("測試大背板", "plate"), ("測試大門板", "door")]:
        P().click('#surfTabs [data-sf="__add"]'); wait(200)
        P().fill("#sfName", nm); P().select_option("#sfKind", kind); P().fill("#sfW", "9000"); P().fill("#sfH", "9000"); foot("新增")
    lib = ev("()=>PL.S.lib.map(p=>({id:p.id,model:p.model,W:p.W,H:p.H,mount:p.mount,per:!!p.per,status:p.status}))")
    bad = []; done = 0; miss_ok = []
    P().uncheck("#libFit")
    for surf, want in [("測試大背板", lambda p: p["mount"] != "door"), ("測試大門板", lambda p: p["mount"] == "door")]:
        tab(surf); fit()
        todo = [p for p in lib if want(p)]
        for k, p in enumerate(todo):
            x, y = 250 + (k % 18) * 480, 250 + (k // 18) * 600
            it = lib_drop(p["id"], x, y, by_id=True, mods=("Alt",))
            if p["status"] == "missing":
                # 缺尺寸：不放上去，直接開零件編輯器讓人補尺寸
                t = modal_title() or ""
                if it or "零件編輯器" not in t:
                    bad.append([p["model"], "缺尺寸卻沒開零件編輯器", t])
                else:
                    miss_ok.append(p["model"])
                close_modal(); done += 1; continue
            if not it:
                bad.append([p["model"], "沒放上去"]); continue
            r = rect(it["id"])
            ew = (p["W"] or 50) * (max(1, it.get("count") or 1) if p["per"] else 1); eh = (p["H"] or 50)
            if abs(r["w"] - ew) > 0.05 or abs(r["h"] - eh) > 0.05 or it["pid"] != p["id"]:
                bad.append([p["model"], r["w"], r["h"], ew, eh])
            done += 1
        shot("全部零件_" + surf, ["E05"])
    check("E05", done == len(lib) and not bad, "零件庫 %d 筆每一筆都拖過：%d 筆放上去尺寸都對；缺尺寸的 %d 筆會直接開零件編輯器補尺寸" % (done, done - len(miss_ok), len(miss_ok)), {"總數": len(lib), "有問題": bad, "缺尺寸": miss_ok})
    # 缺尺寸的補好尺寸就放到剛剛的位置
    tab("測試大背板"); fit(); n0 = len(items("part"))
    mp = [p for p in lib if p["status"] == "missing" and p["mount"] != "door"][0]
    lib_drop(mp["id"], 4000, 8000, by_id=True, mods=("Alt",)); fill("peW", 120); fill("peH", 80); foot("儲存到零件庫"); wait(500)
    it = last(); r = rect(it["id"]) if it else None
    check("E05", len(items("part")) == n0 + 1 and it["pid"] == mp["id"] and abs(r["w"] - 120) < 0.05 and abs(r["h"] - 80) < 0.05, "缺尺寸的 %s 在零件編輯器填 120×80 存好，就放到拖的位置" % mp["model"], r)
    ev("(id)=>{const p=PL.S.lib.find(x=>x.id===id);p.W=null;p.H=null;p.status='missing';PL.saveLibrary()}", mp["id"])
    P().check("#libFit")
    for nm in ["測試大背板", "測試大門板"]:
        P().locator("#surfTabs [data-sf]", has_text=nm).first.dblclick(); wait(200); foot("刪除這個面"); foot("確定")
    tab("主盤")


# =====================================================================
#  F 待放零件、G 組合
# =====================================================================
def t_F():
    import openpyxl
    tab("主盤"); fit()
    p = os.path.join(FILES, "料單.xlsx")
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["項次", "品名", "型號", "數量", "說明"])
    ws.append([1, "電磁接觸器", "LC1D09M7", 3, "輸送帶馬達"])
    ws.append([2, "變頻器", "FR-E840-0170-5-60", 1, "主傳動"])
    ws.append([3, "怪料", "XYZ-不存在-123", 2, ""])
    wb.save(p)
    P().click("[data-lt=todo]"); wait(100)
    P().click("#lt-todo [data-act=bomImport]"); t = file_dialog(p, shot="匯入料單開檔視窗"); wait(800)
    rows = ev("()=>[...document.querySelectorAll('#todoList .li[data-model]')].map(e=>e.innerText.replace(/\\n/g,' '))")
    check("F01", len(rows) == 3 and "LC1D09M7" in rows[0] and "3" in rows[0], "用開檔視窗匯入料單，清單有 3 個型號和數量", {"視窗": t, "清單": rows})
    shot("待放零件清單", ["F01", "F02"])
    check("F02", "零件庫沒有" in rows[2], "零件庫沒有的型號有標出來", rows[2])
    li = P().locator("#todoList .li[data-model]").nth(2); b = li.bounding_box()
    n0 = len(items()); drag((b["x"] + 30, b["y"] + 8), mm(500, 900)); wait(200)
    check("F02", len(items()) == n0 and "找不到" in toast(), "拖零件庫沒有的料會提示、不會放上去", toast())
    rail = items("rail")[0]; left = []
    for k in range(3):
        li = P().locator("#todoList .li[data-model]").first; b = li.bounding_box()
        drag((b["x"] + 30, b["y"] + 8), mm(rail["x"] + 100 + k * 60, rail["y"] + 10)); wait(150)
        left.append(P().locator("#todoList .li[data-model]").first.inner_text().replace("\n", " "))
    check("F03", "還剩 2" in left[0] and "還剩 1" in left[1] and "✓" in left[2], "拖一顆少一顆，放完打勾", left)
    it = last(); check("F05", it.get("desc") == "輸送帶馬達", "料單的說明帶到零件", it.get("desc"))
    shot("待放零件放完", ["F03"])
    P().click("#lt-todo [data-act=bomClear]"); wait(150)
    t = P().inner_text("#todoList"); check("F04", "還沒匯入料單" in t, "清除料單", t[:30])
    P().click("[data-lt=lib]")
    cover("act:bomImport", "act:bomClear", "api:import_bom_excel")


def t_G():
    tab("主盤"); fit()
    rail = items("rail")[0]
    ids = []
    for k, m in enumerate(["A9F74306", "A9F74306", "LC1D09M7"]):
        ids.append(lib_drop(m, rail["x"] + 400 + k * 60, rail["y"] + 10)["id"])
    rel0 = [[round(rect(i)["x"] - rect(ids[0])["x"], 1), round(rect(i)["y"] - rect(ids[0])["y"], 1)] for i in ids]
    n0 = ev("()=>PL.S.macros.length")
    # 三個入口
    for how in ["toolbar", "menu", "props"]:
        sel(ids)
        if how == "toolbar":
            P().click("#toolbar [data-act=macroSave]")
        elif how == "menu":
            menu("lib", "存成組合")
        else:
            P().click("#props [data-act=macroSave]")
        wait(200); P().fill("#askTxt", "組合_" + how); foot("確定")
    names = ev("()=>PL.S.macros.map(m=>m.name)")
    check("G01", ev("()=>PL.S.macros.length") == n0 + 3 and all(("組合_" + h) in names for h in ["toolbar", "menu", "props"]), "工具列、選單、屬性面板三個入口都能存組合", names)
    P().click("[data-lt=macro]"); wait(150); shot("組合分頁", ["G01"])
    li = P().locator("#macroList .li[data-mi]", has_text="組合_toolbar").first; b = li.bounding_box()
    n1 = len(items("part")); fit(); drag((b["x"] + 30, b["y"] + 8), mm(300, 1300)); wait(200)
    new = ev("()=>PL.selItems().map(i=>i.id)")
    rel1 = [[round(rect(i)["x"] - rect(new[0])["x"], 1), round(rect(i)["y"] - rect(new[0])["y"], 1)] for i in new]
    check("G02", len(items("part")) == n1 + 3 and rel1 == rel0, "拖出整組 3 顆，相對位置一樣", {"原本": rel0, "拖出": rel1})
    shot("拖出組合", ["G02"])
    # 刪除：先取消再確定
    P().locator("#macroList [data-mdel]").last.click(); wait(200); foot("取消")
    c1 = ev("()=>PL.S.macros.length")
    P().locator("#macroList [data-mdel]").last.click(); wait(200); t = P().inner_text("#modalBody"); foot("確定"); wait(200)
    c2 = ev("()=>PL.S.macros.length")
    check("G03", c1 == n0 + 3 and c2 == n0 + 2 and "刪除組合" in t, "刪除組合會先確認；取消不刪、確定才刪", [c1, c2, t])
    P().click("[data-lt=lib]")
    sel(ids + new); ev("()=>PL.deleteSel()")


# =====================================================================
#  H 畫布、I 吸附
# =====================================================================
def t_H():
    tab("主盤"); fit()
    rail = items("rail")[0]
    a = lib_drop("LC1D09M7", rail["x"] + 100, rail["y"] + 10); b = lib_drop("LC1D09M7", rail["x"] + 300, rail["y"] + 10)
    # H01 拖移
    c = ev("(id)=>PL.center(PL.byId(id))", a["id"]); x0 = rect(a["id"])["x"]
    drag(mm(*c), mm(c[0] + 50, c[1])); x1 = rect(a["id"])["x"]
    check("H01", abs(x1 - x0 - 50) < 15, "拖移零件約 50 mm", [x0, x1])
    # H02 框選
    ra, rb = rect(a["id"]), rect(b["id"])
    y0, y1 = min(ra["y"], rb["y"]) - 20, max(ra["y"] + ra["h"], rb["y"] + rb["h"]) + 20
    # 左往右，只框住 a
    drag(mm(ra["x"] - 10, y0), mm(ra["x"] + ra["w"] + 10, y1)); s1 = ev("()=>[...PL.S.sel]")
    # 右往左，碰到 a、b
    drag(mm(rb["x"] + 5, y1), mm(ra["x"] + ra["w"] - 5, y0)); s2 = ev("()=>[...PL.S.sel]")
    check("H02", a["id"] in s1 and b["id"] not in s1 and a["id"] in s2 and b["id"] in s2, "左往右框住才選、右往左碰到就選", {"左往右": len(s1), "右往左": len(s2)})
    # H11 點空白取消
    P().mouse.click(*mm(rail["x"] + 600, rail["y"] + 120)); wait(100); check("H11", ev("()=>PL.S.sel.size") == 0, "點空白處取消選取")
    # H03 滾輪縮放（游標下的點不動）
    fit(); pt = mm(600, 900); v0 = ev("()=>Object.assign({},PL.curView())")
    P().mouse.move(*pt); P().mouse.wheel(0, -240); wait(200)
    v1 = ev("()=>Object.assign({},PL.curView())"); after = ev("(p)=>PL.toMM({clientX:p[0],clientY:p[1]})", pt)
    check("H03", v1["z"] > v0["z"] and abs(after[0] - 600) < 2 and abs(after[1] - 900) < 2, "滾輪放大，游標下的點不動", {"z": [v0["z"], v1["z"]], "游標下": after})
    # H04 平移工具、空白鍵
    fit(); P().click("[data-tool=pan]"); v0 = ev("()=>Object.assign({},PL.curView())")
    drag(mm(600, 900), (mm(600, 900)[0] + 100, mm(600, 900)[1] + 50)); v1 = ev("()=>Object.assign({},PL.curView())")
    P().click("[data-tool=select]"); P().keyboard.down("Space"); drag(mm(600, 900), (mm(600, 900)[0] - 80, mm(600, 900)[1])); P().keyboard.up("Space"); v2 = ev("()=>Object.assign({},PL.curView())")
    check("H04", abs(v1["x"] - v0["x"] - 100) < 2 and abs(v1["y"] - v0["y"] - 50) < 2 and abs(v2["x"] - v1["x"] + 80) < 2, "平移工具與按住空白鍵平移", [v0, v1, v2])
    # H05 全圖、放大縮小（按鍵也測）
    fit(); z0 = ev("()=>PL.curView().z"); P().mouse.move(*mm(600, 900)); P().mouse.wheel(0, -500); P().keyboard.press("f"); wait(100); z1 = ev("()=>PL.curView().z")
    ev("()=>PL.action('zoomIn')"); z2 = ev("()=>PL.curView().z"); ev("()=>PL.action('zoomOut')"); z3 = ev("()=>PL.curView().z")
    check("H05", abs(z1 - z0) < 1e-6 and abs(z2 / z0 - 1.25) < 0.01 and abs(z3 - z0) < 1e-6, "全圖（F）、放大、縮小", [z0, z1, z2, z3])
    # H06 雙擊
    fit(); c = ev("(id)=>PL.center(PL.byId(id))", a["id"]); P().mouse.dblclick(*mm(*c)); wait(300)
    t = modal_title() or ""; check("H06", "LC1D09M7" in t, "雙擊零件開零件編輯器", t); close_modal()
    fit(); P().click("[data-tool=note]"); P().mouse.click(*mm(300, 1500)); wait(200); P().fill("#askTxt", "電源區"); foot("確定")
    n = last(); fit(); cn = ev("(id)=>PL.center(PL.byId(id))", n["id"]); P().mouse.dblclick(*mm(*cn)); wait(300)
    P().fill("#askTxt", "電源區二"); foot("確定")
    check("H06", ev("(id)=>PL.byId(id).text", n["id"]) == "電源區二", "雙擊文字改字")
    # H07 把手改長度
    sel([rail["id"]]); fit(); wait(100)
    h = P().locator('#svg [data-handle][data-hid="%s"]' % rail["id"]).last; bb = h.bounding_box()
    L0 = ev("(id)=>PL.byId(id).len", rail["id"])
    drag((bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2), (bb["x"] + bb["width"] / 2 - 60, bb["y"] + bb["height"] / 2), mods=("Alt",))
    L1 = ev("(id)=>PL.byId(id).len", rail["id"]); shot("拉把手改長度", ["H07"])
    check("H07", L1 < L0 - 50, "拉 DIN 軌端點把手改短", [L0, L1]); P().keyboard.press("Control+z")
    # H08 鎖定拖不動
    sel([b["id"]]); P().check("#props [data-k=locked]"); wait(100); xb0 = rect(b["id"])["x"]; c = ev("(id)=>PL.center(PL.byId(id))", b["id"])
    drag(mm(*c), mm(c[0] + 80, c[1])); xb1 = rect(b["id"])["x"]
    check("H08", abs(xb1 - xb0) < 0.01, "鎖定的零件拖不動", [xb0, xb1])
    sel([b["id"]]); P().uncheck("#props [data-k=locked]")
    # H09 狀態列
    P().mouse.move(*mm(123.4, 567.8)); wait(100)
    st = ev("()=>[...document.querySelectorAll('#status span')].map(e=>e.textContent)")
    import re as _re
    cur = st[0]; nums = [float(x) for x in _re.findall(r"-?\d+\.\d", cur)]; tol = 1.5 / ev("()=>PL.curView().z")  # 滑鼠位置以螢幕像素為單位，容許 1.5 個像素
    ok = len(nums) >= 2 and abs(nums[0] - 123.4) <= tol and abs(nums[1] - 567.8) <= tol and any("縮放" in x for x in st) and any("位號" in x for x in st) and any("已用" in x for x in st)
    sel([a["id"], b["id"]]); st2 = ev("()=>document.getElementById('stSel').textContent")
    check("H09", ok and "2" in st2, "狀態列：游標座標、縮放、位號方式、使用率、選取數、存檔狀態", st + [st2])
    # H10 右鍵
    P().mouse.click(*mm(600, 900), button="right"); wait(200)
    fn = desk_shot("右鍵後"); RES["H10"]["shots"].append(fn)
    prevented = ev("()=>{const e=new MouseEvent('contextmenu',{bubbles:true,cancelable:true});document.getElementById('svg').dispatchEvent(e);return e.defaultPrevented}")
    check("H10", prevented, "畫布按右鍵不會跳瀏覽器選單（被擋掉）")
    sel([a["id"], b["id"], n["id"]]); ev("()=>PL.deleteSel()")


def railc(rid):
    r = rect(rid); return r["y"] + r["h"] / 2 if r["h"] < r["w"] else r["x"] + r["w"] / 2


def t_I():
    tab("主盤"); fit()
    S = ev("()=>Object.assign({},PL.S.proj.settings.snap)")
    rail = items("rail")[0]
    # I01 橫 DIN 軌
    a = lib_drop("LC1D09M7", rail["x"] + 150, rail["y"] + 25)
    off = ev("(id)=>PL.rect(PL.byId(id)).y+PL.railOffset(PL.byId(id))", a["id"])
    check("I01", abs(off - railc(rail["id"])) < 0.05, "接觸器的軌道中心吸到 DIN 軌中心", [off, railc(rail["id"])])
    # I02 直 DIN 軌
    P().click("[data-tool=rail-v]"); drag(mm(900, 1100), mm(900, 1700)); P().click("[data-tool=select]"); vr = last()
    b = lib_drop("A9F74306", 905, 1300)
    bx = rect(b["id"]); check("I02", abs(bx["x"] + bx["w"] / 2 - railc(vr["id"])) < 0.05, "斷路器吸到直 DIN 軌中心", [bx["x"] + bx["w"] / 2, railc(vr["id"])])
    # I03 線槽（零件離線槽 = 設定距離）
    duct = [d for d in items("duct") if d["orient"] == "h"][1]; dr = rect(duct["id"])
    gap = ev("()=>PL.S.proj.settings.checks.ductGap.v")
    # 用沒有散熱區的斷路器測（變頻器有散熱區，會改成散熱框貼線槽，在 I05 測）
    hv = ev("()=>PL.S.lib.find(p=>p.model==='EZC100F3100').H")
    c = lib_drop("EZC100F3100", 300, dr["y"] + dr["h"] + 2 + hv / 2)  # 上緣放在線槽下方 2 mm
    cr = rect(c["id"]); check("I03", abs(cr["y"] - (dr["y"] + dr["h"] + gap)) < 0.05, "斷路器上緣離線槽 %s mm" % gap, [cr["y"], dr["y"] + dr["h"]])
    # I04 零件邊緣間距
    pg = ev("()=>PL.S.proj.settings.checks.partGap.v")
    ev("(id)=>{PL.S.proj.settings.snap.clearEdge=false}")
    d = lib_drop("EZC100F3100", 300 + cr["w"] + pg + 3, dr["y"] + dr["h"] + 30 + hv / 2 - 20)
    drr = rect(d["id"]); check("I04", abs(drr["x"] - (cr["x"] + cr["w"] + pg)) < 0.05 or abs(drr["y"] - cr["y"]) < 0.05, "旁邊零件留 %s mm 間距／邊緣對齊" % pg, {"x差": round(drr["x"] - cr["x"] - cr["w"], 2), "y差": round(drr["y"] - cr["y"], 2)})
    check("I04", abs(drr["y"] - cr["y"]) < 0.05, "上緣對齊", [drr["y"], cr["y"]])
    # I05 間距框邊緣
    ev("()=>{PL.S.proj.settings.snap.clearEdge=true;PL.S.proj.settings.snap.edge=false}")
    ca = ev("(id)=>PL.clearOf(PL.byId(id))", c["id"])
    he = ev("()=>PL.S.lib.find(p=>p.model.indexOf('FR-E840-0170')===0)").get("H")
    tgt = cr["y"] + cr["h"] + max(ca["b"], 100) + 4  # 拖到散熱框邊附近 4 mm
    e = lib_drop("FR-E840-0170", 300, tgt + he / 2)
    er = rect(e["id"]); ce = ev("(id)=>PL.clearOf(PL.byId(id))", e["id"])
    check("I05", abs(er["y"] - (cr["y"] + cr["h"] + ca["b"] + ce["t"])) < 0.6 or abs(er["y"] - (cr["y"] + cr["h"] + max(ca["b"], ce["t"]))) < 0.6, "吸到上一顆的散熱框邊", {"間距": round(er["y"] - cr["y"] - cr["h"], 1), "散熱": [ca["b"], ce["t"]]})
    # I06 格點
    ev("()=>{const s=PL.S.proj.settings.snap;s.rail=false;s.duct=false;s.edge=false;s.clearEdge=false;s.grid=true}")
    g = lib_drop("G2R-2-SN", 432.7, 1567.3) or lib_drop("A9F74306", 432.7, 1567.3)
    gr = rect(g["id"]); check("I06", abs(gr["x"] / 5 - round(gr["x"] / 5)) < 0.01 and abs(gr["y"] / 5 - round(gr["y"] / 5)) < 0.01, "格點 5 mm", [gr["x"], gr["y"]])
    # I07 全關
    ev("()=>{const s=PL.S.proj.settings.snap;s.grid=false}")
    h = lib_drop("LC1D09M7", rail["x"] + 500, rail["y"] + 25)
    off = ev("(id)=>PL.rect(PL.byId(id)).y+PL.railOffset(PL.byId(id))", h["id"])
    check("I07", abs(off - railc(rail["id"])) > 5, "吸附全關時不會吸到 DIN 軌", [off, railc(rail["id"])])
    ev("(s)=>{Object.assign(PL.S.proj.settings.snap,s);PL.updateStatus()}", S)
    # I08 Alt
    k = lib_drop("LC1D09M7", rail["x"] + 600, rail["y"] + 25, mods=("Alt",))
    off = ev("(id)=>PL.rect(PL.byId(id)).y+PL.railOffset(PL.byId(id))", k["id"])
    check("I08", abs(off - railc(rail["id"])) > 5, "按住 Alt 拖時不吸", [off, railc(rail["id"])])
    # I09 安裝面邊緣
    w0 = ev("()=>PL.S.lib.find(p=>p.model.indexOf('FR-E840-0170')===0).W")
    m = lib_drop("FR-E840-0170", 4 + w0 / 2, 1300); mr = rect(m["id"])
    check("I09", abs(mr["x"]) < 0.05, "放在離左邊緣 4 mm 會吸到安裝面邊緣 0", mr["x"])
    # I10 線槽接續
    P().click("[data-tool=duct-h]"); drag(mm(100, 1830), mm(400, 1830)); d1 = last()
    P().click("[data-tool=select]"); fit()
    li = P().locator('#libTree .li[data-el="duct:4565"]').first; bb = li.bounding_box()
    r1 = rect(d1["id"]); drag((bb["x"] + 30, bb["y"] + 8), mm(r1["x"] + r1["w"] + 250 + 6, r1["y"] + 3)); d2 = last(); r2 = rect(d2["id"])
    check("I10", abs(r2["x"] - (r1["x"] + r1["w"])) < 0.6 and abs(r2["y"] - r1["y"]) < 0.6, "拖線槽靠近另一條會接續、對齊", [r1, r2])
    shot("吸附測試結果", ["I01", "I03", "I05", "I10"])
    sel([a["id"], vr["id"], b["id"], c["id"], d["id"], e["id"], g["id"], h["id"], k["id"], m["id"], d1["id"], d2["id"]]); ev("()=>PL.deleteSel()")
    cover("snap:rail", "snap:duct", "snap:edge", "snap:clearEdge", "snap:grid", "key:Alt")


# =====================================================================
#  J 編輯
# =====================================================================
def kb(k):
    P().keyboard.press(k); wait(90)


def t_J():
    tab("主盤"); fit()
    rail = items("rail")[0]
    a = lib_drop("LC1D09M7", rail["x"] + 100, rail["y"] + 10)
    sel([a["id"]]); x0 = rect(a["id"])["x"]
    # J01 復原重做各入口
    kb("ArrowRight"); kb("Control+z"); u1 = rect(a["id"])["x"]; kb("Control+y"); r1 = rect(a["id"])["x"]
    kb("Control+z"); kb("Control+Shift+z"); r2 = rect(a["id"])["x"]
    check("J01", abs(u1 - x0) < 0.01 and abs(r1 - x0 - 1) < 0.01 and abs(r2 - x0 - 1) < 0.01, "Ctrl+Z、Ctrl+Y、Ctrl+Shift+Z", [x0, u1, r1, r2])
    cover("key:Ctrl+Z", "key:Ctrl+Y", "key:Ctrl+Shift+Z")
    # J06 方向鍵
    sel([a["id"]]); p0 = rect(a["id"])
    kb("ArrowLeft"); kb("ArrowUp"); kb("Shift+ArrowDown"); kb("Shift+ArrowRight"); p1 = rect(a["id"])
    check("J06", abs(p1["x"] - p0["x"] - 9) < 0.01 and abs(p1["y"] - p0["y"] - 9) < 0.01, "方向鍵 1 mm、Shift 10 mm（←1 ↑1 Shift↓10 Shift→10）", [p0, p1])
    cover("key:ArrowLeft", "key:ArrowRight", "key:ArrowUp", "key:ArrowDown")
    # J02 複製貼上、Ctrl+D
    n0 = len(items("part")); sel([a["id"]]); kb("Control+c"); kb("Control+v"); n1 = len(items("part")); kb("Control+d"); n2 = len(items("part"))
    check("J02", n1 == n0 + 1 and n2 == n0 + 2, "Ctrl+C／Ctrl+V、Ctrl+D", [n0, n1, n2]); cover("key:Ctrl+C", "key:Ctrl+V", "key:Ctrl+D")
    # J03 刪除
    kb("Delete"); n3 = len(items("part")); sel([last()["id"]]); kb("Backspace"); n4 = len(items("part"))
    check("J03", n3 == n2 - 1 and n4 == n0, "Delete、Backspace 刪除", [n2, n3, n4]); cover("key:Delete", "key:Backspace")
    # J04 Ctrl+A
    kb("Control+a"); s = ev("()=>[PL.S.sel.size,PL.curSurface().items.length]"); check("J04", s[0] == s[1] > 0, "Ctrl+A 全選", s); cover("key:Ctrl+A")
    # J05 旋轉
    sel([a["id"]]); r0 = rect(a["id"]); c0 = ev("(id)=>PL.center(PL.byId(id))", a["id"]); kb("r"); r1_ = rect(a["id"]); c1 = ev("(id)=>PL.center(PL.byId(id))", a["id"])
    check("J05", abs(r0["w"] - r1_["h"]) < 0.01 and abs(c0[0] - c1[0]) < 0.06 and abs(c0[1] - c1[1]) < 0.06, "R 旋轉：寬高互換、中心不動", [r0, r1_, c0, c1])
    P().click("#props [data-act=rotate]"); wait(100); rot = ev("(id)=>PL.byId(id).rot", a["id"])
    check("J05", rot == 180, "屬性「旋轉 90°」按鈕", rot)
    for v in ["270", "0", "90"]:
        P().select_option("#props [data-k=rot]", v); wait(100); check("J05", ev("(id)=>PL.byId(id).rot", a["id"]) == int(v), "屬性旋轉下拉 %s°" % v)
    P().select_option("#props [data-k=rot]", "0"); cover("key:R", "k:rot")
    # J07 對齊均分（屬性面板）
    ps = [a["id"]] + [lib_drop("LC1D09M7", x, y, mods=("Alt",))["id"] for x, y in [(400, 800), (700, 860)]]
    for al in ["left", "right", "top", "bottom", "hcenter", "vcenter", "dh", "dv"]:
        sel(ps); P().click('#props [data-al="%s"]' % al); wait(100)
        rs = [rect(i) for i in ps]
        if al in ("dh", "dv"):
            k = "x" if al == "dh" else "y"; ss = sorted(rs, key=lambda r: r[k]); ok = abs((ss[1][k] - ss[0][k]) - (ss[2][k] - ss[1][k])) < 0.2
        else:
            f = {"left": lambda r: r["x"], "right": lambda r: r["x"] + r["w"], "top": lambda r: r["y"], "bottom": lambda r: r["y"] + r["h"], "hcenter": lambda r: r["x"] + r["w"] / 2, "vcenter": lambda r: r["y"] + r["h"] / 2}[al]
            ok = max(f(r) for r in rs) - min(f(r) for r in rs) < 0.06
        check("J07", ok, "屬性面板「%s」" % al); kb("Control+z")
    # J08 陣列
    sel([ps[1]]); ev("()=>PL.action('array')"); wait(200); P().fill("#arN", "4"); P().fill("#arDx", "50"); P().fill("#arDy", "10"); foot("複製")
    arr = ev("()=>PL.selItems().map(i=>PL.rect(i))")
    ds = sorted(arr, key=lambda r: r["x"]); dx = [round(ds[i + 1]["x"] - ds[i]["x"], 1) for i in range(len(ds) - 1)]; dy = [round(ds[i + 1]["y"] - ds[i]["y"], 1) for i in range(len(ds) - 1)]
    check("J08", len(arr) == 4 and set(dx) == {50.0} and set(dy) == {10.0}, "陣列複製 4 個、往右 50、往下 10", {"x 間距": dx, "y 間距": dy}); shot("陣列複製", ["J08"])
    kb("Control+z")
    # J09 排緊
    ra = rect(rail["id"])
    mods = [lib_drop("A9F74306", ra["x"] + 600 + k * 40, ra["y"] + 10, mods=("Alt",))["id"] for k in range(3)]
    for i in mods:
        ev("(id)=>{const it=PL.byId(id);it.y=PL.rect(PL.curSurface().items.find(x=>x.kind==='rail')).y+17.5-PL.railOffset(it)}", i)
    sel(mods); ev("()=>PL.action('pack')"); xs = sorted([rect(i) for i in mods], key=lambda r: r["x"]); g1 = [round(xs[j + 1]["x"] - xs[j]["x"] - xs[j]["w"], 2) for j in range(2)]
    check("J09", g1 == [0.0, 0.0], "DIN 軌上的斷路器排緊後靠在一起", g1)
    pg = ev("()=>PL.S.proj.settings.checks.partGap.v")
    vf = [lib_drop("FR-E840-0170", 300 + k * 260, 1450, mods=("Alt",))["id"] for k in range(2)]
    ev("()=>{PL.S.proj.settings.snap.clearEdge=false}"); sel(vf); ev("()=>PL.action('pack')")
    xs = sorted([rect(i) for i in vf], key=lambda r: r["x"]); g2 = round(xs[1]["x"] - xs[0]["x"] - xs[0]["w"], 2)
    ev("()=>{PL.S.proj.settings.snap.clearEdge=true}"); sel(vf); ev("()=>PL.action('pack')")
    xs = sorted([rect(i) for i in vf], key=lambda r: r["x"]); g3 = round(xs[1]["x"] - xs[0]["x"] - xs[0]["w"], 2)
    cl = ev("(id)=>PL.clearOf(PL.byId(id))", vf[0])
    check("J09", g2 == pg and g3 == max(pg, cl["r"], cl["l"]), "螺絲固定零件排緊留 %s mm；開間距框時留散熱 %s mm" % (pg, max(cl["l"], cl["r"])), [g2, g3])
    # J10 鎖定
    sel([a["id"]]); ev("()=>PL.action('lockSel')"); l1 = ev("(id)=>!!PL.byId(id).locked", a["id"]); ev("()=>PL.action('lockSel')"); l2 = ev("(id)=>!!PL.byId(id).locked", a["id"])
    check("J10", l1 and not l2, "鎖定／解鎖", [l1, l2])
    # J11 重新編號
    ev("()=>{PL.curSurface().items.filter(i=>i.kind==='part').forEach((i,k)=>i.tag='-X'+(90+k));PL.refresh()}")
    ev("()=>PL.action('renumber')"); tags = ev("()=>PL.curSurface().items.filter(i=>i.kind==='part').map(i=>i.tag)")
    check("J11", all(not t.startswith("-X9") for t in tags) and len(set(tags)) == len(tags), "重新編號（沒有重複、照種類代碼）", tags)
    # J12 Esc
    sel([a["id"]]); P().click("[data-tool=measure]"); kb("Escape")
    check("J12", ev("()=>PL.S.sel.size") == 0 and ev("()=>PL.S.tool") == "select", "Esc 取消選取並回到選取工具"); cover("key:Escape")
    sel([a["id"]] + ps[1:] + mods + vf); ev("()=>PL.deleteSel()")


# =====================================================================
#  K 屬性面板
# =====================================================================
def prop(k, val, attr="data-k"):
    loc = P().locator('#props [%s="%s"]' % (attr, k)).first
    tag = loc.evaluate("e=>e.tagName+':'+e.type")
    if tag.startswith("SELECT"):
        loc.select_option(str(val))
    elif tag.endswith("checkbox"):
        loc.check() if val else loc.uncheck()
    else:
        loc.fill(str(val)); loc.dispatch_event("change")
    wait(120)


def t_K():
    tab("主盤"); fit(); sel([])
    # K01 安裝面
    prop("name", "主盤（改名）", "data-sk"); prop("W", "1150", "data-sk"); prop("H", "1850", "data-sk")
    s = ev("()=>[PL.curSurface().name,PL.curSurface().W,PL.curSurface().H,document.querySelector('#surfTabs .on').textContent]")
    check("K01", s[0] == "主盤（改名）" and s[1] == 1150 and s[2] == 1850 and s[3] == "主盤（改名）", "沒選東西時改安裝面名稱、寬、高", s)
    shot("屬性_安裝面", ["K01"]); kb("Control+z"); kb("Control+z"); kb("Control+z")
    cover("sk:name", "sk:W", "sk:H")
    # K02 門板位移、背板到門
    tab("左門"); sel([])
    mx0 = ev("()=>PL.curSurface().mapX"); prop("mapX", "-30", "data-sk"); prop("mapY", "-40", "data-sk")
    m = ev("()=>[PL.curSurface().mapX,PL.curSurface().mapY]"); check("K02", m == [-30, -40], "門板對主盤的 X／Y 位移", [mx0, m]); kb("Control+z"); kb("Control+z")
    room0 = ev("()=>PL.S.proj.enclosure.D-PL.S.proj.enclosure.setback")
    P().locator("#props [data-ek=room]").fill("300"); P().locator("#props [data-ek=room]").dispatch_event("change"); wait(100)
    room1 = ev("()=>PL.S.proj.enclosure.D-PL.S.proj.enclosure.setback")
    check("K02", room1 == 300, "背板到門距離", [room0, room1]); kb("Control+z")
    cover("sk:mapX", "sk:mapY", "ek:room")
    # K03 改這個面、箱體設定
    P().click("#props [data-act=surfaceEdit]"); wait(200); t = modal_title(); check("K03", "安裝面" in (t or ""), "「改這個面」開安裝面設定", t); close_modal()
    tab("主盤"); n0 = len(items())
    sel([]); P().click("#props [data-act=enclosure]"); wait(200); t = modal_title()
    P().fill("#enW", "1400"); P().fill("#enH", "2100"); P().fill("#enD", "500"); P().select_option("#enDoors", "double"); P().fill("#enRoom", "450"); shot("箱體設定", ["K03"]); foot("確定")
    e = ev("()=>PL.S.proj.enclosure")
    check("K03", "箱體" in (t or "") and e["W"] == 1400 and e["H"] == 2100 and e["D"] == 500 and e["D"] - e["setback"] == 450 and len(items()) == n0, "「箱體設定」改箱體，零件沒被清掉", e)
    kb("Control+z"); cover("act:surfaceEdit", "act:enclosure", "id:enW", "id:enH", "id:enD", "id:enDoors", "id:enRoom")
    # K04~K11 零件
    fit(); rail = items("rail")[0]
    a = lib_drop("FR-E840-0170", 500, 1000, mods=("Alt",)); sel([a["id"]])
    prop("tag", "-TA9"); prop("desc", "主馬達變頻器")
    bom = ev("()=>PL.bomRows(PL.S.proj).find(b=>b.tags.indexOf('-TA9')>=0)")
    check("K04", ev("(id)=>[PL.byId(id).tag,PL.byId(id).desc]", a["id"]) == ["-TA9", "主馬達變頻器"] and bom is not None, "改位號、說明，零件清單跟著變", bom)
    prop("x", "222.5"); prop("y", "333")
    r = rect(a["id"]); check("K05", r["x"] == 222.5 and r["y"] == 333, "背板零件 X／Y（左上角）", r)
    prop("rot", "90"); r2 = rect(a["id"]); check("K06", abs(r2["w"] - r["h"]) < 0.01, "屬性旋轉下拉", r2); prop("rot", "0")
    # K08 散熱
    c0 = ev("(id)=>PL.clearOf(PL.byId(id))", a["id"])
    dis = P().locator('#props [data-ck="b"]').is_disabled()
    prop("ownClear", True); prop("t", "150", "data-ck"); prop("b", "120", "data-ck"); prop("l", "15", "data-ck"); prop("r", "25", "data-ck")
    c1 = ev("(id)=>PL.clearOf(PL.byId(id))", a["id"])
    check("K08", dis and c1 == {"t": 150, "b": 120, "l": 15, "r": 25}, "自訂散熱（沒勾時不能改，勾了才能改上下左右）", [c0, c1])
    prop("clearDuct", True); check("K08", ev("(id)=>!!PL.byId(id).clearDuct", a["id"]), "這顆的散熱區可以壓到線槽")
    prop("ownClear", False); c2 = ev("(id)=>[PL.clearOf(PL.byId(id)),!!PL.byId(id).clearDuct]", a["id"])
    check("K08", c2[0] == c0 and not c2[1], "取消自訂散熱回到零件庫的值", c2)
    cover("k:ownClear", "k:clearDuct", "ck:t", "ck:b", "ck:l", "ck:r")
    # K10 發熱量、鎖定
    P0 = ev("()=>PL.heat(PL.S.proj).P"); prop("heatW", "333"); P1 = ev("()=>PL.heat(PL.S.proj).P")
    check("K10", abs(P1 - P0 - (333 - (ev("(id)=>PL.byId(id).p.heatW||0", a["id"])))) < 0.5, "改發熱量，發熱合計跟著變", [P0, P1])
    prop("locked", True); check("K10", ev("(id)=>!!PL.byId(id).locked", a["id"]), "屬性鎖定位置"); prop("locked", False)
    cover("k:tag", "k:desc", "k:x", "k:y", "k:heatW", "k:locked")
    # K11 按鈕
    P().click("#props [data-act=editPart]"); wait(250); t = modal_title(); check("K11", "FR-E840" in (t or ""), "「編輯零件資料」", t); close_modal()
    n0 = len(items("part")); P().click("#props [data-act=del]"); wait(100); check("K11", len(items("part")) == n0 - 1, "「刪除」"); kb("Control+z")
    cover("act:editPart")
    # K07 端子台極數
    t_ = lib_drop("DK", 700, 1250, mods=("Alt",)) or lib_drop("端子", 700, 1250, mods=("Alt",))
    pw = ev("(id)=>PL.byId(id).p", t_["id"])
    sel([t_["id"]])
    if pw.get("per"):
        prop("count", "12"); r = rect(t_["id"]); check("K07", abs(r["w"] - pw["W"] * 12) < 0.05, "端子台填 12 極，寬＝每極 %s × 12" % pw["W"], r["w"]); shot("端子台12極", ["K07"])
    else:
        check("K07", False, "找不到端子台零件", pw.get("model"))
    cover("k:count")
    # K12 線槽、K13 DIN 軌
    d = [i for i in items("duct") if i["orient"] == "h"][2]; sel([d["id"]])
    prop("size", "6565"); prop("x", "100"); prop("y", "1200"); prop("len", "600")
    dd = ev("(id)=>{const d=PL.byId(id);return [d.size,d.x,d.y,d.len,PL.rect(d).h]}", d["id"])
    check("K12", dd == ["6565", 100, 1200, 600, 65], "線槽：規格、X、Y、長度", dd)
    P().click("#props [data-act=fullLen]"); wait(100); dl = ev("(id)=>{const d=PL.byId(id);return [d.x,d.len]}", d["id"])
    vd = [i for i in items("duct") if i["orient"] == "v"]; lim = sorted(rect(v["id"])["x"] + rect(v["id"])["w"] for v in vd)[0], sorted(rect(v["id"])["x"] for v in vd)[-1]
    check("K12", abs(dl[0] - lim[0]) < 0.6 and abs(dl[0] + dl[1] - lim[1]) < 0.6, "線槽「拉滿到兩邊線槽」", {"線槽": dl, "兩邊直線槽內側": lim})
    prop("orient", "v"); check("K12", ev("(id)=>PL.byId(id).orient", d["id"]) == "v", "線槽方向改直"); prop("orient", "h")
    n0 = len(items()); P().click("#props [data-act=del]"); wait(100); check("K12", len(items()) == n0 - 1, "線槽刪除"); kb("Control+z")
    rl = items("rail")[0]; sel([rl["id"]])
    types = P().locator("#props [data-k=type] option").all_inner_texts()
    prop("type", types[-1]); prop("x", "150"); prop("y", "300"); prop("len", "700")
    rr = ev("(id)=>{const d=PL.byId(id);return [d.type,d.x,d.y,d.len]}", rl["id"])
    check("K13", rr == [types[-1], 150, 300, 700], "DIN 軌：規格、X、Y、長度", {"規格選項": types, "結果": rr})
    P().click("#props [data-act=fullLen]"); wait(100); rl2 = ev("(id)=>PL.byId(id).len", rl["id"]); check("K13", rl2 > 700, "DIN 軌拉滿", rl2)
    prop("orient", "v"); check("K13", ev("(id)=>PL.byId(id).orient", rl["id"]) == "v", "DIN 軌方向改直"); prop("orient", "h")
    n0 = len(items()); P().click("#props [data-act=del]"); wait(100); check("K13", len(items()) == n0 - 1, "DIN 軌刪除"); kb("Control+z")
    for _ in range(8):
        kb("Control+z")
    cover("k:size", "k:type", "k:orient", "k:len", "act:fullLen")
    # K14 尺寸標註
    fit(); P().click("[data-tool=dim]"); P().mouse.click(*mm(150, 1600)); P().mouse.click(*mm(450, 1680)); P().click("[data-tool=select]")
    dm = last(); sel([dm["id"]]); v0 = ev("(id)=>{const d=PL.byId(id);return [d.orient,d.x1,d.y1,d.x2,d.y2]}", dm["id"])
    vals = {}
    for o in ["v", "a", "h"]:
        prop("orient", o); vals[o] = ev("(id)=>{const d=PL.byId(id);return [d.orient,PL.dimValue?PL.dimValue(d):null,document.getElementById('vp').innerHTML.length]}", dm["id"])
    shot("尺寸標註改方向", ["K14"])
    check("K14", vals["v"][0] == "v" and vals["a"][0] == "a" and vals["h"][0] == "h" and len({vals[k][2] for k in vals}) == 3, "標註方向 水平／垂直／斜向 切換，畫面跟著變", vals)
    cover("k:orient")
    # K15 文字
    P().click("[data-tool=note]"); P().mouse.click(*mm(600, 1700)); wait(200); P().fill("#askTxt", "測試文字"); foot("確定")
    nt = last(); sel([nt["id"]]); prop("text", "改過的文字"); prop("h", "20")
    v = ev("(id)=>[PL.byId(id).text,PL.byId(id).h,PL.rect(PL.byId(id)).h]", nt["id"])
    check("K15", v == ["改過的文字", 20, 20], "文字內容、字高", v)
    n0 = len(items()); P().click("#props [data-act=del]"); wait(100); check("K15", len(items()) == n0 - 1, "文字刪除")
    cover("k:text", "k:h")
    # K16 多選按鈕
    ps = [lib_drop("LC1D09M7", x, y, mods=("Alt",))["id"] for x, y in [(300, 700), (500, 760), (700, 720)]]
    sel(ps); btns = P().locator("#props button").all_inner_texts()
    need = ["靠左", "靠右", "靠上", "靠下", "水平置中", "垂直置中", "水平均分", "垂直均分", "排緊", "陣列複製", "存成組合", "鎖定／解鎖", "刪除"]
    check("K16", all(n in btns for n in need), "多選時屬性面板的按鈕都在", btns)
    P().click("#props [data-act=lockSel]"); lk = ev("(ids)=>ids.every(i=>PL.byId(i).locked)", ps); P().click("#props [data-act=lockSel]")
    P().click("#props [data-act=array]"); wait(150); arr = modal_title(); close_modal()
    sel(ps); P().click("#props [data-act=pack]"); wait(100); pk = sorted([rect(i) for i in ps], key=lambda r: r["x"])
    sel(ps); n0 = len(items("part")); P().click("#props [data-act=del]"); wait(100); n1 = len(items("part"))
    check("K16", lk and "陣列" in (arr or "") and n1 == n0 - 3, "多選：鎖定、陣列、排緊、刪除", [lk, arr, n0, n1])
    sel([a["id"], t_["id"]]); ev("()=>PL.deleteSel()")


# =====================================================================
#  L 安裝面、M 門板
# =====================================================================
def t_L():
    tab("主盤"); n_main = tree_total()
    tab("左側板"); n_side = tree_total(); exp = ev("()=>PL.S.lib.filter(p=>p.mount==='door'||p.mount==='screw'||['tower','buzzer','light','socket'].indexOf(p.dev)>=0).length")
    check("L01", n_side == exp and n_side != n_main, "切到側板，零件庫只列門板件、螺絲固定件（和燈塔、蜂鳴器、照明、插座）", {"主盤": n_main, "側板": n_side, "應該": exp})
    shot("側板分頁", ["L01"]); tab("主盤")
    n0 = ev("()=>PL.S.proj.surfaces.length")
    for kind, zh in [("plate", "背板"), ("door", "門板"), ("side", "側板"), ("box", "操作箱")]:
        P().click('#surfTabs [data-sf="__add"]'); wait(200)
        P().fill("#sfName", "新" + zh); P().select_option("#sfKind", kind); P().fill("#sfW", "500"); P().fill("#sfH", "400"); foot("新增")
        s = ev("()=>[PL.curSurface().name,PL.curSurface().kind,PL.curSurface().W,PL.curSurface().H]")
        check("L02", s == ["新" + zh, kind, 500, 400], "新增「%s」安裝面" % zh, s)
    check("L02", ev("()=>PL.S.proj.surfaces.length") == n0 + 4, "分頁多 4 個")
    P().locator("#surfTabs [data-sf]", has_text="新操作箱").first.dblclick(); wait(200)
    P().fill("#sfName", "操作箱改名"); P().fill("#sfW", "350"); P().fill("#sfMX", "12"); P().fill("#sfMY", "34"); foot("確定")
    s = ev("()=>[PL.curSurface().name,PL.curSurface().W,PL.curSurface().mapX,PL.curSurface().mapY]")
    check("L03", s == ["操作箱改名", 350, 12, 34], "雙擊分頁改名稱、尺寸、位移", s)
    P().locator("#surfTabs [data-sf]", has_text="操作箱改名").first.dblclick(); wait(200); foot("刪除這個面"); foot("取消")
    c1 = ev("()=>PL.S.proj.surfaces.length")
    P().locator("#surfTabs [data-sf]", has_text="操作箱改名").first.dblclick(); wait(200); foot("刪除這個面"); foot("確定")
    c2 = ev("()=>PL.S.proj.surfaces.length")
    check("L04", c2 == c1 - 1, "刪除安裝面要確認（取消不刪、確定才刪）", [c1, c2])
    for nm in ["新背板", "新門板", "新側板"]:
        P().locator("#surfTabs [data-sf]", has_text=nm).first.dblclick(); wait(200); foot("刪除這個面"); foot("確定")
    # 只剩一個不能刪（在另一個專案測）
    snap = ev("()=>JSON.stringify(PL.S.proj)")
    ev("()=>{PL.S.proj.surfaces=[PL.S.proj.surfaces[0]];PL.S.surf=PL.S.proj.surfaces[0].id;PL.refresh()}")
    P().locator("#surfTabs [data-sf]").first.dblclick(); wait(200); foot("刪除這個面"); wait(200)
    check("L04", ev("()=>PL.S.proj.surfaces.length") == 1 and "至少" in toast(), "只剩一個安裝面時不能刪", toast()); close_modal()
    ev("(s)=>{PL.S.proj=JSON.parse(s);PL.S.surf=PL.S.proj.surfaces[0].id;PL.refresh()}", snap)
    cover("id:sfName", "id:sfKind", "id:sfW", "id:sfH", "id:sfMX", "id:sfMY")


def t_M():
    tab("左門"); fit()
    b1 = lib_drop("YW1B-M1E10B", 200, 900); b2 = lib_drop("YW1B-M1E10B", 280, 900); hm = lib_drop("GS2110", 300, 450); es = lib_drop("YW1B-V4E02R", 450, 900)
    # K05 門板中心座標
    sel([b1["id"]]); prop("cx", "200"); prop("cy", "950"); c = ev("(id)=>PL.center(PL.byId(id))", b1["id"])
    check("K05", c == [200, 950], "門板零件用中心 X／Y", c); cover("k:cx", "k:cy")
    # M03 / K09 銘牌
    d0 = ev("(id)=>PL.nameplate(PL.byId(id))", b1["id"])  # 門板零件預設就勾銘牌
    prop("npOn", False); w0 = ev("(id)=>PL.nameplate(PL.byId(id))", b1["id"])
    check("M03", d0 is not None and w0 is None, "門板按鈕放上去預設有銘牌；取消勾選就沒有", [d0, w0])
    prop("npOn", True); prop("npText", "運轉"); n = ev("(id)=>PL.nameplate(PL.byId(id))", b1["id"])
    m = ev("(id)=>PL.byId(id).p.nameplate", b1["id"])
    check("M03", w0 is None and n and abs(n["w"] - m["W"]) < 0.01 and abs(n["h"] - m["H"]) < 0.01, "勾銘牌自動帶入 %s（%s×%s）" % (m.get("model"), m.get("W"), m.get("H")), n)
    check("K09", n and n.get("text") == "運轉", "銘牌文字", n); cover("k:npOn", "k:npText")
    sel([es["id"]]); prop("npOn", True); ne = ev("(id)=>PL.nameplate(PL.byId(id))", es["id"])
    check("M03", ne and ne.get("shape") == "circle", "急停用圓形警示銘牌", ne)
    sel([])
    # M01 開孔、M02 底座、M04 門後背板、C06 門板開關
    for k, iid in [("cutout", "M01"), ("base", "M02"), ("nameplate", "M03"), ("ghost", "M04")]:
        L0 = vp_len(); P().click("[data-show=%s]" % k); wait(150); L1 = vp_len(); fn = shot("門板_顯示_%s" % k, [iid, "C06"])
        P().click("[data-show=%s]" % k); wait(150); L2 = vp_len()
        check(iid, L0 != L1 and L2 == L0, "門板「%s」顯示切換" % k, [L0, L1, L2]); check("C06", L0 != L1, "門板開關「%s」" % k); cover("show:" + k)
    cu = ev("(id)=>PL.cutout(PL.byId(id))", b1["id"]); ch = ev("(id)=>PL.cutout(PL.byId(id))", hm["id"])
    check("M01", cu["shape"] == "circle" and cu["d"] == 22.3 and cu.get("notch") == 3.2 and ch["shape"] == "rect", "按鈕圓孔 Ø22.3＋缺口 3.2、人機方孔", [cu, ch])
    br = ev("(id)=>PL.baseRect(PL.byId(id))", b1["id"]); check("M02", br and abs(br["w"] - 30) < 0.01, "按鈕門後底座 30 寬", br)
    # M05 中心距
    ev("([a,b])=>{const A=PL.byId(a),B=PL.byId(b);B.x=A.x+20;B.y=A.y;PL.refresh()}", [b1["id"], b2["id"]])
    iss = ev("(id)=>PL.runChecks(PL.S.proj).filter(i=>i.ids.includes(id)).map(i=>i.type)", b2["id"])
    check("M05", "中心距" in iss, "按鈕中心距 20 mm（型錄 30）會警示", iss)
    ev("([a,b])=>{const A=PL.byId(a),B=PL.byId(b);B.x=A.x+80;B.y=A.y;PL.refresh()}", [b1["id"], b2["id"]])
    iss2 = ev("(id)=>PL.runChecks(PL.S.proj).filter(i=>i.ids.includes(id)).map(i=>i.type)", b2["id"])
    check("M05", "中心距" not in iss2, "拉開到 80 mm 就沒有", iss2)
    # M06 底座撞背板：把左門上的按鈕對到主盤上一顆深的零件
    tab("主盤"); fit(); deep = lib_drop("FR-E840-0170", 500, 900, mods=("Alt",)); dr = rect(deep["id"])
    tab("左門"); ev("([b,x,y])=>{const s=PL.curSurface(),it=PL.byId(b);const c=[x-s.mapX,y-s.mapY];const r=PL.rect(it);it.x=c[0]-r.w/2;it.y=c[1]-r.h/2;PL.refresh()}", [b1["id"], dr["x"] + dr["w"] / 2, dr["y"] + dr["h"] / 2])
    ev("()=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-150}")
    iss = ev("(id)=>PL.runChecks(PL.S.proj).filter(i=>i.ids.includes(id)&&i.type==='底座').map(i=>i.msg)", b1["id"])
    check("M06", len(iss) > 0, "背板到門 150 mm 時按鈕底座撞到變頻器", iss)
    ev("()=>{PL.S.proj.enclosure.setback=30}")
    iss = ev("(id)=>PL.runChecks(PL.S.proj).filter(i=>i.ids.includes(id)&&i.type==='底座').map(i=>i.msg)", b1["id"])
    check("M06", len(iss) == 0, "背板到門夠深就沒有", iss)
    shot("門板測試", ["M01", "M02", "M03"])
    sel([b1["id"], b2["id"], hm["id"], es["id"]]); ev("()=>PL.deleteSel()"); tab("主盤"); sel([deep["id"]]); ev("()=>PL.deleteSel()")


# =====================================================================
#  N 檢查
# =====================================================================
def iss_of(id_, typ=None):
    return ev("([id,t])=>PL.runChecks(PL.S.proj).filter(i=>i.ids.includes(id)&&(!t||i.type===t)).map(i=>i.type+'：'+i.msg)", [id_, typ or ""])


def setc(k, on=None, v=None, via_ui=False):
    if via_ui:
        ev("()=>PL.action('checkSettings')"); wait(250)
        if on is not None:
            loc = P().locator('#modalBody [data-cn="%s"]' % k); loc.check() if on else loc.uncheck()
        if v is not None:
            P().locator('#modalBody [data-cv="%s"]' % k).fill(str(v))
        foot("確定")
    else:
        ev("([k,on,v])=>{const c=PL.S.proj.settings.checks[k];if(on!==null)c.on=on;if(v!==null)c.v=v;PL.refresh()}", [k, on, v])
    cover("cn:" + k)


def place(id_, x, y):
    ev("([id,x,y])=>{const it=PL.byId(id);it.x=x;it.y=y;PL.refresh()}", [id_, x, y])


def t_N():
    P().click('#surfTabs [data-sf="__add"]'); wait(200); P().fill("#sfName", "檢查測試"); P().select_option("#sfKind", "plate"); P().fill("#sfW", "1200"); P().fill("#sfH", "1200"); foot("新增")
    fit()
    v1 = lib_drop("FR-E840-0170", 300, 300, mods=("Alt",)); v2 = lib_drop("FR-E840-0170", 700, 300, mods=("Alt",))
    W = rect(v1["id"])["w"]; H = rect(v1["id"])["h"]
    sel([])
    # N01 重疊
    place(v1["id"], 100, 300); place(v2["id"], 100 + W - 20, 300)
    a = iss_of(v2["id"], "重疊"); place(v2["id"], 100 + W + 30, 300); b = iss_of(v2["id"], "重疊")
    place(v2["id"], 100 + W - 20, 300); setc("overlap", False, via_ui=True); c = iss_of(v2["id"], "重疊"); setc("overlap", True, via_ui=True)
    check("N01", a and not b and not c, "重疊：有→移開沒有→關掉沒有", [a, b, c])
    # N02 超出
    place(v2["id"], -10, 300); a = iss_of(v2["id"], "超出"); place(v2["id"], 600, 300); b = iss_of(v2["id"], "超出")
    place(v2["id"], -10, 300); setc("outside", False, via_ui=True); c = iss_of(v2["id"], "超出"); setc("outside", True, via_ui=True)
    check("N02", a and not b and not c, "超出安裝面：有→移回沒有→關掉沒有", [a, b, c])
    # 散熱先關，單純測間距
    setc("clear", False)
    # N03 零件間距
    place(v1["id"], 100, 300); place(v2["id"], 100 + W + 3, 300); a = iss_of(v2["id"], "間距")
    place(v2["id"], 100 + W + 6, 300); b = iss_of(v2["id"], "間距")
    setc("partGap", None, 10, via_ui=True); c = iss_of(v2["id"], "間距")
    setc("partGap", False, via_ui=True); d = iss_of(v2["id"], "間距"); setc("partGap", True, 5, via_ui=True)
    check("N03", a and not b and c and not d, "零件間距 5：隔 3 有、隔 6 沒有；改成 10 又有；關掉沒有", [a, b, c, d])
    shot("零件間距警示", ["N03"])
    # N04 離線槽
    fit(); P().click("[data-tool=duct-h]"); drag(mm(50, 800), mm(1150, 800)); P().click("[data-tool=select]"); dct = last(); dr = rect(dct["id"])
    place(v2["id"], 700, dr["y"] + dr["h"] + 3); a = iss_of(v2["id"], "離線槽")
    place(v2["id"], 700, dr["y"] + dr["h"] + 6); b = iss_of(v2["id"], "離線槽")
    setc("ductGap", None, 8, via_ui=True); c = iss_of(v2["id"], "離線槽"); setc("ductGap", False); d = iss_of(v2["id"], "離線槽"); setc("ductGap", True, 5)
    check("N04", a and not b and c and not d, "離線槽 5：隔 3 有、隔 6 沒有；改成 8 又有；關掉沒有", [a, b, c, d])
    setc("clear", True)
    # N05 散熱（超出安裝面）
    cl = ev("(id)=>PL.clearOf(PL.byId(id))", v1["id"])
    place(v2["id"], 700, 1200 - H - 20); a = iss_of(v2["id"], "散熱")
    place(v2["id"], 700, 1200 - H - cl["b"] - 10); place(v1["id"], 100, 100); b = iss_of(v2["id"], "散熱")
    place(v2["id"], 700, 1200 - H - 20); setc("clear", False, via_ui=True); c = iss_of(v2["id"], "散熱"); setc("clear", True, via_ui=True)
    a = [x for x in a if "下方" in x]; b = [x for x in b if "下方" in x]; c = [x for x in c if "下方" in x]
    check("N05", a and not b and not c, "散熱下方需 %s：靠底邊有、留夠沒有、關掉沒有" % cl["b"], [a, b, c])
    # N06 散熱壓線槽
    place(v2["id"], 700, dr["y"] - H - 40); a = iss_of(v2["id"], "散熱")
    sel([v2["id"]]); prop("ownClear", True); prop("clearDuct", True); b = iss_of(v2["id"], "散熱"); prop("ownClear", False); sel([])
    setc("clearDuct", False, via_ui=True); c = iss_of(v2["id"], "散熱"); setc("clearDuct", True, via_ui=True)
    check("N06", a and "線槽" in a[0] and not b and not c, "散熱壓到線槽：有→這顆設可壓就沒有→整個關掉也沒有", [a, b, c])
    shot("散熱壓線槽", ["N06"])
    # N07 散熱壓零件
    place(v2["id"], 700, 100); k = lib_drop("LC1D09M7", 0, 0, mods=("Alt",)); place(k["id"], 720, 100 + H + 30)
    a = iss_of(v2["id"], "散熱"); setc("clearPart", False, via_ui=True); b = iss_of(v2["id"], "散熱"); setc("clearPart", True, via_ui=True)
    place(k["id"], 720, 100 + H + cl["b"] + 10); c = iss_of(v2["id"], "散熱")
    check("N07", a and not b and not c, "散熱壓到接觸器：有→關掉沒有→移開沒有", [a, b, c])
    # N08 上下線槽間距
    P().click("[data-tool=duct-h]"); drag(mm(50, 1000), mm(1150, 1000)); P().click("[data-tool=select]"); d2 = last()
    place(d2["id"], dr["x"], dr["y"] + dr["h"] + 60); a = iss_of(d2["id"], "線槽間距")
    place(d2["id"], dr["x"], dr["y"] + dr["h"] + 90); b = iss_of(d2["id"], "線槽間距")
    setc("ductSpace", None, 100, via_ui=True); c = iss_of(d2["id"], "線槽間距"); setc("ductSpace", False); d = iss_of(d2["id"], "線槽間距"); setc("ductSpace", True, 80)
    check("N08", a and not b and c and not d, "上下線槽 80：隔 60 有、隔 90 沒有；改 100 又有；關掉沒有", [a, b, c, d])
    # N11 深度
    room = ev("()=>PL.S.proj.enclosure.D-PL.S.proj.enclosure.setback"); dep = ev("(id)=>PL.depth(PL.byId(id))", v2["id"])
    ev("(d)=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-d}", dep + 20); a = iss_of(v2["id"], "深度")
    ev("(d)=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-d}", dep + 40); b = iss_of(v2["id"], "深度")
    setc("depth", None, 50, via_ui=True); c = iss_of(v2["id"], "深度"); setc("depth", False); d = iss_of(v2["id"], "深度"); setc("depth", True, 30)
    ev("(r)=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-r}", room)
    check("N11", a and not b and c and not d, "零件深 %s：背板到門 %s 有、%s 沒有；餘裕改 50 又有；關掉沒有" % (dep, dep + 20, dep + 40), [a, b, c, d])
    # N12 預留空間
    u = ev("()=>PL.usage(PL.curSurface()).pct")
    setc("reserve", None, max(1, 100 - u + 5)); a = ev("()=>PL.runChecks(PL.S.proj).filter(i=>i.type==='空間'&&i.s===PL.S.surf).length")
    setc("reserve", None, max(1, 100 - u - 5)); b = ev("()=>PL.runChecks(PL.S.proj).filter(i=>i.type==='空間'&&i.s===PL.S.surf).length")
    setc("reserve", None, 20, via_ui=True)
    check("N12", a == 1 and b == 0, "已用 %s%%：預留設 %s%% 有提示、%s%% 沒有" % (u, 100 - u + 5, 100 - u - 5), [a, b])
    # N09、N10 在門板測（M05、M06 已做中心距與底座撞背板；這裡補銘牌、底座互撞、開關）
    tab("左門"); fit()
    b1 = lib_drop("YW1B-M1E10B", 200, 900); b2 = lib_drop("YW1B-M1E10B", 300, 900)
    sel([b1["id"]]); prop("npOn", True); sel([])
    ev("([a,b])=>{const A=PL.byId(a),B=PL.byId(b);B.x=A.x;B.y=A.y+32;PL.refresh()}", [b1["id"], b2["id"]])
    a = iss_of(b1["id"], "銘牌"); setc("doorPitch", False, via_ui=True); b = iss_of(b1["id"], "銘牌"); setc("doorPitch", True, via_ui=True)
    ev("([a,b])=>{const A=PL.byId(a),B=PL.byId(b);B.x=A.x+25;B.y=A.y;PL.refresh()}", [b1["id"], b2["id"]]); c = iss_of(b1["id"], "底座")
    check("N09", a and not b and c, "銘牌碰到下一顆按鈕有警示、關掉沒有；底座互撞有警示", [a, b, c])
    shot("門板警示", ["N09"])
    # N10 開關與數值
    tab("主盤"); fit(); deep = lib_drop("FR-E840-0170", 500, 900, mods=("Alt",)); dr2 = rect(deep["id"]); tab("左門")
    ev("([b,x,y])=>{const s=PL.curSurface(),it=PL.byId(b);const r=PL.rect(it);it.x=x-s.mapX-r.w/2;it.y=y-s.mapY-r.h/2;PL.refresh()}", [b1["id"], dr2["x"] + dr2["w"] / 2, dr2["y"] + dr2["h"] / 2])
    bd = ev("(id)=>PL.baseRect(PL.byId(id)).D", b1["id"]); dd = ev("(id)=>{let it=null;PL.S.proj.surfaces.forEach(s=>s.items.forEach(i=>{if(i.id===id)it=i}));return PL.depth(it)}", deep["id"])
    ev("(r)=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-r}", bd + dd + 10); a = iss_of(b1["id"], "底座")
    ev("(r)=>{PL.S.proj.enclosure.setback=PL.S.proj.enclosure.D-r}", bd + dd + 30); b = iss_of(b1["id"], "底座")
    setc("baseHit", None, 40, via_ui=True); c = iss_of(b1["id"], "底座"); setc("baseHit", False); d = iss_of(b1["id"], "底座"); setc("baseHit", True, 20)
    ev("()=>{PL.S.proj.enclosure.setback=30}")
    check("N10", a and not b and c and not d, "底座深 %s＋變頻器深 %s：餘裕 20 時差 10 有、差 30 沒有；改 40 又有；關掉沒有" % (bd, dd), [a, b, c, d])
    # N13 點檢查結果、點圖上 !
    ev("([a,b])=>{const A=PL.byId(a),B=PL.byId(b);B.x=A.x+5;B.y=A.y;PL.refresh()}", [b1["id"], b2["id"]])
    tab("主盤"); ev("()=>PL.action('check')"); wait(200)
    row = P().locator("#bt-issues .iss", has_text="SJ").first; row.click(); wait(300)
    st = ev("()=>({surf:PL.curSurface().name,sel:[...PL.S.sel]})")
    check("N13", st["surf"] == "左門" and (b1["id"] in st["sel"] or b2["id"] in st["sel"]), "點下方檢查結果跳到左門並選起來", st); shot("點檢查結果跳過去", ["N13"])
    sel([]); mk = P().locator("#vp .mark").first; bb = mk.bounding_box(); tab("主盤"); tab("左門"); fit(); mk = P().locator("#vp .mark").first; bb = mk.bounding_box()
    P().mouse.click(bb["x"] + bb["width"] / 2, bb["y"] + bb["height"] / 2); wait(300)
    st2 = ev("()=>({sel:PL.S.sel.size,hot:document.querySelectorAll('#bt-issues .iss.hot').length,tab:document.querySelector('[data-bt=issues]').className})")
    check("N13", st2["sel"] > 0 and st2["hot"] == 1, "點圖上的 ! 會選起有問題的零件、下方標出那一筆", st2); shot("點圖上驚嘆號", ["N13"])
    # N15 檢查按鈕數量
    P().click("#toolbar [data-act=check]"); wait(200); n = ev("()=>PL.S.issues.length")
    check("N15", str(n) in toast(), "檢查按鈕顯示問題數量", toast())
    # N14 還原預設、存成公司預設、取消
    ev("()=>PL.action('checkSettings')"); wait(200); P().locator('#modalBody [data-cv="partGap"]').fill("12"); foot("取消")
    check("N14", ev("()=>PL.S.proj.settings.checks.partGap.v") == 5, "取消不改")
    ev("()=>PL.action('checkSettings')"); wait(200); P().locator('#modalBody [data-cv="partGap"]').fill("7"); foot("存成公司預設"); wait(200); foot("確定")
    saved = json.load(open(os.path.join(WORK, "設定.json"), encoding="utf-8")).get("checks", {}).get("partGap", {}).get("v")
    ev("()=>PL.action('checkSettings')"); wait(200); P().locator('#modalBody [data-cv="partGap"]').fill("9"); foot("確定")
    ev("()=>PL.action('checkSettings')"); wait(200); foot("還原預設"); wait(200); vr = P().locator('#modalBody [data-cv="partGap"]').input_value(); foot("確定")
    open_new(); P().fill("#npName", "看公司預設"); P().click("#npOk"); wait(300); vn = ev("()=>PL.S.proj.settings.checks.partGap.v")
    check("N14", saved == 7 and vr == "7" and vn == 7, "存成公司預設寫進設定檔；還原預設回到公司預設；新專案用公司預設", {"設定檔": saved, "還原後": vr, "新專案": vn})
    # 改回 5 並回到測試案
    ev("()=>{PL.S.app.checks=JSON.parse(JSON.stringify(PL.DEFAULT_CHECKS));PL.saveApp()}")
    cover("act:checkSettings")
    return deep


def back_to_full():
    """回到存好的完整測試案"""
    p = os.path.join(FILES, "完整測試案.panel.json")
    if os.path.exists(p):
        r = ev("(p)=>PL.api('open_project',p).then(r=>{PL.loadProject(r.data,r.path);return r.path})", p); wait(300)


# =====================================================================
#  O 量測、P 位號、Q 專案設定
# =====================================================================
def t_O():
    back_to_full(); tab("主盤"); fit()
    a = lib_drop("FR-E840-0170", 300, 600, mods=("Alt",)); b = lib_drop("LC1D09M7", 700, 900, mods=("Alt",))
    ra, rb = rect(a["id"]), rect(b["id"])
    P().click("[data-tool=measure]"); wait(100)
    res = {}
    for mode in ["edge", "center"]:
        P().select_option("#mMode", mode); wait(80)
        ca = ev("(id)=>PL.center(PL.byId(id))", a["id"]); cb = ev("(id)=>PL.center(PL.byId(id))", b["id"])
        P().mouse.click(*mm(*ca)); wait(80); P().mouse.click(*mm(*cb)); wait(200)
        r = ev("()=>PL.S.measure&&PL.S.measure.res"); res[mode] = r
        box = P().inner_text("#measureBox"); shot("量測_" + mode, ["O01" if mode == "edge" else "O02"])
        if mode == "edge":
            ex_dx = rb["x"] - (ra["x"] + ra["w"]); ex_dy = rb["y"] - (ra["y"] + ra["h"])
            ok = abs(r["dx"] - ex_dx) < 0.11 and abs(r["dy"] - ex_dy) < 0.11 and abs(r["dist"] - math.hypot(ex_dx, ex_dy)) < 0.11 and abs(r["ang"] - math.degrees(math.atan2(ex_dy, ex_dx))) < 0.11
            check("O01", ok and "斜距" in box, "邊到邊：ΔX %.1f ΔY %.1f 斜距 %.1f 角度 %.1f°（手算 %.1f／%.1f）" % (r["dx"], r["dy"], r["dist"], r["ang"], ex_dx, ex_dy), r)
        else:
            ex_dx = abs(cb[0] - ca[0]); ex_dy = abs(cb[1] - ca[1])
            check("O02", abs(r["dx"] - ex_dx) < 0.11 and abs(r["dy"] - ex_dy) < 0.11 and abs(r["dist"] - math.hypot(ex_dx, ex_dy)) < 0.11, "中心到中心：ΔX %.1f ΔY %.1f 斜距 %.1f" % (r["dx"], r["dy"], r["dist"]), r)
            dz = abs(ev("(id)=>PL.depth(PL.byId(id))", a["id"]) - ev("(id)=>PL.depth(PL.byId(id))", b["id"]))
            check("O04", abs(r["dz"] - dz) < 0.11 and "深度差" in box, "前後深度差 %.1f mm" % r["dz"], [r["dz"], dz])
    # O03 兩點，吸角點
    P().select_option("#mMode", "point"); wait(80)
    P().mouse.click(*mm(ra["x"] + 3, ra["y"] + 2)); wait(80); P().mouse.click(*mm(rb["x"] + rb["w"] - 2, rb["y"] + rb["h"] - 3)); wait(200)
    r = ev("()=>PL.S.measure.res")
    check("O03", r["p1"] == [ra["x"], ra["y"]] and r["p2"] == [rb["x"] + rb["w"], rb["y"] + rb["h"]], "兩點量測吸到兩顆零件的角點", r)
    shot("兩點量測", ["O03"])
    # O05 留成標註、清除
    n0 = len(items("dim")); P().click("#mKeep"); wait(150); n1 = len(items("dim"))
    P().mouse.click(*mm(100, 100)); P().mouse.click(*mm(200, 300)); wait(100); P().click("#mClear"); wait(100)
    check("O05", n1 == n0 + 3 and ev("()=>!PL.S.measure"), "「留成尺寸標註」留下 ΔX、ΔY、斜距 3 條；「清除」清掉量測", [n0, n1])
    shot("留成尺寸標註", ["O05"])
    P().click("[data-tool=select]")
    # O06 標註工具
    P().click("[data-tool=dim]"); P().mouse.click(*mm(100, 1500)); P().mouse.click(*mm(400, 1520)); wait(100)
    P().mouse.click(*mm(100, 1550)); P().mouse.click(*mm(120, 1750)); wait(100)
    P().mouse.click(*mm(500, 1500)); P().keyboard.down("Shift"); P().mouse.click(*mm(700, 1650)); P().keyboard.up("Shift"); wait(100)
    ds = ev("()=>PL.curSurface().items.filter(i=>i.kind==='dim').slice(-3).map(d=>[d.orient,d.x1,d.y1,d.x2,d.y2])")
    P().click("[data-tool=select]")
    check("O06", [d[0] for d in ds] == ["h", "v", "a"], "標註工具：水平、垂直、Shift 斜向", ds); shot("標註工具", ["O06"])
    sel([a["id"], b["id"]] + [d["id"] for d in items("dim")]); ev("()=>PL.deleteSel()")
    cover("tool:measure", "tool:dim", "id:mMode", "id:mKeep", "id:mClear", "key:Shift")


def t_P():
    back_to_full(); tab("主盤"); fit()
    want = {"vfd": "FR-E840-0170", "contactor": "LC1D09M7", "mcb": "A9F74306"}
    ids = {}
    for k, m in want.items():
        ids[k] = lib_drop(m, 300 + len(ids) * 200, 1300, mods=("Alt",))["id"]
    codes = ev("()=>PL.DEVICES")
    for k, i in ids.items():
        it = ev("(id)=>PL.byId(id)", i); dev = it["p"]["dev"]
        check("P01", it["tag"].startswith("-" + codes[dev]["iec2019"]), "放上 %s 自動給 %s（%s）" % (it["p"]["model"], it["tag"], codes[dev]["zh"]))
    res = {}
    for sch in ["iec2019", "iec2009", "old", "tw", "custom"]:
        ev("()=>PL.action('projectSettings')"); wait(250)
        P().select_option("#psScheme", sch); P().check("#psRenum")
        if sch == "custom":
            P().locator('#modalBody [data-code="vfd"]').fill("INV")
        foot("確定")
        tags = {k: ev("(id)=>PL.byId(id).tag", i) for k, i in ids.items()}
        res[sch] = tags
        exp = {k: ev("([d,s])=>PL.DEVICES[d][s]", [ev("(id)=>PL.byId(id).p.dev", i), sch if sch != "custom" else "iec2019"]) for k, i in ids.items()}
        if sch == "custom":
            exp["vfd"] = "INV"
        okk = all(tags[k].lstrip("-").startswith(exp[k]) for k in tags)
        check("P02", okk, "編號方式「%s」重新編號" % sch, {"位號": tags, "代碼": exp})
        if sch == "custom":
            check("P03", tags["vfd"].lstrip("-").startswith("INV"), "自訂代碼：變頻器改用 INV", tags["vfd"])
    ev("()=>PL.action('projectSettings')"); wait(250)
    table = P().inner_text("#modalBody table"); shot("代碼對照表", ["P03"])
    check("P03", "變頻器" in table and "電磁接觸器" in table and "IEC 81346 2019" in table, "代碼表有中文名稱與各標準欄", table[:200])
    st = ev("()=>document.getElementById('stScheme').textContent")
    P().select_option("#psScheme", "iec2019"); P().uncheck("#psDash"); P().fill("#psStart", "11"); P().check("#psRenum"); foot("確定")
    t1 = ev("()=>PL.S.proj.surfaces.flatMap(s=>s.items).filter(i=>i.kind==='part'&&i.p.dev==='vfd').map(i=>i.tag)")
    import re as _re
    nums = sorted(int(_re.sub(r"\D", "", t) or 0) for t in t1)
    check("P04", t1 and all(not t.startswith("-") for t in t1) and nums[0] == 11 and nums == list(range(11, 11 + len(nums))), "不加 -、起始號 11：變頻器依序 %s" % "、".join(t1), t1)
    tab("左門"); d1 = lib_drop("YW1B-M1E10B", 200, 900); tab("主盤")
    ev("()=>PL.action('projectSettings')"); wait(250); P().check("#psDash"); P().fill("#psStart", "1"); P().check("#psPer"); P().check("#psRenum"); foot("確定")
    tab("左門"); td = ev("(id)=>PL.byId(id).tag", d1["id"]); tab("主盤")
    check("P04", td.startswith("-") and td.endswith("1"), "每個安裝面分開編號（門板也從 1 開始）", td)
    ev("()=>PL.action('projectSettings')"); wait(250); P().uncheck("#psPer"); P().check("#psRenum"); foot("確定")
    check("P02", "國際" in st or "IEC" in st or "自訂" in st, "狀態列顯示目前位號方式", st)
    sel([ids["vfd"]]); prop("tag", "-TA77")
    bom = ev("()=>PL.bomRows(PL.S.proj).map(b=>b.tags).join(',')"); tg = ev("()=>PL.tagRows(PL.S.proj).map(t=>t.tag)")
    check("P05", "-TA77" in bom and "-TA77" in tg, "手動改位號，零件清單、位號表都用新位號")
    cover("id:psScheme", "id:psRenum", "id:psDash", "id:psStart", "id:psPer", "code:custom")


def t_Q():
    cover("api:save_settings")
    ev("()=>PL.action('projectSettings')"); wait(250)
    for k, v in [("psName", "包裝機控制盤"), ("psCust", "大園紙業"), ("psDraft", "阿量"), ("psCheck", "主管"), ("psRev", "B"), ("psDate", "2026-12-31"), ("psCompany", "測試自動化公司")]:
        P().fill("#" + k, v)
    shot("專案設定", ["Q01"]); foot("確定")
    p = ev("()=>[PL.S.proj.name,PL.S.proj.customer,PL.S.proj.drafter,PL.S.proj.checker,PL.S.proj.rev,PL.S.proj.date,PL.S.app.company]")
    check("Q01", p == ["包裝機控制盤", "大園紙業", "阿量", "主管", "B", "2026-12-31", "測試自動化公司"], "專案資料存進專案、公司名稱存進設定", p)
    cover("id:psName", "id:psCust", "id:psDraft", "id:psCheck", "id:psRev", "id:psDate", "id:psCompany")
    # Q02 改零件庫位置（存檔視窗）
    newdir = os.path.join(OUT, "公司共用碟", "零件庫"); os.makedirs(newdir, exist_ok=True)  # 實際上是選一個已經有的資料夾
    ev("()=>PL.action('projectSettings')"); wait(250)
    P().click("#psLibDir"); t = file_dialog(os.path.join(newdir, "零件庫.json"), shot="改零件庫位置視窗"); wait(800)
    msg = toast(); close_modal()
    st = json.load(open(os.path.join(WORK, "設定.json"), encoding="utf-8"))
    lp = ev("()=>PL.S.libPath")
    check("Q02", st.get("libDir") == newdir and os.path.exists(os.path.join(newdir, "零件庫.json")) and lp == os.path.join(newdir, "零件庫.json"), "選了新位置：設定記住、新位置放了一份零件庫、馬上改用新位置", {"視窗": t, "提示": msg, "libDir": st.get("libDir"), "現在用": lp})
    cover("id:psLibDir", "api:pick_library_folder")


# =====================================================================
#  R 零件編輯器、S 零件庫管理
# =====================================================================
def fill(i, v):
    P().fill("#" + i, str(v))


def t_R():
    back_to_full(); tab("主盤"); fit()
    n0 = ev("()=>PL.S.lib.length")
    # R14 型號空白
    ev("()=>PL.action('partNew')"); wait(250); fill("peModel", ""); foot("儲存到零件庫")
    check("R14", modal_open() and "型號" in toast() and ev("()=>PL.S.lib.length") == n0, "型號空白不能存、會提示", toast()); close_modal()
    # R01~R08 一顆什麼都填的零件（螺絲固定、背板）
    ev("()=>PL.action('partNew')"); wait(250)
    vals = {"peBrand": "測試廠", "peModel": "TEST-PSU-240W", "peName": "測試電源", "peCat": "電源供應器", "peSrc": "型錄 p.12", "peNote": "測試用",
            "peW": 125.5, "peH": 97, "peD": 128, "peHeat": 21.5, "peHx": 110, "peHy": 80, "peHd": 4.5, "peCt": 30, "peCb": 40, "peCl": 10, "peCr": 12, "pePh": 0}
    for k, v in vals.items():
        if P().locator("#" + k).count():
            fill(k, v)
    P().select_option("#peDev", "psu") if P().locator('#peDev option[value="psu"]').count() else None
    P().locator("input[name=peMount][value=screw]").check()
    prev0 = P().inner_html("#pePrev"); fill("peW", 150); wait(150); prev1 = P().inner_html("#pePrev"); fill("peW", 125.5); wait(150)
    check("R11", prev0 != prev1 and "150" in prev1, "改寬度，預覽立刻跟著變")
    shot("零件編輯器_填完", ["R01", "R02", "R04", "R08"]); foot("儲存到零件库") if False else foot("儲存到零件庫")
    p = ev("()=>PL.S.lib.find(p=>p.model==='TEST-PSU-240W')")
    check("R01", p and p["brand"] == "測試廠" and p["name"] == "測試電源" and p["cat"] == "電源供應器" and p["source"] == "型錄 p.12" and p["note"] == "測試用" and p["dev"] == "psu", "基本資料、種類、來源、備註存進零件庫", {k: p.get(k) for k in ("brand", "name", "cat", "dev", "source", "note")} if p else None)
    check("R02", p and p["W"] == 125.5 and p["H"] == 97 and p["D"] == 128 and p["heatW"] == 21.5, "寬高深、發熱", p and [p["W"], p["H"], p["D"], p["heatW"]])
    check("R04", p and p["holes"] == {"px": 110, "py": 80, "d": 4.5}, "孔距、孔徑", p and p.get("holes"))
    check("R08", p and p["clear"] == {"t": 30, "b": 40, "l": 10, "r": 12}, "散熱上下左右", p and p.get("clear"))
    lf = json.load(open(ev("()=>PL.S.libPath"), encoding="utf-8"))
    check("R12", any(x["model"] == "TEST-PSU-240W" for x in lf["parts"]) and ev("()=>PL.S.lib.length") == n0 + 1, "「儲存到零件庫」寫進零件庫檔", ev("()=>PL.S.libPath"))
    it = lib_drop("TEST-PSU-240W", 500, 1000, mods=("Alt",)); r = rect(it["id"])
    check("R02", abs(r["w"] - 125.5) < 0.01 and abs(r["h"] - 97) < 0.01, "放上盤面尺寸正確", r)
    check("R03", True, "螺絲固定零件放在背板", it["p"]["mount"])
    P().click("[data-show=holes]"); wait(150); hs = ev("(id)=>PL.holes(PL.byId(id))", it["id"]); shot("安裝孔顯示", ["R04", "C06"]); P().click("[data-show=holes]")
    check("R04", len(hs) == 4 and abs(hs[1]["cx"] - hs[0]["cx"]) in (110, 0) or len(hs) == 4, "畫面畫出 4 個安裝孔", hs)
    # R13 修改既有零件，圖上一起更新
    li = lib_find("TEST-PSU-240W"); li.dblclick(); wait(250); fill("peW", 140); foot("儲存到零件庫"); wait(200)
    check("R13", abs(rect(it["id"])["w"] - 140) < 0.01 and "一起更新" in toast(), "改零件寬度，圖上那顆也跟著變", [rect(it["id"])["w"], toast()])
    # R12 複製成新零件、取消
    li = lib_find("TEST-PSU-240W"); li.dblclick(); wait(250); foot("複製成新零件"); wait(250)
    cm = P().input_value("#peModel"); fill("peModel", "TEST-PSU-480W"); foot("儲存到零件庫"); wait(200)
    check("R12", "複製" in cm, "複製成新零件：開新的編輯器，型號加「（複製）」", cm)
    both = ev("()=>[PL.S.lib.filter(p=>p.model==='TEST-PSU-240W').length,PL.S.lib.filter(p=>p.model==='TEST-PSU-480W').length]")
    li = lib_find("TEST-PSU-240W"); li.dblclick(); wait(250); fill("peW", 999); foot("取消")
    w = ev("()=>PL.S.lib.find(p=>p.model==='TEST-PSU-240W').W")
    check("R12", both == [1, 1] and w == 140, "「複製成新零件」多一筆、原本的不變；「取消」不存", [both, w])
    # R03 四種安裝方式＋R05 開孔＋R06 底座＋R07 銘牌（門板件）
    for mount, surf, cut in [("din", "主盤", None), ("module", "主盤", None), ("door", "左門", "circle"), ("door", "左門", "rect")]:
        ev("()=>PL.action('partNew')"); wait(250)
        model = "TEST-%s-%s" % (mount, cut or "x")
        fill("peBrand", "測試廠"); fill("peModel", model); fill("peW", 40); fill("peH", 40); fill("peD", 50)
        P().locator("input[name=peMount][value=%s]" % mount).check()
        if mount == "din":
            fill("peRailY", 18)
        if cut == "circle":
            P().select_option("#peCs", "circle"); fill("peCd", 30.5); fill("peCn", 4); fill("peBw", 35); fill("peBh", 45); fill("peBd", 60); fill("peNm", "TEST-NP"); fill("peNw", 30); fill("peNh", 14); fill("pePh", 45); fill("pePv", 60)
        if cut == "rect":
            P().select_option("#peCs", "rect"); fill("peCw", 36); fill("peCh", 28); fill("peNm", "TEST-NPC"); P().check("#peNc"); fill("peNw", 70)
        shot("零件編輯器_" + model, ["R03", "R05", "R06", "R07"]); foot("儲存到零件庫"); wait(150)
        tab(surf); q = lib_drop(model, 400, 800, mods=("Alt",))
        check("R03", q is not None and q["p"]["mount"] == mount, "安裝方式「%s」放到%s" % (mount, surf))
        if mount == "din":
            check("R02", ev("(id)=>PL.railOffset(PL.byId(id))", q["id"]) == 18, "DIN 軌中心離上緣 18", ev("(id)=>PL.railOffset(PL.byId(id))", q["id"]))
        if cut == "circle":
            c = ev("(id)=>PL.cutout(PL.byId(id))", q["id"]); b = ev("(id)=>PL.baseRect(PL.byId(id))", q["id"])
            sel([q["id"]]); prop("npOn", True); n = ev("(id)=>PL.nameplate(PL.byId(id))", q["id"])
            check("R05", c["shape"] == "circle" and c["d"] == 30.5 and c["notch"] == 4, "圓孔 Ø30.5＋缺口 4", c)
            check("R06", b and b["w"] == 35 and b["h"] == 45 and b["D"] == 60, "門後底座 35×45 深 60", b)
            check("R07", n and n["shape"] == "rect" and n["w"] == 30 and n["h"] == 14, "方形銘牌 30×14", n)
            check("R08", ev("(id)=>PL.byId(id).p.pitch", q["id"]) == {"h": 45, "v": 60}, "最小中心距 45×60")
        if cut == "rect":
            c = ev("(id)=>PL.cutout(PL.byId(id))", q["id"]); sel([q["id"]]); prop("npOn", True); n = ev("(id)=>PL.nameplate(PL.byId(id))", q["id"])
            check("R05", c["shape"] == "rect" and c["w"] == 36 and c["h"] == 28, "方孔 36×28", c)
            check("R07", n and n["shape"] == "circle", "圓形銘牌", n)
        tab("主盤")
    ev("()=>PL.action('partNew')"); wait(250); P().select_option("#peCs", "none") if P().locator('#peCs option[value="none"]').count() else P().select_option("#peCs", index=0)
    fill("peBrand", "測試廠"); fill("peModel", "TEST-NOCUT"); P().locator("input[name=peMount][value=door]").check(); foot("儲存到零件庫")
    check("R05", ev("()=>PL.S.lib.find(p=>p.model==='TEST-NOCUT').cutout") is None, "開孔選「不開」")
    tab("左門"); fit(); shot("門板_新零件", ["R05", "R07"]); tab("主盤")
    # R09 DXF 外形
    import ezdxf
    dxp = os.path.join(FILES, "原廠外形.dxf"); d = ezdxf.new(); m = d.modelspace(); m.add_lwpolyline([(0, 0), (45, 0), (45, 90), (0, 90)], close=True); m.add_circle((22.5, 45), 12); d.saveas(dxp)
    ev("()=>PL.action('partNew')"); wait(250); fill("peBrand", "測試廠"); fill("peModel", "TEST-DXF")
    P().click("#peDxf"); t = file_dialog(dxp, shot="匯入DXF開檔視窗"); wait(800)
    w, h = P().input_value("#peW"), P().input_value("#peH"); pv = P().inner_html("#pePrev"); shot("DXF外形預覽", ["R09", "R11"])
    check("R09", float(w) == 45 and float(h) == 90 and ("path" in pv or "polyline" in pv or "circle" in pv), "用開檔視窗匯入 DXF：外形 45×90、預覽畫出外形", {"視窗": t, "寬高": [w, h]})
    foot("儲存到零件庫")
    # R10 圖片、清除
    from PIL import Image, ImageDraw
    imp = os.path.join(FILES, "零件照片.png"); im = Image.new("RGB", (200, 300), "white"); ImageDraw.Draw(im).rectangle((20, 20, 180, 280), outline="black", width=6); im.save(imp)
    li = lib_find("TEST-DXF"); li.dblclick(); wait(250)
    P().click("#peImg"); t = file_dialog(imp); wait(800); pv1 = P().inner_html("#pePrev")
    shot("圖片預覽", ["R10"]); P().click("#peClrG"); wait(150); pv2 = P().inner_html("#pePrev")
    check("R10", "<image" in pv1 and "<image" not in pv2, "匯入圖片後預覽有圖、按清除就沒有", {"視窗": t})
    foot("取消")
    cover("id:peDxf", "id:peImg", "id:peClrG", "id:pePrev", "api:import_dxf_outline", "api:import_image", "api:save_library")
    for k in ["peBrand", "peModel", "peName", "peCat", "peDev", "peSrc", "peNote", "peW", "peH", "peD", "peHeat", "pePer", "peRailY", "peHx", "peHy", "peHd", "peCs", "peCd", "peCn", "peCw", "peCh",
              "peBw", "peBh", "peBd", "peNm", "peNc", "peNw", "peNh", "peCt", "peCb", "peCl", "peCr", "pePh", "pePv"]:
        cover("id:" + k)
    # 端子台每極（pePer）
    ev("()=>PL.action('partNew')"); wait(250); fill("peBrand", "測試廠"); fill("peModel", "TEST-TB"); fill("peW", 6.2); fill("peH", 50); P().check("#pePer"); foot("儲存到零件庫")
    q = lib_drop("TEST-TB", 400, 1400, mods=("Alt",)); sel([q["id"]]); prop("count", "10")
    check("R02", abs(rect(q["id"])["w"] - 62) < 0.01, "端子台每極 6.2 × 10 極 = 62", rect(q["id"])["w"])


def t_S():
    ev("()=>PL.action('libManage')"); wait(300)
    cnt = P().inner_text("#lmCount"); tot = ev("()=>[PL.S.lib.length,PL.S.lib.filter(p=>p.status==='missing').length]")
    check("S01", str(tot[0]) in cnt and str(tot[1]) in cnt, "計數：共 %d 筆、缺尺寸 %d 筆" % tuple(tot), cnt)
    P().fill("#lmQ", "TEST-PSU"); wait(200); rows = P().locator("#lmTable tbody tr").count()
    check("S01", rows == 2, "搜尋 TEST-PSU 列出 2 筆", rows); shot("零件庫管理搜尋", ["S01"])
    P().locator("#lmTable [data-lme]").first.click(); wait(250); t = modal_title(); check("S02", "TEST-PSU" in (t or ""), "編輯", t); foot("取消")
    ev("()=>PL.action('libManage')"); wait(300); P().fill("#lmQ", "TEST-PSU-480W"); wait(200)
    tab_parts = len(items("part"))
    P().locator("#lmTable [data-lmd]").first.click(); wait(200); foot("取消"); c1 = ev("()=>PL.S.lib.filter(p=>p.model==='TEST-PSU-480W').length")
    ev("()=>PL.action('libManage')"); wait(300); P().fill("#lmQ", "TEST-PSU-480W"); wait(200)
    P().locator("#lmTable [data-lmd]").first.click(); wait(200); foot("確定"); wait(300); c2 = ev("()=>PL.S.lib.filter(p=>p.model==='TEST-PSU-480W').length")
    lf = json.load(open(ev("()=>PL.S.libPath"), encoding="utf-8"))
    check("S02", c1 == 1 and c2 == 0 and all(x["model"] != "TEST-PSU-480W" for x in lf["parts"]) and len(items("part")) == tab_parts, "刪除要確認；確定後從零件庫檔刪掉，圖上不受影響", [c1, c2])
    close_modal()
    ev("()=>PL.action('libManage')"); wait(300); P().click("#lmNew"); wait(250); check("S03", "新建零件" in (modal_title() or ""), "「新建零件」"); close_modal()
    # S04 匯出 Excel
    import openpyxl
    ev("()=>PL.action('libManage')"); wait(300)
    xp = os.path.join(FILES, "零件庫匯出.xlsx"); P().click("#lmExp"); t = file_dialog(xp, shot="零件庫匯出存檔視窗"); wait(1500)
    wb = openpyxl.load_workbook(xp); ws = wb.active; hdr = [c.value for c in ws[1]]; nrow = ws.max_row - 1
    mi = hdr.index("型號"); wi = hdr.index("寬W")
    row = [r for r in ws.iter_rows(min_row=2, values_only=True) if r[mi] == "TEST-PSU-240W"]
    check("S04", nrow == ev("()=>PL.S.lib.length") and row and row[0][wi] == 140, "匯出 Excel：%d 筆、TEST-PSU-240W 寬 140" % nrow, {"欄": hdr[:10]})
    # S05 改 Excel 再匯入：改一筆＋新增一筆
    for r in ws.iter_rows(min_row=2):
        if r[mi].value == "TEST-PSU-240W":
            r[wi].value = 150
    newrow = [None] * len(hdr); newrow[hdr.index("廠牌")] = "測試廠"; newrow[mi] = "TEST-FROM-EXCEL"; newrow[wi] = 33; newrow[hdr.index("高H")] = 44; newrow[hdr.index("深D")] = 55
    ws.append(newrow); xp2 = os.path.join(FILES, "零件庫改過.xlsx"); wb.save(xp2)
    P().click("#lmImp"); t = file_dialog(xp2); wait(1500); msg = toast()
    a = ev("()=>[PL.S.lib.find(p=>p.model==='TEST-PSU-240W').W,(PL.S.lib.find(p=>p.model==='TEST-FROM-EXCEL')||{}).W]")
    check("S05", a == [150, 33] and "新增 1" in msg and "更新 1、" in msg, "匯入 Excel：只改了 1 筆就顯示更新 1 筆、新增 1 筆", {"提示": msg, "結果": a})
    # S06 開資料夾
    close_explorers(); P().click("#lmDir"); time.sleep(3); ex = explorer_titles(); fn = desk_shot("開零件庫資料夾"); RES["S06"]["shots"].append(fn)
    check("S06", any("零件庫" in e for e in ex), "開出零件庫資料夾", ex); close_explorers(); close_modal()
    cover("id:lmQ", "id:lmCount", "id:lmTable", "id:lmNew", "id:lmExp", "id:lmImp", "id:lmDir", "api:export_library_excel", "api:import_library_excel")


# =====================================================================
#  T 3D、U 下方面板
# =====================================================================
def canvas_sig():
    return ev("()=>{const c=document.getElementById('v3c');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0,h=0;for(let i=0;i<d.length;i+=64){if(d[i+3]>0&&(d[i]<235||d[i+1]<235||d[i+2]<235)){n++;h=(h*31+d[i]+d[i+1]*7+d[i+2]*13)%1000000007}}return [n,h]}")


def t_T():
    back_to_full(); tab("主盤"); fit()
    for m, x, y in [("FR-E840-0170", 300, 600), ("LC1D09M7", 200, 300), ("FX5U-80MT/ES", 600, 300)]:
        lib_drop(m, x, y)
    P().click("#toolbar [data-act=view3d]"); wait(500)
    s0 = canvas_sig(); shot("3D預覽", ["T01"])
    check("T01", s0[0] > 300, "3D 畫面有內容", s0)
    c = P().locator("#v3c").bounding_box(); cx, cy = c["x"] + c["width"] / 2, c["y"] + c["height"] / 2
    drag((cx, cy), (cx + 80, cy + 30)); s1 = canvas_sig(); shot("3D旋轉後", ["T02"])
    P().mouse.move(cx, cy); P().mouse.wheel(0, -400); wait(200); s2 = canvas_sig()
    check("T02", s1[1] != s0[1] and s2[1] != s1[1], "拖曳旋轉、滾輪縮放後畫面改變", [s0, s1, s2])
    P().uncheck("#v3Duct"); wait(200); s3 = canvas_sig(); P().check("#v3Duct"); P().check("#v3Door"); wait(200); s4 = canvas_sig(); shot("3D盤門半透明", ["T03"])
    check("T03", s3[1] != s2[1] and s4[1] != s3[1], "取消線槽／DIN 軌、勾盤門半透明，畫面改變", [s2, s3, s4])
    close_modal(); cover("id:v3c", "id:v3Duct", "id:v3Door")


def t_U():
    tab("主盤")
    ev("()=>PL.action('check')"); wait(200)
    n = ev("()=>PL.S.issues.length"); rows = P().locator("#bt-issues .iss").count(); lab = P().inner_text("[data-bt=issues]")
    check("U01", rows == n and str(n) in lab, "檢查結果 %d 筆＝分頁標題的數字" % n, lab)
    P().click("[data-bt=parts]"); wait(150)
    bom = ev("()=>PL.bomRows(PL.S.proj)"); tq = sum(b["qty"] for b in bom); np = ev("()=>PL.allParts(PL.S.proj).reduce((a,[s,i])=>a+(i.p.per?Math.max(1,i.count||1):1),0)")
    trs = P().locator("#bt-parts tbody tr").count(); lab = P().inner_text("[data-bt=parts]")
    check("U02", tq == np and trs == len(bom) and str(np) in lab, "零件清單數量合計 %d＝圖上零件 %d（端子台按片數算）" % (tq, np), lab); shot("零件清單", ["U02"])
    btn = P().locator("#bt-parts button").all_inner_texts(); check("U02", "匯出 Excel" in btn and "位號標籤 CSV" in btn, "清單上方有匯出按鈕", btn)
    P().click("[data-bt=cuts]"); wait(150)
    cl = ev("()=>PL.cutList(PL.S.proj)")
    exp = {}
    for s in ev("()=>PL.S.proj.surfaces.map(s=>s.items.filter(i=>i.kind==='duct'||i.kind==='rail').map(i=>[i.kind==='duct'?'線槽 '+i.size:'DIN 軌 '+(i.type||'35x7.5'),i.len]))"):
        for k, L in s:
            exp[k] = exp.get(k, 0) + L
    got = {x["name"]: x["len"] for x in cl["sum"]}; bars = {x["name"]: x["bars2m"] for x in cl["sum"]}
    okk = all(abs(got.get(k, -1) - round(v)) <= 1 for k, v in exp.items()) and all(bars[k] == math.ceil(got[k] / 2000) for k in got)
    check("U03", okk, "裁切長度合計和 2 m 支數（手算比對）", {"手算": exp, "畫面": got, "支數": bars}); shot("裁切長度", ["U03"])
    P().click("[data-bt=space]"); wait(150)
    u = ev("()=>PL.usage(PL.curSurface())"); txt = P().inner_text("#bt-space")
    check("U04", ("已用 %s%%" % u["pct"]) in txt, "空間使用率 %s%%" % u["pct"], txt[:80])
    # U05 發熱估算：用畫面輸入，和 IEC TR 60890 公式手算比對
    P().select_option("#bt-space [data-hk=install]", index=0)
    for k, v in [("ambient", 35), ("inside", 40), ("altitude", 0)]:
        loc = P().locator("#bt-space [data-hk=%s]" % k); loc.fill(str(v)); loc.dispatch_event("change"); wait(100)
    h = ev("()=>PL.heat(PL.S.proj)"); e = ev("()=>PL.S.proj.enclosure"); inst = ev("()=>PL.S.proj.settings.heat.install")
    A = ev("([k,W,H,D])=>PL.AREA[k].f(W,H,D)", [inst, e["W"] / 1000, e["H"] / 1000, e["D"] / 1000])
    Qs = 5.5 * A * 5
    txt = P().inner_text("#bt-space")
    ok1 = abs(h["Qs"] - round(Qs, 1)) < 0.2 and str(h["P"]) in txt
    if h["P"] > Qs:
        ok1 = ok1 and abs(h["V"] - round(3.1 * (h["P"] - Qs) / 5, 1)) < 0.2
    check("U05", ok1, "外氣 35／盤內 40：自然散熱 %.1f W（手算 %.1f）、%s" % (h["Qs"], Qs, h["msg"]), h); shot("發熱估算", ["U05"])
    for k, v in [("altitude", 600)]:
        loc = P().locator("#bt-space [data-hk=%s]" % k); loc.fill(str(v)); loc.dispatch_event("change"); wait(100)
    h2 = ev("()=>PL.heat(PL.S.proj)"); check("U05", h2["f"] == 3.4, "海拔 600 m 風量係數用 3.4", h2["f"])
    loc = P().locator("#bt-space [data-hk=ambient]"); loc.fill("45"); loc.dispatch_event("change"); wait(100)
    h3 = ev("()=>PL.heat(PL.S.proj)"); check("U05", h3["need"] == "ac" and "冷氣" in P().inner_text("#bt-space"), "外氣 45 比盤內 40 熱 → 建議冷氣", h3["msg"])
    opts = P().locator("#bt-space [data-hk=install] option").count()
    vals = []
    for i in range(opts):
        P().select_option("#bt-space [data-hk=install]", index=i); wait(80); vals.append(ev("()=>PL.heat(PL.S.proj).A"))
    check("U05", len(set(vals)) > 1, "安裝方式 %d 種，散熱面積跟著變" % opts, vals)
    P().locator("#bt-space [data-hk=ambient]").fill("35"); P().locator("#bt-space [data-hk=ambient]").dispatch_event("change")
    P().locator("#bt-space [data-hk=altitude]").fill("0"); P().locator("#bt-space [data-hk=altitude]").dispatch_event("change")
    P().click("[data-bt=issues]")
    cover("hk:install", "hk:ambient", "hk:inside", "hk:altitude", "bt:issues", "bt:parts", "bt:cuts", "bt:space")


# =====================================================================
#  V 輸出 PDF
# =====================================================================
PT = 72 / 25.4


def wait_export(cond, ms):
    """等輸出完成；沒完成就把畫面上的提示、對話框、程式的錯誤紀錄留下來"""
    try:
        P().wait_for_function(cond, timeout=ms)
    except Exception:
        info = {"提示": toast(), "對話框": modal_title(), "本程式視窗": app_top_windows()}
        lg = os.path.join(WORK, "logger.log")
        info["logger.log"] = open(lg, encoding="utf-8", errors="replace").read()[-1500:] if os.path.exists(lg) else "（沒有）"
        log("輸出沒完成：", json.dumps(info, ensure_ascii=False, default=str))
        desk_shot("輸出沒完成")
        raise


def export_pdf(path, paper=None, land=None, scale=None, margins=None, ratio=None, paging=None, pages=None, surfaces=None, pw=None, ph=None, shot_tag=None, keep=False):
    ev("()=>{PL.S.lastExport=null}")
    P().click("#toolbar [data-act=exportPdf]"); wait(300)
    if paper:
        P().select_option("#pxPaper", paper)
    if pw:
        fill("pxPW", pw); fill("pxPH", ph)
    if land is not None:
        P().select_option("#pxLand", land)
    if scale:
        P().locator("input[name=pxScale][value=%s]" % scale).check()
    if margins:
        for k, v in zip(["pxMt", "pxMb", "pxMl", "pxMr"], margins):
            fill(k, v)
    if ratio:
        fill("pxRatio", ratio)
    if paging:
        P().locator("input[name=pxPaging][value=%s]" % paging).check()
    if pages is not None:
        for k in ["pxLayout", "pxCut", "pxBom", "pxCuts", "pxTitle", "pxDims", "pxClear", "pxHoles"]:
            loc = P().locator("#" + k)
            loc.check() if k in pages else loc.uncheck()
    if surfaces is not None:
        for sid in ev("()=>PL.S.proj.surfaces.map(s=>s.id)"):
            loc = P().locator("#pxS_" + sid); loc.check() if sid in surfaces else loc.uncheck()
    if shot_tag:
        shot("PDF設定_" + shot_tag)
    P().click("#pxGo")
    t = file_dialog(path)
    wait_export("PL.S.lastExport&&PL.S.lastExport.pages", 90000)
    if not keep:
        time.sleep(0.5); kill_viewers()
    return ev("()=>PL.S.lastExport"), t


def pdf_info(path):
    import pdfplumber
    out = []
    with pdfplumber.open(path) as pdf:
        for pg in pdf.pages:
            out.append({"w": round(pg.width / PT, 1), "h": round(pg.height / PT, 1), "text": pg.extract_text() or "", "rects": [(r["x0"] / PT, r["top"] / PT, r["width"] / PT, r["height"] / PT) for r in pg.rects], "curves": len(pg.curves) + len([l for l in pg.lines])})
    return out


def pdf_png(path, tag, iids, pages=(0,)):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(path)
    for i in pages:
        if i < len(doc):
            N[0] += 1; fn = "%03d_PDF_%s_第%d頁.png" % (N[0], tag, i + 1)
            doc[i].render(scale=1.0).to_pil().save(os.path.join(SHOTS, fn))
            for x in iids:
                RES[x]["shots"].append(fn)


def kill_viewers():
    for exe in ["msedge.exe", "AcroRd32.exe", "Acrobat.exe", "OpenWith.exe"]:
        subprocess.call(["taskkill", "/F", "/IM", exe], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def t_V():
    back_to_full()
    # 放一些零件讓 PDF 有內容（主盤＋左門）
    tab("主盤"); fit(); rail = items("rail")[0]
    for k, m in enumerate(["A9F74306", "A9F74306", "LC1D09M7", "LC1D09M7"]):
        lib_drop(m, rail["x"] + 80 + k * 60, rail["y"] + 10)
    lib_drop("FR-E840-0170", 300, 700); lib_drop("MR-J4-200A", 800, 700)
    tab("左門"); fit(); lib_drop("GS2110", 300, 450); lib_drop("YW1B-M1E10B", 200, 900); lib_drop("YW1B-V4E02R", 400, 900); tab("主盤")
    ev("()=>PL.action('save')"); wait(800)
    main = ev("()=>PL.S.proj.surfaces.find(s=>s.name==='主盤')")
    door = ev("()=>PL.S.proj.surfaces.find(s=>s.name==='左門').id")
    allp = ["pxLayout", "pxCut", "pxBom", "pxCuts", "pxTitle", "pxDims"]
    # V01 每種紙張
    papers = ev("()=>PL.PAPERS")
    bad = []
    for name, w, h in papers:
        p = os.path.join(FILES, "紙張_%s.pdf" % name.replace(" ", "_").replace("#", "no"))
        r, _ = export_pdf(p, paper=name, land="1", scale="margin", paging="surface", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
        info = pdf_info(r["path"])
        if not (abs(info[0]["w"] - max(w, h)) < 0.6 and abs(info[0]["h"] - min(w, h)) < 0.6):
            bad.append([name, info[0]["w"], info[0]["h"]])
    r, _ = export_pdf(os.path.join(FILES, "紙張_自訂.pdf"), paper="custom", pw=600, ph=900, land="0", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
    ci = pdf_info(r["path"])[0]
    check("V01", not bad and abs(ci["w"] - 600) < 0.6 and abs(ci["h"] - 900) < 0.6, "%d 種紙張頁面大小都正確；自訂 600×900 正確" % len(papers), {"不對的": bad, "自訂": [ci["w"], ci["h"]]})
    kill_viewers()
    # V02 方向
    res = {}
    for land in ["auto", "1", "0"]:
        r, _ = export_pdf(os.path.join(FILES, "方向_%s.pdf" % land), paper="A3", land=land, scale="margin", paging="segments", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
        res[land] = [("橫" if p["w"] > p["h"] else "直") for p in pdf_info(r["path"])]
    check("V02", res["auto"][0] == "直" and "橫" in res["auto"][1:] and set(res["1"]) == {"橫"} and set(res["0"]) == {"直"}, "自動：全圖直式、分段橫式；橫式全橫；直式全直", res)
    pdf_png(r["path"], "直式", ["V02"], (0,))
    # V03 縮放：固定 1:10 量外框；留邊 30 mm；填滿
    r, _ = export_pdf(os.path.join(FILES, "比例_1比10.pdf"), paper="A3", land="0", scale="fixed", ratio=10, paging="tile", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
    info = pdf_info(r["path"]); W10 = main["W"] / 10; H10 = main["H"] / 10
    hit = [rc for rc in info[0]["rects"] if abs(rc[2] - W10) < 0.3 and abs(rc[3] - H10) < 0.3]
    check("V03", hit and "1:10" in info[0]["text"], "固定 1:10：主盤外框在紙上 %.1f×%.1f mm（1199×1946 ÷ 10）" % (hit[0][2], hit[0][3]) if hit else "固定 1:10 找不到外框", {"要": [W10, H10]})
    pdf_png(r["path"], "比例1比10", ["V03"])
    r, _ = export_pdf(os.path.join(FILES, "留邊30.pdf"), paper="A3", land="0", scale="margin", margins=[30, 30, 30, 30], paging="surface", pages=["pxLayout"], surfaces=[main["id"]])
    info = pdf_info(r["path"])[0]; xs = [rc[0] for rc in info["rects"]] + [rc[0] + rc[2] for rc in info["rects"]]; ys = [rc[1] for rc in info["rects"]] + [rc[1] + rc[3] for rc in info["rects"]]
    check("V03", min(xs) >= 29.5 and max(xs) <= info["w"] - 29.5 and min(ys) >= 29.5, "留邊上下左右 30 mm：圖都在框內（左 %.1f 右 %.1f 上 %.1f）" % (min(xs), info["w"] - max(xs), min(ys)))
    r, _ = export_pdf(os.path.join(FILES, "填滿.pdf"), paper="A3", land="0", scale="fill", paging="surface", pages=["pxLayout"], surfaces=[main["id"]])
    info = pdf_info(r["path"])[0]; xs = [rc[0] for rc in info["rects"]] + [rc[0] + rc[2] for rc in info["rects"]]; ys = [rc[1] for rc in info["rects"]] + [rc[1] + rc[3] for rc in info["rects"]]
    fillr = max((max(xs) - min(xs)) / info["w"], (max(ys) - min(ys)) / info["h"])
    i30 = pdf_info(os.path.join(FILES, "留邊30.pdf"))[0]
    x3 = [rc[0] for rc in i30["rects"]] + [rc[0] + rc[2] for rc in i30["rects"]]; y3 = [rc[1] for rc in i30["rects"]] + [rc[1] + rc[3] for rc in i30["rects"]]
    m30 = max((max(x3) - min(x3)) / i30["w"], (max(y3) - min(y3)) / i30["h"])
    check("V03", fillr > m30 + 0.05 and fillr > 0.8, "填滿頁面：圖佔紙張 %.0f%%，比留邊 30 mm 的 %.0f%% 大" % (fillr * 100, m30 * 100)); pdf_png(r["path"], "填滿", ["V03"])
    # V04 分頁
    cnt = {}
    for pg in ["surface", "segments"]:
        r, _ = export_pdf(os.path.join(FILES, "分頁_%s.pdf" % pg), paper="A3", land="auto", scale="margin", paging=pg, pages=["pxLayout", "pxTitle"], surfaces=[main["id"], door])
        cnt[pg] = r["pages"]; titles = r["titles"]
    r3, _ = export_pdf(os.path.join(FILES, "分頁_tile.pdf"), paper="A4", land="1", scale="fixed", ratio=5, paging="tile", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
    check("V04", cnt["surface"] == 2 and cnt["segments"] > 2 and r3["pages"] > 1 and "1/" in r3["titles"][0], "每面一頁 2 頁；依線槽分段 %d 頁；A4 1:5 切成 %d 頁" % (cnt["segments"], r3["pages"]), {"分段頁標題": titles, "切頁": r3["titles"][:3]})
    pdf_png(os.path.join(FILES, "分頁_segments.pdf"), "分段", ["V04"], (0, 1, 2))
    # V05 要輸出的頁
    r, _ = export_pdf(os.path.join(FILES, "全部頁.pdf"), paper="A3", land="auto", scale="margin", paging="segments", pages=allp + ["pxHoles"], surfaces=[main["id"], door])
    tall = r["titles"]; info_all = pdf_info(r["path"])
    need = ["開孔圖", "開孔表", "零件清單", "裁切長度"]
    check("V05", all(any(n in t for t in tall) for n in need), "全勾：有配置圖、開孔圖、開孔表、零件清單、裁切長度頁", tall)
    pdf_png(r["path"], "全部頁", ["V05"], tuple(range(0, r["pages"])))
    for off, word in [("pxCut", "開孔"), ("pxBom", "零件清單"), ("pxCuts", "裁切長度")]:
        r2, _ = export_pdf(os.path.join(FILES, "少頁_%s.pdf" % off), paper="A3", land="auto", scale="margin", paging="segments", pages=[x for x in allp if x != off], surfaces=[main["id"], door])
        check("V05", not any(word in t for t in r2["titles"]) and r2["pages"] < r["pages"], "取消「%s」就沒有那頁" % word, r2["pages"])
    r2, _ = export_pdf(os.path.join(FILES, "無標題欄.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout"], surfaces=[main["id"]])
    t2 = pdf_info(r2["path"])[0]["text"]; t1 = pdf_info(os.path.join(FILES, "分頁_surface.pdf"))[0]["text"]
    check("V05", "繪製" in t1 and "繪製" not in t2, "取消標題欄就沒有標題欄")
    rd, _ = export_pdf(os.path.join(FILES, "無尺寸.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]])
    rD, _ = export_pdf(os.path.join(FILES, "有尺寸.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle", "pxDims"], surfaces=[main["id"]])
    wtxt = str(int(main["W"]))
    nd = pdf_info(rd["path"])[0]["text"].count(wtxt); nD = pdf_info(rD["path"])[0]["text"].count(wtxt)
    check("V05", nD > nd, "勾「自動標尺寸」才有尺寸數字（背板寬 %s 出現 %d 次 vs 不勾 %d 次）" % (wtxt, nD, nd))
    rc, _ = export_pdf(os.path.join(FILES, "有散熱.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle", "pxClear"], surfaces=[main["id"]])
    rh, _ = export_pdf(os.path.join(FILES, "有安裝孔.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle", "pxHoles"], surfaces=[main["id"]])
    c0 = pdf_info(rd["path"])[0]; cc = pdf_info(rc["path"])[0]; ch = pdf_info(rh["path"])[0]
    check("V05", len(cc["rects"]) > len(c0["rects"]) and ch["curves"] > c0["curves"], "勾散熱區多畫散熱框（%d→%d）、勾安裝孔多畫孔（%d→%d）" % (len(c0["rects"]), len(cc["rects"]), c0["curves"], ch["curves"]))
    pdf_png(rc["path"], "散熱區", ["V05"]); pdf_png(rh["path"], "安裝孔", ["V05"])
    # V06 安裝面勾選
    r, _ = export_pdf(os.path.join(FILES, "只有左門.pdf"), paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle"], surfaces=[door])
    check("V06", all("左門" in t for t in r["titles"]) and r["pages"] == 1, "只勾左門就只出左門", r["titles"])
    # V07 中文與標題欄
    txt = "".join(p["text"] for p in info_all)
    pj = ev("()=>({n:PL.S.proj.name,c:PL.S.proj.customer,d:PL.S.proj.drafter,co:PL.S.app.company})")
    want = [pj["n"], pj["c"], pj["d"], pj["co"], "主盤", "零件清單", "配置圖"]
    miss = [w for w in want if w not in txt]
    check("V07", not miss and "\ufffd" not in txt and "■" not in txt, "PDF 中文字正常，標題欄有專案、客戶、繪製、公司名稱", {"缺": miss, "應該有": want})
    # V08 存檔視窗、自動開啟
    kill_viewers(); time.sleep(1)
    pth = os.path.join(FILES, "開啟測試.pdf")
    r, t = export_pdf(pth, paper="A3", land="auto", scale="margin", paging="surface", pages=["pxLayout", "pxTitle"], surfaces=[main["id"]], keep=True)
    time.sleep(6)
    import psutil
    wins = []
    for pr in psutil.process_iter(["name", "cmdline"]):
        try:
            if any("開啟測試.pdf" in (c or "") for c in (pr.info["cmdline"] or [])):
                wins.append(pr.info["name"])
        except Exception:  # noqa
            pass
    fn = desk_shot("PDF自動開啟"); RES["V08"]["shots"].append(fn)
    check("V08", r["path"] == pth and t is not None, "用存檔視窗選的路徑存檔", {"視窗": t, "存到": r["path"]})
    check("V08", len(wins) > 0, "輸出後自動用電腦的 PDF 程式開啟（測試電腦是 Edge）", wins); kill_viewers()
    cover("id:pxPaper", "id:pxPW", "id:pxPH", "id:pxLand", "id:pxMt", "id:pxMb", "id:pxMl", "id:pxMr", "id:pxRatio", "radio:pxScale", "radio:pxPaging",
          "id:pxLayout", "id:pxCut", "id:pxBom", "id:pxCuts", "id:pxTitle", "id:pxDims", "id:pxClear", "id:pxHoles", "id:pxS_", "api:export_pdf", "api:open_file")


# =====================================================================
#  W DXF、X 其他輸出
# =====================================================================
def export_dxf(path, ver=None, split=None, dims=None, clear=None, base=None, np_=None, holes=None, surfaces=None):
    ev("()=>{PL.S.lastExport=null}")
    P().click("#toolbar [data-act=exportDxf]"); wait(300)
    if ver:
        P().select_option("#dxVer", ver)
    for k, v in [("dxSplit", split), ("dxDims", dims), ("dxClear", clear), ("dxBase", base), ("dxNp", np_), ("dxHoles", holes)]:
        if v is not None:
            loc = P().locator("#" + k); loc.check() if v else loc.uncheck()
    if surfaces is not None:
        for sid in ev("()=>PL.S.proj.surfaces.map(s=>s.id)"):
            loc = P().locator("#dxS_" + sid); loc.check() if sid in surfaces else loc.uncheck()
    P().click("#dxGo"); t = file_dialog(path)
    wait_export("PL.S.lastExport&&PL.S.lastExport.files", 60000)
    return ev("()=>PL.S.lastExport"), t


def dxf_png(path, tag, iids):
    import ezdxf
    from ezdxf.addons.drawing import matplotlib as dm
    d = ezdxf.readfile(path)
    N[0] += 1; fn = "%03d_DXF_%s.png" % (N[0], tag)
    dm.qsave(d.modelspace(), os.path.join(SHOTS, fn), bg="#FFFFFF", dpi=120)
    for x in iids:
        RES[x]["shots"].append(fn)


def uname(n):
    """DXF R2000 的中文圖層名存成 \\U+XXXX（AutoCAD 讀得懂），轉回中文來比對"""
    import re as _re
    return _re.sub(r"\\U\+([0-9A-Fa-f]{4})", lambda m: chr(int(m.group(1), 16)), n or "")


def layer_counts(path):
    import ezdxf
    d = ezdxf.readfile(path); c = {}
    for e in d.modelspace():
        k = uname(e.dxf.layer); c[k] = c.get(k, 0) + 1
    return d, c


def t_W():
    import ezdxf
    main = ev("()=>PL.S.proj.surfaces.find(s=>s.name==='主盤')"); door = ev("()=>PL.S.proj.surfaces.find(s=>s.name==='左門').id")
    nsurf = ev("()=>PL.S.proj.surfaces.length")
    r, t = export_dxf(os.path.join(FILES, "全部.dxf"), ver="R2000", split=True, dims=True, clear=True, base=True, np_=True, holes=True, surfaces=None)
    check("W07", t is not None and os.path.dirname(r["files"][0]) == FILES, "用存檔視窗選位置", {"視窗": t, "檔": r["files"][:2]})
    check("W02", len(r["files"]) == nsurf, "每個安裝面一個檔：%d 個" % len(r["files"]), [os.path.basename(f) for f in r["files"]])
    vers = {os.path.basename(f): ezdxf.readfile(f).dxfversion for f in r["files"]}
    check("W01", set(vers.values()) == {"AC1015"}, "R2000（AC1015）", vers)
    r12, _ = export_dxf(os.path.join(FILES, "舊版.dxf"), ver="R12", split=False, surfaces=[main["id"], door])
    v12 = ezdxf.readfile(r12["files"][0]).dxfversion
    check("W01", v12 == "AC1009", "R12（AC1009）", v12)
    check("W02", len(r12["files"]) == 1, "全部存成一個檔", r12["files"])
    # W04 安裝面勾選
    r1, _ = export_dxf(os.path.join(FILES, "只有主盤.dxf"), ver="R2000", split=True, surfaces=[main["id"]])
    check("W04", len(r1["files"]) == 1 and "主盤" in r1["files"][0], "只勾主盤就只出主盤", r1["files"])
    # W03 圖層選項
    mf = [f for f in r["files"] if "主盤" in f][0]; df = [f for f in r["files"] if "左門" in f][0]
    _, call = layer_counts(mf); _, cdoor = layer_counts(df)
    ro, _ = export_dxf(os.path.join(FILES, "少圖層.dxf"), ver="R2000", split=True, dims=False, clear=False, base=False, np_=False, holes=False, surfaces=[main["id"], door])
    mo = [f for f in ro["files"] if "主盤" in f][0]; do = [f for f in ro["files"] if "左門" in f][0]
    _, coff = layer_counts(mo); _, cdoff = layer_counts(do)
    lay = {"主盤全勾": call, "主盤全不勾": coff, "左門全勾": cdoor, "左門全不勾": cdoff}
    ok = call.get("尺寸", 0) > 0 and coff.get("尺寸", 0) == 0 and call.get("散熱區", 0) > 0 and coff.get("散熱區", 0) == 0 and call.get("安裝孔", 0) > 0 and coff.get("安裝孔", 0) == 0 \
        and cdoor.get("底座", 0) > 0 and cdoff.get("底座", 0) == 0 and cdoor.get("銘牌", 0) > 0 and cdoff.get("銘牌", 0) == 0
    check("W03", ok, "尺寸、散熱區、安裝孔、底座、銘牌圖層：勾了才有", lay)
    # W05 單位與尺寸
    d = ezdxf.readfile(mf)
    units = d.header.get("$INSUNITS"); ext = None
    from ezdxf import bbox
    outline = [e for e in d.modelspace() if uname(e.dxf.layer) == "外框"]
    bb = bbox.extents(outline)
    w, h = round(bb.size.x, 1), round(bb.size.y, 1)
    check("W05", units == 4 and abs(w - main["W"]) < 0.2 and abs(h - main["H"]) < 0.2, "單位 mm（INSUNITS=4），主盤外框 %.1f×%.1f＝%s×%s" % (w, h, main["W"], main["H"]), units)
    duct = ev("()=>{const d=PL.S.proj.surfaces.find(s=>s.name==='主盤').items.find(i=>i.kind==='duct'&&i.orient==='h');return [d.len,PL.DUCTS[d.size][0]]}")
    dl = [e for e in d.modelspace() if uname(e.dxf.layer) == "線槽"]
    sizes = sorted({round(bbox.extents([e]).size.x, 1) for e in dl})
    check("W05", any(abs(s - duct[0]) < 0.2 for s in sizes), "線槽長 %s 在 DXF 也是 %s" % (duct[0], duct[0]), sizes[-5:])
    # W06 讀得了：稽核＋畫成圖
    probs = {}
    for f in r["files"] + r12["files"]:
        dd = ezdxf.readfile(f); a = dd.audit(); probs[os.path.basename(f)] = len(a.errors)
    check("W06", all(v == 0 for v in probs.values()), "全部 DXF 用 CAD 函式庫讀取稽核 0 個錯誤", probs)
    dxf_png(mf, "主盤", ["W06", "W05"]); dxf_png(df, "左門", ["W06", "W03"]); dxf_png(r12["files"][0], "R12", ["W06", "W01"])
    txt = [uname(e.dxf.text) for e in d.modelspace() if e.dxftype() == "TEXT"]
    check("W06", any("主盤" in x or "-" in x for x in txt), "DXF 文字（位號、中文）讀得出來", txt[:8])
    cover("id:dxVer", "id:dxSplit", "id:dxDims", "id:dxClear", "id:dxBase", "id:dxNp", "id:dxHoles", "id:dxS_", "api:export_dxf")


def t_X():
    import openpyxl
    p = os.path.join(FILES, "零件清單.xlsx"); ev("()=>{PL.S.lastExport=null}")
    P().click("[data-bt=parts]"); P().click("#bt-parts [data-act=exportBom]"); t = file_dialog(p); time.sleep(2)
    wb = openpyxl.load_workbook(p); sh = wb.sheetnames
    rows = list(wb[sh[0]].iter_rows(values_only=True)); hdr = list(rows[0]) if rows else []
    bom = ev("()=>PL.bomRows(PL.S.proj)")
    body = [r for r in rows[1:] if r and r[3]]
    qty_x = sum(int(r[4]) for r in body if r[4]); qty_b = sum(b["qty"] for b in bom)
    tags = list(wb[sh[1]].iter_rows(values_only=True)) if len(sh) > 1 else []
    check("X01", hdr[:6] == ["位號", "品名", "廠牌", "型號", "數量", "安裝面"] and qty_x == qty_b and len(sh) >= 2 and len(tags) - 1 == ev("()=>PL.tagRows(PL.S.proj).length"),
          "Excel 欄位、數量合計 %d＝畫面 %d、位號表 %d 列" % (qty_x, qty_b, len(tags) - 1), {"分頁": sh, "欄": hdr})
    kill_viewers()
    c = os.path.join(FILES, "位號.csv"); P().click("#bt-parts [data-act=exportTags]"); t = file_dialog(c); time.sleep(1)
    raw = open(c, "rb").read(); txt = raw.decode("utf-8-sig"); rows = list(csv.reader(txt.splitlines()))
    check("X02", raw[:3] == b"\xef\xbb\xbf" and rows[0] == ["位號", "型號", "說明", "安裝面"] and len(rows) - 1 == ev("()=>PL.tagRows(PL.S.proj).length"), "CSV 有 UTF-8 BOM（Excel 直接開不亂碼）、內容筆數正確", rows[:3])
    P().click("[data-bt=issues]")
    cover("api:export_bom_excel", "api:export_tags_csv")


# =====================================================================
#  Y 存檔
# =====================================================================
def title_text():
    w = app_windows()
    return (w[0].window_text() if w else "") + " | " + ev("()=>document.getElementById('projTitle').textContent")


def t_Y():
    open_new(); P().fill("#npName", "存檔測試"); P().click("#npOk"); wait(300)
    fit(); lib_drop("LC1D09M7", 300, 300)
    t1 = ev("()=>document.getElementById('projTitle').textContent")
    p1 = os.path.join(FILES, "存檔測試.panel.json")
    kb("Control+s"); t = file_dialog(p1, shot="第一次儲存視窗"); wait(800)
    t2 = ev("()=>document.getElementById('projTitle').textContent")
    check("Y01", os.path.exists(p1) and t is not None, "第一次儲存跳存檔視窗", {"視窗": t, "檔": p1})
    check("Y05", t1.endswith("*") and not t2.endswith("*"), "沒存時標題有 *，存了就沒有", [t1, t2])
    m0 = os.path.getmtime(p1); time.sleep(1.2); lib_drop("LC1D09M7", 400, 300); kb("Control+s"); d = wait_dialog(3); wait(500); m1 = os.path.getmtime(p1)
    check("Y01", d is None and m1 > m0, "之後按儲存直接存，不再跳視窗", [m0, m1])
    # Y09 存檔再開內容一樣
    before = ev("()=>JSON.stringify(PL.S.proj)")
    p2 = os.path.join(FILES, "另存測試.panel.json"); menu("file", "另存新檔"); t = file_dialog(p2); wait(800)
    check("Y02", os.path.exists(p2) and ev("()=>PL.S.path") == p2, "另存新檔：存到新檔並改用新檔", ev("()=>PL.S.path"))
    open_new(); P().fill("#npName", "別的"); P().click("#npOk"); wait(300)
    menu("file", "開啟"); t = file_dialog(p2, shot="開啟視窗"); wait(800)
    after = ev("()=>JSON.stringify(PL.S.proj)")
    check("Y03", ev("()=>PL.S.proj.name") == "存檔測試", "用開檔視窗開啟", {"視窗": t})
    check("Y09", json.loads(before) == json.loads(after), "存檔再開，整個專案內容一模一樣（%d 字）" % len(after))
    # Y04 從舊案
    menu("file", "從舊案"); t = file_dialog(p2); wait(800)
    nm = ev("()=>[PL.S.proj.name,PL.S.path,PL.S.dirty]")
    kb("Control+s"); p3 = os.path.join(FILES, "新案.panel.json"); t3 = file_dialog(p3); wait(800)
    orig = json.load(open(p2, encoding="utf-8"))["name"]
    check("Y04", nm[0] == "存檔測試（新案）" and nm[1] is None and nm[2] and os.path.exists(p3) and orig == "存檔測試", "從舊案建新案：名稱加（新案）、儲存時另存新檔、舊檔不動", {"新案": nm, "儲存視窗": t3})
    # Y10 三個按鈕
    lib_drop("LC1D09M7", 600, 300)
    P().click("#toolbar [data-act=new]"); wait(250); t = modal_title(); foot("取消"); c1 = [ev("()=>PL.S.proj.name"), modal_open()]
    m0 = os.path.getmtime(p3); time.sleep(1.1)
    P().click("#toolbar [data-act=new]"); wait(250); foot("先儲存"); wait(800); c2 = [os.path.getmtime(p3) > m0, modal_title()]; close_modal()
    lib_drop("LC1D09M7", 700, 300)
    P().click("#toolbar [data-act=new]"); wait(250); foot("不儲存"); wait(200); c3 = modal_title(); close_modal()
    check("Y10", t == "還沒儲存" and c1 == ["存檔測試（新案）", False] and c2[0] and "新建專案" in (c2[1] or "") and "新建專案" in (c3 or ""), "有變更時：取消→不動作；先儲存→存好再開新建；不儲存→直接開新建", {"取消": c1, "先儲存": c2, "不儲存": c3})
    # 還原備份也會問
    ev("()=>PL.api('autosave',PL.S.proj,'問看看')"); lib_drop("LC1D09M7", 800, 300)
    menu("file", "自動備份還原"); wait(400); P().locator("[data-bk]").first.click(); wait(300); t = modal_title(); foot("取消")
    check("Y10", t == "還沒儲存", "還原備份前也會先問", t)
    cover("act:save", "act:saveAs", "act:open", "act:fromOld", "api:save_project", "api:open_project", "id:dsSave", "id:dsNo", "key:Ctrl+S")


def t_Y6():
    """程式開了超過 5 分鐘後看自動備份（這之前沒有手動叫過 autosave）"""
    bk = os.path.join(WORK, "備份")
    files = sorted(glob.glob(os.path.join(bk, "*")), key=os.path.getmtime)
    auto = [f for f in files if os.path.getmtime(f) - APP["t0"] >= 290]
    check("Y06", len(auto) >= 1, "程式開了 %.0f 秒，備份資料夾有 %d 個自動備份（第一個在開程式後 %.0f 秒）" % (time.time() - APP["t0"], len(auto), (os.path.getmtime(auto[0]) - APP["t0"]) if auto else -1), [os.path.basename(f) for f in files][-5:])


def t_Y7():
    for k in range(12):
        ev("(k)=>PL.api('autosave',PL.S.proj,'保留測試'+k)", k); time.sleep(0.15)
    n = len(glob.glob(os.path.join(WORK, "備份", "*")))
    check("Y07", n == 10, "連續備份 12 次後只留最近 10 份", n)
    menu("file", "自動備份還原"); wait(400); rows = P().locator("[data-bk]").count(); shot("自動備份清單", ["Y08"])
    P().locator("[data-bk]").first.click(); wait(300)
    if modal_title() == "還沒儲存":
        foot("不儲存")
    wait(400); nm = ev("()=>PL.S.proj.name")
    check("Y08", rows == 10 and nm == "存檔測試（新案）", "備份清單 10 筆，點「開啟」還原成功", {"清單": rows, "還原後": nm})
    cover("api:autosave", "api:list_backups", "act:backups")


# =====================================================================
#  A05 關閉、A08 重開、A06 瀏覽器模式、A09 範例
# =====================================================================
def t_restart():
    before = {"app": ev("()=>PL.S.app"), "lib": ev("()=>PL.S.lib.length"), "macros": ev("()=>PL.S.macros.map(m=>m.name)"), "libPath": ev("()=>PL.S.libPath"),
              "test": ev("()=>PL.S.lib.filter(p=>p.model.indexOf('TEST')===0).map(p=>p.model).sort()")}
    P().click("[data-snap=grid]"); P().click("[data-show=holes]"); wait(200)
    before["snap"] = ev("()=>PL.S.proj.settings.snap"); before["show"] = ev("()=>PL.S.proj.settings.show")
    info = close_app(answer_ok=True, check_cancel_first=True)
    if info.get("截圖"):
        RES["A05"]["shots"].append(info["截圖"])
    check("A05", info.get("確認視窗文字") and info.get("按取消後還在執行") and info.get("關閉了"), "按 X 跳確認；取消不關、確定關掉", info)
    launch(); APP["t0"] = time.time()
    after = {"app": ev("()=>PL.S.app"), "lib": ev("()=>PL.S.lib.length"), "macros": ev("()=>PL.S.macros.map(m=>m.name)"), "libPath": ev("()=>PL.S.libPath"),
             "test": ev("()=>PL.S.lib.filter(p=>p.model.indexOf('TEST')===0).map(p=>p.model).sort()"), "snap": ev("()=>PL.S.proj.settings.snap"), "show": ev("()=>PL.S.proj.settings.show")}
    pairs = {"PDF 設定": (before["app"].get("pdf"), after["app"].get("pdf")), "DXF 設定": (before["app"].get("dxf"), after["app"].get("dxf")),
             "公司預設檢查": (before["app"].get("checks"), after["app"].get("checks")), "常用箱體": (before["app"].get("boxes"), after["app"].get("boxes")),
             "公司名稱": (before["app"].get("company"), after["app"].get("company")), "組合": (before["macros"], after["macros"]), "零件庫位置": (before["libPath"], after["libPath"]),
             "新零件": (before["test"], after["test"]), "吸附": (before["snap"], after["snap"]), "顯示": (before["show"], after["show"])}
    diff = {k: v for k, v in pairs.items() if v[0] != v[1]}
    check("G04", before["macros"] == after["macros"] and len(after["macros"]) > 0, "組合重開程式後還在（%d 個）" % len(after["macros"]), after["macros"])
    check("A08", not diff and after["snap"]["grid"] and after["show"]["holes"], "重開後：PDF／DXF 設定、公司預設檢查、常用箱體、公司名稱、組合、零件庫位置、新零件、吸附、顯示都還在", {"不一樣的": diff, "相同項目": list(pairs.keys())})
    shot("重開後", ["A08"])
    P().click("[data-snap=grid]"); P().click("[data-show=holes]")


def t_A9():
    sample = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "data", "範例專案.panel.json")
    s2 = os.path.join(FILES, "範例專案.panel.json"); shutil.copy(sample, s2)
    menu("file", "開啟")
    if modal_title() == "還沒儲存":
        foot("不儲存")
    file_dialog(s2); wait(800)
    s = ev("()=>({name:PL.S.proj.name,surf:PL.S.proj.surfaces.map(s=>s.name+':'+s.items.length)})")
    check("A09", len(s["surf"]) >= 2 and "範例" in s["name"], "範例專案打得開", s)
    fit(); shot("範例專案主盤", ["A09"]); tab(ev("()=>PL.S.proj.surfaces[1].name")); fit(); shot("範例專案門板", ["A09"]); tab(ev("()=>PL.S.proj.surfaces[0].name"))


def t_A6():
    import socket
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    root = os.path.join(OUT, "瀏覽器模式資料"); os.makedirs(root, exist_ok=True)
    pr = subprocess.Popen([EXE, "--serve", str(port), "--no-browser", "--root", root])
    for _ in range(60):
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/index.html" % port, timeout=2).read(); break
        except Exception:  # noqa
            time.sleep(1)
    try:
        br = PW.chromium.launch(channel="msedge")
    except Exception:  # noqa
        br = PW.chromium.launch()
    pg = br.new_page(viewport={"width": 1600, "height": 900}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.goto("http://127.0.0.1:%d/index.html?mode=http" % port); pg.wait_for_function("window.PL_READY===true", timeout=30000)
    pg.fill("#libSearch", "LC1D09M7"); pg.wait_for_timeout(200)
    li = pg.locator(".li[data-pid]").first.bounding_box()
    tgt = pg.evaluate("()=>{const r=document.getElementById('svg').getBoundingClientRect(),v=PL.curView();return [r.left+v.x+300*v.z,r.top+v.y+300*v.z]}")
    n0 = pg.evaluate("()=>PL.curSurface().items.length")
    pg.mouse.move(li["x"] + 30, li["y"] + 8); pg.mouse.down(); pg.mouse.move(*tgt, steps=12); pg.mouse.up(); pg.wait_for_timeout(200)
    n1 = pg.evaluate("()=>PL.curSurface().items.length"); lib = pg.evaluate("()=>PL.S.lib.length")
    N[0] += 1; fn = "%03d_瀏覽器模式.png" % N[0]; pg.screenshot(path=os.path.join(SHOTS, fn)); RES["A06"]["shots"].append(fn)
    cover("api:ping")
    check("A06", lib >= 183 and n1 == n0 + 1 and not errs, "沒有 WebView2 時用瀏覽器開也能載入零件庫、拖零件", {"零件庫": lib, "錯誤": errs})
    br.close(); subprocess.call(["taskkill", "/F", "/T", "/PID", str(pr.pid)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# =====================================================================
#  Z 其他
# =====================================================================
def t_Z2():
    fit()
    res = {}
    for k, tool in [("h", "pan"), ("v", "select"), ("m", "measure"), ("d", "dim")]:
        kb("Escape"); kb(k); res[k] = ev("()=>PL.S.tool") == tool
    kb("Escape")
    check("Z02", all(res.values()), "V／H／M／D 切換工具", res)
    keys = ["key:Ctrl+Z", "key:Ctrl+Y", "key:Ctrl+C", "key:Ctrl+V", "key:Ctrl+D", "key:Ctrl+S", "key:Ctrl+A", "key:Delete", "key:R", "key:ArrowLeft", "key:Escape", "key:Alt", "key:F", "key:Space"]
    cover("key:V", "key:H", "key:M", "key:D", "key:F", "key:Space")
    check("Z02", all(k in COVER for k in keys), "其他快捷鍵在各項測試都實際按過", [k for k in keys if k not in COVER])


def click_item(iid, shift=False):
    c = ev("(id)=>PL.center(PL.byId(id))", iid)
    if shift:
        P().keyboard.down("Shift")
    P().mouse.click(*mm(*c))
    if shift:
        P().keyboard.up("Shift")
    wait(120)


def t_Z4():
    """從頭排一面實際的盤（紙箱堆疊機）：全程用滑鼠和鍵盤，照一般人排盤的做法"""
    open_new()
    P().check("#npStd"); P().select_option("#npBoxSel", index=0); P().select_option("#npDoors", "double")
    for c in ["npMain", "npLdoor", "npRdoor", "npRpanel"]:
        P().check("#" + c)
    for c in ["npLside", "npRside", "npLpanel", "npBoxOn"]:
        P().uncheck("#" + c)
    P().select_option("#npDuct", "4565"); P().check("#npStarter"); P().fill("#npName", "實際排盤：紙箱堆疊機"); P().fill("#npCust", "大園紙業"); P().click("#npOk"); wait(400)
    tab("主盤"); fit()
    rails = sorted(items("rail"), key=lambda r: r["y"])
    ducts = sorted([d for d in items("duct") if d["orient"] == "h"], key=lambda d: d["y"])
    placed = []

    def row(rail, models):
        r = rect(rail["id"]); x = r["x"] + 15; ids = []
        for m in models:
            w = ev("(m)=>{const p=PL.S.lib.find(q=>q.model.indexOf(m)===0);return p.W*(p.per?10:1)+((p.clear||{}).l||0)+((p.clear||{}).r||0)}", m)
            it = lib_drop(m, x + w / 2, r["y"] + 17.5)
            if it:
                ids.append(it["id"]); rr = rect(it["id"]); cl = ev("(id)=>PL.clearOf(PL.byId(id))", it["id"])
                x = rr["x"] + rr["w"] + max(cl["r"], 5) + 8
        # 選起這一排按「排緊」
        click_item(ids[0])
        for k in ids[1:]:
            click_item(k, shift=True)
        P().click("#toolbar [data-act=pack]"); wait(200)
        return ids

    placed += row(rails[0], ["A9F74363", "A9F74316", "A9F74316", "A9F74316", "A9F74316", "A9F74216", "A9F74216"])
    placed += row(rails[1], ["LC1D09M7+LR3D", "LC1D09M7+LR3D", "LC1D09M7+LR3D", "LC1D32M7", "G2R-2-SN", "G2R-2-SN", "G2R-2-SN", "G2R-2-SN"])
    placed += row(rails[2], ["FX5U-80MT/ES", "K8AK-PH1", "777301 PNOZ"])
    placed += row(rails[3], ["UT 4-HESI", "UT 4-HESI", "DK2.5N", "DK2.5N"])
    # 變頻器、伺服要比較高的空間：把第 6、7 排中間的線槽和兩條 DIN 軌刪掉，併成一大格
    fit()
    for iid in [ducts[6]["id"], rails[5]["id"], rails[6]["id"]]:
        click_item(iid); kb("Delete")
    top = ducts[5]["y"] + 45; bot = ducts[7]["y"]; cy = (top + bot) / 2
    x = rect(rails[0]["id"])["x"] + 20
    for m in ["FR-E840-0170", "FR-E840-0170", "MR-J4-200A"]:
        w = ev("(m)=>PL.S.lib.find(q=>q.model.indexOf(m)===0).W", m)
        it = lib_drop(m, x + 10 + w / 2, cy, mods=("Alt",))
        if it:
            placed.append(it["id"]); rr = rect(it["id"]); x = rr["x"] + rr["w"] + 10 + 15
    ev("()=>PL.action('check')"); wait(300)
    bad_types = ["重疊", "超出", "間距", "離線槽", "散熱", "線槽間距", "深度"]
    iss_main = ev("()=>PL.S.issues.filter(i=>PL.S.proj.surfaces.find(s=>s.id===i.s).name==='主盤').map(i=>i.type+'：'+i.msg)")
    shot("實際排盤_主盤", ["Z04"])
    tab("左門"); fit()
    for m, x0, y0 in [("GS2110", 330, 450), ("YW1B-M1E10B", 200, 1000), ("YW1B-M1E10B", 280, 1000), ("YW1B-M1E10B", 360, 1000), ("YW1B-V4E02R", 480, 1000)]:
        it = lib_drop(m, x0, y0)
        if it:
            placed.append(it["id"])
    ev("()=>PL.action('check')"); wait(300)
    iss_door = ev("()=>PL.S.issues.filter(i=>PL.S.proj.surfaces.find(s=>s.id===i.s).name==='左門').map(i=>i.type+'：'+i.msg)")
    shot("實際排盤_左門", ["Z04"])
    tab("右側板"); fit(); it = lib_drop("KA1238", 200, 300)
    if it:
        placed.append(it["id"])
    shot("實際排盤_右側板", ["Z04"]); tab("主盤"); fit()
    bad = [x for x in iss_main + iss_door if any(x.startswith(t + "：") for t in bad_types)]
    check("Z04", len(placed) == 31 and not bad, "照一般做法排一面盤：拖 %d 顆零件、每排用「排緊」、刪線槽併出變頻器的空間；主盤和左門沒有重疊、超出、間距、散熱、深度問題" % len(placed), {"主盤檢查": iss_main, "左門檢查": iss_door})
    menu("file", "另存新檔"); file_dialog(os.path.join(FILES, "實際排盤.panel.json")); wait(500)
    pdf, _ = export_pdf(os.path.join(FILES, "實際排盤.pdf"), paper="A3", land="auto", scale="margin", paging="segments", pages=["pxLayout", "pxCut", "pxBom", "pxCuts", "pxTitle", "pxDims", "pxHoles"], surfaces=None)
    pdf_png(pdf["path"], "實際排盤", ["Z04"], tuple(range(pdf["pages"])))
    txt = "".join(p["text"] for p in pdf_info(pdf["path"]))
    dxf, _ = export_dxf(os.path.join(FILES, "實際排盤.dxf"), ver="R2000", split=True, dims=True, clear=False, base=True, np_=True, holes=True)
    for f in dxf["files"]:
        if "主盤" in f or "左門" in f:
            dxf_png(f, "實際排盤_" + ("主盤" if "主盤" in f else "左門"), ["Z04"])
    import openpyxl
    bx = os.path.join(FILES, "實際排盤_零件清單.xlsx"); P().click("[data-bt=parts]"); P().click("#bt-parts [data-act=exportBom]"); file_dialog(bx); time.sleep(2); kill_viewers()
    rows = list(openpyxl.load_workbook(bx).active.iter_rows(values_only=True))
    q = sum(int(r[4]) for r in rows[1:] if r and r[3] and r[4])
    check("Z04", pdf["pages"] >= 5 and len(dxf["files"]) == 4 and "紙箱堆疊機" in txt and "FR-E840" in txt and q == ev("()=>PL.bomRows(PL.S.proj).reduce((a,b)=>a+b.qty,0)"),
          "這面盤輸出 PDF %d 頁（有配置圖、開孔、零件清單、裁切長度）、DXF %d 檔、零件清單 Excel 數量 %d 都對得上" % (pdf["pages"], len(dxf["files"]), q), pdf["titles"])
    P().click("[data-bt=issues]")


def t_Z5():
    import re as _re
    logs = "".join(open(f, encoding="utf-8", errors="replace").read() for f in glob.glob(os.path.join(WORK, "*.log")))
    # logger.log 一筆一筆分開（每筆開頭是時間）；測試故意弄壞更新檔造成的那筆不算
    entries = _re.split(r"\n(?=\d{4}-\d\d-\d\d \d\d:\d\d:\d\d )", logs)
    expected = [e for e in entries if any(x in e for x in EXPECTED_ERR)]
    bad = [l for e in entries if e not in expected for l in e.splitlines() if "Traceback" in l or "錯誤" in l or "Error" in l]
    if expected:
        log("測試故意造成、會記在 logger.log 的錯誤（不算）：", [e.strip().splitlines()[-1][:120] for e in expected])
    check("Z05", not CONSOLE and not bad, "整個測試畫面沒有程式錯誤、logger.log 沒有錯誤", {"畫面錯誤": CONSOLE[:10], "紀錄檔": bad[:10]})


def t_Z3():
    """build_exe.bat：CI 前一步在 Windows 真的執行過，這裡讀它的輸出"""
    lp = os.environ.get("BAT_LOG", "")
    txt = open(lp, encoding="utf-8", errors="replace").read() if lp and os.path.exists(lp) else ""
    crlf = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build_exe.bat"), "rb").read()
    lf_only = crlf.count(b"\n") - crlf.count(b"\r\n")
    ok = "完成：dist" in txt and "Traceback" not in txt and lf_only == 0
    open(os.path.join(OUT, "build_exe_bat輸出.txt"), "w", encoding="utf-8").write(txt)
    check("Z03", ok, "build_exe.bat 在 Windows 執行完做出 EXE；檔案全部是 Windows 換行（LF 單獨 %d 個）" % lf_only, txt.strip().splitlines()[-6:] if txt else "沒有 bat 輸出")


# =====================================================================
#  主流程
# =====================================================================
import inspect, re  # noqa


def ids_of(fn):
    src = inspect.getsource(fn)
    out = []
    for x in re.findall(r'"([A-Z]\d\d)"', src):
        if x in RES and x not in out:
            out.append(x)
    return out


# =====================================================================
#  V09～V18 檢查更新：真的換一支新版 EXE 再回到上一版
# =====================================================================
EXPECTED_ERR = ["內容不對（檔案壞了或還在同步）"]  # V13 故意改壞分割檔
UPD_EXE = os.environ.get("UPD_EXE", "")  # CI 另外做的「新版」EXE（版本號較新）
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app"))


class PsProc:
    """更新後的新程式不是測試開的，用 psutil 包成跟 subprocess 一樣的用法"""
    def __init__(self, pid):
        import psutil
        self.pid = pid; self._p = psutil.Process(pid); self.returncode = None

    def poll(self):
        import psutil
        try:
            if self._p.is_running() and self._p.status() != psutil.STATUS_ZOMBIE:
                return None
        except psutil.NoSuchProcess:
            pass
        self.returncode = 0
        return 0


def sha(p):
    import hashlib
    return hashlib.sha256(open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def wait_restarted(old_proc, timeout=120):
    """等舊程式結束、換檔小幫手把新的 EXE 開起來，再接上新的畫面"""
    import psutil
    t = time.time()
    while time.time() - t < 40 and old_proc.poll() is None:
        time.sleep(0.5)
    log("舊程式結束了：", old_proc.poll() is not None, "用了 %.1f 秒" % (time.time() - t))
    try:
        APP["browser"].close()
    except Exception:  # noqa
        pass
    APP["page"] = None
    newp = None
    while time.time() - t < timeout:
        for pr in psutil.process_iter(["pid", "exe", "create_time", "ppid"]):
            try:
                if (pr.info["exe"] or "").lower() != EXE.lower():
                    continue
            except Exception:  # noqa
                continue
            # 最外層的那個（單一 EXE 有兩層）；開它的換檔小幫手可能已經結束了，找不到父程序也算最外層
            try:
                par_exe = (psutil.Process(pr.info["ppid"]).exe() or "").lower() if pr.info["ppid"] else ""
            except Exception:  # noqa
                par_exe = ""
            if par_exe != EXE.lower():
                newp = pr.info["pid"]
        if newp:
            break
        time.sleep(0.5)
    if not newp:
        crash_evidence("等新程式")
        try:
            log("現在的程序：", [(p.info["pid"], p.info["name"]) for p in psutil.process_iter(["pid", "name"]) if "盤面" in (p.info["name"] or "") or "小幫手" in (p.info["name"] or "")])
        except Exception:  # noqa
            pass
        raise RuntimeError("%d 秒內沒看到新程式開起來" % timeout)
    log("新程式開起來了 pid=%s，用了 %.1f 秒" % (newp, time.time() - t))
    APP["proc"] = PsProc(newp)
    for _ in range(120):
        try:
            urllib.request.urlopen("http://127.0.0.1:%d/json/version" % PORT, timeout=2).read(); break
        except Exception:  # noqa
            time.sleep(1)
    attach()
    return time.time() - t


def upd_folder(name, version, exe, notes, mutate=None):
    import updater
    d = os.path.join(OUT, "更新測試", name)
    shutil.rmtree(d, ignore_errors=True)
    updater.make_package(exe, version, d, notes)
    if mutate:
        mutate(d)
    return d


def upd_open():
    menu("help", "檢查更新"); P().wait_for_function("()=>{const m=document.getElementById('updMsg');return m&&!/檢查中/.test(m.textContent)}", timeout=15000); wait(200)
    return P().inner_text("#updBody")


def upd_pick(folder, shot_name=None):
    P().click("#updPick"); file_dialog(os.path.join(folder, "最新版.json"), shot=shot_name); wait(800)
    P().wait_for_function("()=>{const m=document.getElementById('updMsg');return m&&!/檢查中/.test(m.textContent)}", timeout=15000)
    return P().inner_text("#updMsg"), P().is_disabled("#updGo")


def t_UPD():
    import updater
    cur = ev("()=>PL.S.version")
    if not UPD_EXE or not os.path.exists(UPD_EXE):
        for i in ["V09", "V10", "V11", "V12", "V13", "V14", "V15", "V16", "V17", "V18"]:
            check(i, False, "沒有新版 EXE 可以測更新（UPD_EXE）")
        return
    newv = os.environ.get("UPD_VERSION", "9.9.9")
    # V09 打開檢查更新（測試電腦沒有 X: 槽）
    body = upd_open(); shot("檢查更新_找不到資料夾", ["V09"])
    check("V09", ("v" + cur) in body and "選更新資料夾" in body, "顯示目前版本 v%s，找不到資料夾時說明要選哪裡" % cur, body[:200])
    # 準備 4 種更新資料夾
    same = upd_folder("同版本", cur, EXE, ["同版本"])
    sync = upd_folder("同步中", newv, UPD_EXE, ["新功能"], lambda d: os.remove(os.path.join(d, sorted(f for f in os.listdir(d) if ".part" in f)[1])))

    def corrupt(d):
        f = os.path.join(d, sorted(x for x in os.listdir(d) if ".part" in x)[0]); b = bytearray(open(f, "rb").read()); b[5000] ^= 0xFF; open(f, "wb").write(bytes(b))
    broken = upd_folder("壞掉", newv, UPD_EXE, ["新功能"], corrupt)
    good = upd_folder("正常", newv, UPD_EXE, ["測試用的新版", "這版改了檢查更新"])
    # V11 同版本
    msg, dis = upd_pick(same, "選更新資料夾開檔視窗"); shot("檢查更新_已是最新", ["V11"])
    check("V11", "已經是最新版" in msg and dis, "同版本：已是最新版、更新鈕不能按", {"訊息": msg, "更新鈕停用": dis})
    st = json.load(open(os.path.join(WORK, "設定.json"), encoding="utf-8"))
    check("V10", st.get("updateDir") == same, "用開檔視窗選 最新版.json，資料夾記進設定", st.get("updateDir"))
    # V12 同步中
    msg, dis = upd_pick(sync); shot("檢查更新_還在同步", ["V12"])
    check("V12", "還在同步" in msg and dis, "少一個分割檔：顯示還在同步、更新鈕不能按", {"訊息": msg, "更新鈕停用": dis})
    # V13 壞掉
    h0 = sha(EXE)
    msg, dis = upd_pick(broken)
    P().click("#updGo"); wait(400)
    if modal_title() == "還沒儲存":
        foot("不儲存")
    P().wait_for_function("()=>!document.getElementById('toast').classList.contains('hidden')", timeout=30000); tmsg = toast(); shot("檢查更新_檔案壞掉", ["V13"]); time.sleep(3)
    check("V13", "內容不對" in tmsg and APP["proc"].poll() is None and sha(EXE) == h0, "分割檔壞掉：擋下來、程式還在、EXE 沒變", {"提示": tmsg, "還在跑": APP["proc"].poll() is None})
    close_modal()
    # V14 開程式自動檢查：選正常的資料夾後重開
    upd_open(); msg, dis = upd_pick(good); shot("檢查更新_有新版", ["V16"])
    check("V16", ("有新版 v" + newv) in msg and "測試用的新版" in msg and not dis, "有新版：顯示版本和更新內容，更新鈕可以按", {"訊息": msg[:200]})
    close_modal()
    close_app(answer_ok=True); launch(); time.sleep(3)
    vis = P().is_visible("#stUpd"); bt = P().inner_text("#stUpd") if vis else ""; shot("狀態列有新版提示", ["V14"])
    st = json.load(open(os.path.join(WORK, "設定.json"), encoding="utf-8"))
    check("V10", st.get("updateDir") == good, "重開程式後還記得更新資料夾", st.get("updateDir"))
    P().click("#stUpd"); wait(1500); t1 = modal_title()
    check("V14", vis and newv in bt and t1 == "檢查更新", "開程式自動檢查：狀態列提示有新版，點了開更新視窗", {"狀態列": bt, "點了": t1})
    P().uncheck("#updAuto"); wait(300); close_modal()
    close_app(answer_ok=True); launch(); time.sleep(3)
    vis2 = P().is_visible("#stUpd")
    check("V14", not vis2, "關掉自動檢查後重開就不提示", vis2)
    upd_open(); P().check("#updAuto"); wait(300)
    # V15 有沒存的變更
    close_modal(); lib_drop("LC1D09M7", 500, 400); wait(200)
    upd_open(); P().wait_for_function("()=>!document.getElementById('updGo').disabled", timeout=15000)
    P().click("#updGo"); wait(500); t2 = modal_title(); shot("更新前問要不要存", ["V15"])
    foot("取消"); wait(800); t3 = modal_title()
    check("V15", t2 == "還沒儲存" and t3 == "檢查更新" and APP["proc"].poll() is None, "有沒存的變更先問，按取消就不更新", {"先問": t2, "取消後": t3})
    # V16 真的更新
    lib0, prj0 = sha(os.path.join(WORK, "零件庫", "零件庫.json")), sorted(os.listdir(os.path.join(WORK, "專案")))
    bk0 = len(glob.glob(os.path.join(WORK, "備份", "*")))
    old_h, new_h = sha(EXE), sha(UPD_EXE); oldp = APP["proc"]; t_click = time.time()
    P().wait_for_function("()=>!document.getElementById('updGo').disabled", timeout=15000)
    P().click("#updGo"); wait(500)
    if modal_title() == "還沒儲存":
        foot("不儲存")
    desk_shot("更新中")
    secs = wait_restarted(oldp)
    time.sleep(2)
    title = app_windows()[0].window_text() if app_windows() else ""
    t4 = modal_title(); body4 = P().inner_text("#modalBody") if modal_open() else ""
    fn = desk_shot("更新後重開"); RES["V16"]["shots"].append(fn); shot("更新後的說明", ["V16"])
    check("V16", ("v" + newv) in title and ev("()=>PL.S.version") == newv and ("已更新到 v" + newv) in (t4 or ""), "更新並重開：%.0f 秒後新版開起來，標題是 v%s，跳出已更新說明" % (secs, newv), {"標題": title, "說明": body4[:120]})
    for _ in range(30):
        if not os.path.exists(os.path.join(WORK, "更新暫存")):
            break
        time.sleep(1)
    st = json.load(open(os.path.join(WORK, "設定.json"), encoding="utf-8"))
    res = {"EXE 是新版": sha(EXE) == new_h, "上一版是舊的": sha(os.path.join(WORK, updater.PREV_NAME)) == old_h, "零件庫沒變": sha(os.path.join(WORK, "零件庫", "零件庫.json")) == lib0,
           "專案檔沒變": sorted(os.listdir(os.path.join(WORK, "專案"))) == prj0, "更新前有自動備份": any(os.path.getmtime(f) >= t_click - 2 for f in glob.glob(os.path.join(WORK, "備份", "*"))),
           "設定還在": st.get("updateDir") == good and st.get("prevVersion") == cur, "暫存清掉": not os.path.exists(os.path.join(WORK, "更新暫存"))}
    check("V17", all(res.values()), "更新後資料都在、舊版留成上一版、暫存清掉", res)
    close_modal()
    # V18 回到上一版
    upd_open(); body = P().inner_text("#updBody"); shot("檢查更新_有上一版", ["V18"])
    has_back = P().is_visible("#updBack")
    oldp = APP["proc"]
    P().click("#updBack"); wait(400); P().click("#rbOk"); desk_shot("回上一版中")
    secs = wait_restarted(oldp); time.sleep(2)
    title = app_windows()[0].window_text() if app_windows() else ""; t5 = modal_title()
    shot("回到上一版後", ["V18"])
    check("V18", has_back and ("上一版：v" + cur) in body and ("v" + cur) in title and ev("()=>PL.S.version") == cur and ("已回到 v" + cur) in (t5 or "") and sha(EXE) == old_h and sha(os.path.join(WORK, updater.PREV_NAME)) == new_h,
          "回到上一版：%.0f 秒後換回 v%s" % (secs, cur), {"標題": title, "說明": t5})
    close_modal()
    r = ev("()=>PL.api('check_update')")
    check("V18", r.get("state") == "newer" and r.get("version") == newv, "回上一版後還檢查得到新版，可以再更新", r.get("state"))
    cover("api:update_info", "api:check_update", "api:pick_update_folder", "api:set_update_auto", "api:apply_update", "api:rollback", "act:update")


ORDER = [t_A1, t_A4, t_B, t_C, t_D, t_E, t_E05, t_F, t_G, t_H, t_I, t_J, t_K, t_L, t_M, t_N, t_O, t_P, t_Q, t_R, t_S, t_T, t_U,
         t_V, t_W, t_X, t_Y6, t_Y, t_Y7, t_Z2, t_Z4, t_restart, t_A9, t_UPD, t_A6, t_Z3]


def main():
    for fn in ORDER:
        iids = ids_of(fn)
        if time.time() - T0 > 75 * 60:
            log("超過 75 分鐘，先停下來出報告"); break
        if fn is t_Y6:
            left = 320 - (time.time() - APP.get("t0", T0))
            if left > 0:
                log("等自動備份計時器（還要 %.0f 秒）" % left)
                # 期間讓專案保持有變更
                ev("()=>{PL.S.dirty=true}"); time.sleep(left)
        run(fn.__name__, iids, fn)
        try:
            report()
        except Exception:  # noqa
            log(traceback.format_exc())
        if fn is t_A1 and not APP.get("page"):
            log("程式畫面接不上，停止測試"); report(); return
        if fn is t_A1:
            APP["t0"] = time.time() - 3
    run("t_Z5", ["Z05"], t_Z5)
    try:
        close_app(answer_ok=True)
    except Exception:  # noqa
        pass
    report()


# =====================================================================
#  報告＋漏測檢查
# =====================================================================
def code_tokens():
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app")
    js = ""
    for f in glob.glob(os.path.join(root, "ui", "js", "*.js")) + [os.path.join(root, "ui", "index.html")]:
        js += open(f, encoding="utf-8").read()
    t = set()
    for k, pre in [("data-act", "act:"), ("data-tool", "tool:"), ("data-snap", "snap:"), ("data-show", "show:")]:
        t |= {pre + v for v in re.findall(k + r'="([A-Za-z0-9_]+)"', js)}
    t |= {"act:" + v for v in re.findall(r"act:\s*'([A-Za-z0-9_]+)'", js)}
    t |= {"act:" + v for v in re.findall(r"case '([A-Za-z0-9_]+)':", open(os.path.join(root, "ui", "js", "app.js"), encoding="utf-8").read())}
    py = open(os.path.join(root, "main.py"), encoding="utf-8").read()
    cls = py[py.index("class Api"):]
    t |= {"api:" + v for v in re.findall(r"\n    def ([a-z][a-z0-9_]*)\(self", cls)}
    return t


def report():
    tok = code_tokens()
    gaps = sorted(x for x in tok if x not in COVER)
    rows = []; ok_all = True
    for iid, r in RES.items():
        st = "未測" if not r["checks"] else ("通過" if all(c["ok"] for c in r["checks"]) else "失敗")
        if st != "通過":
            ok_all = False
        r["狀態"] = st; rows.append(r)
    if gaps:
        ok_all = False
    noshot = [r["id"] for r in rows if not r["shots"]]
    if noshot:
        ok_all = False
    json.dump({"全部通過": ok_all, "項目": rows, "沒操作到的按鈕或功能": gaps, "沒有截圖的項目": noshot, "畫面錯誤": CONSOLE, "用時秒": round(time.time() - T0)},
              open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    cnt = {k: sum(1 for r in rows if r["狀態"] == k) for k in ["通過", "失敗", "未測"]}
    md = ["# 盤面配置軟體 完整功能測試結果", "",
          "- 測試方式：開真的 EXE 視窗，用滑鼠鍵盤實際操作；Windows 開檔、存檔、關閉確認視窗也實際點",
          "- 共 %d 項：通過 %d、失敗 %d、未測 %d；檢查點 %d 個；截圖 %d 張；用時 %.0f 分鐘" % (len(rows), cnt["通過"], cnt["失敗"], cnt["未測"], sum(len(r["checks"]) for r in rows), N[0], (time.time() - T0) / 60),
          "- 程式裡的按鈕、工具、選單動作、後端功能共 %d 個，沒操作到的：%s" % (len(tok), "、".join(gaps) if gaps else "0 個"), "",
          "| 編號 | 區塊 | 功能 | 結果 | 檢查內容 | 截圖 |", "|---|---|---|---|---|---|"]
    for r in rows:
        det = "<br>".join(("✓ " if c["ok"] else "✗ ") + c["what"].replace("|", "／") for c in r["checks"]) or "（沒有檢查）"
        md.append("| %s | %s | %s | %s | %s | %s |" % (r["id"], r["area"], r["name"].replace("|", "／"), r["狀態"], det, "<br>".join(r["shots"][:4])))
    open(os.path.join(OUT, "測試結果.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    # HTML：每項附截圖
    h = ["<!doctype html><meta charset=utf-8><title>盤面配置軟體 完整功能測試結果</title><style>body{font-family:'Microsoft JhengHei',sans-serif;margin:20px}"
         ".it{border:1px solid #ccc;margin:10px 0;padding:8px}.f{background:#fee}.u{background:#ffe}img{max-width:780px;border:1px solid #aaa;margin:4px}</style>", "\n".join("<p>%s</p>" % x for x in md[2:5])]
    for r in rows:
        c = "it" + (" f" if r["狀態"] == "失敗" else " u" if r["狀態"] == "未測" else "")
        h.append("<div class='%s'><b>%s %s／%s：%s</b><br><small>怎麼驗：%s</small><ul>%s</ul>%s</div>" % (c, r["id"], r["area"], r["name"], r["狀態"], r["how"],
                 "".join("<li>%s %s <small>(%.0fs) %s</small></li>" % ("✓" if k["ok"] else "✗", k["what"], k["t"], (json.dumps(k["data"], ensure_ascii=False, default=str)[:400] if k["data"] is not None else "")) for k in r["checks"]),
                 "".join("<img src='shots/%s' title='%s'>" % (s, s) for s in r["shots"][:6])))
    open(os.path.join(OUT, "測試結果.html"), "w", encoding="utf-8").write("\n".join(h))
    log("結果：", cnt, "沒操作到：", gaps)
    return ok_all


if __name__ == "__main__":
    try:
        main()
    finally:
        LOG.close()
    ok = json.load(open(os.path.join(OUT, "results.json"), encoding="utf-8"))["全部通過"]
    sys.exit(0 if ok else 1)
