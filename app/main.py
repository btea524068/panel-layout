# -*- coding: utf-8 -*-
"""盤面配置軟體 主程式：WebView2 視窗；沒有 WebView2 或加 --serve 時改用瀏覽器"""
import base64
import datetime
import glob
import json
import os
import shutil
import sys
import threading
import traceback
import webbrowser

import updater
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

APP_NAME = "盤面配置軟體"
APP_VERSION = "1.0.2"


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def resource_path(*p):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *p)


def log(msg):
    try:
        with open(os.path.join(app_dir(), "logger.log"), "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def safe_name(s):
    return "".join(ch for ch in str(s) if ch not in '\\/:*?"<>|').strip() or "未命名"


class Store:
    """存放零件庫、設定、備份的位置（EXE 同一層）"""

    def __init__(self, root=None):
        self.root = root or app_dir()
        self.settings_path = os.path.join(self.root, "設定.json")
        self.settings = self._load_json(self.settings_path, {})
        self.lib_dir = self.settings.get("libDir") or os.path.join(self.root, "零件庫")
        self.backup_dir = os.path.join(self.root, "備份")
        self.export_dir = os.path.join(self.root, "匯出")
        self.project_dir = os.path.join(self.root, "專案")
        for d in (self.lib_dir, self.backup_dir, self.export_dir, self.project_dir):
            os.makedirs(d, exist_ok=True)
        self.lib_path = os.path.join(self.lib_dir, "零件庫.json")
        if not os.path.exists(self.lib_path):
            shutil.copyfile(resource_path("data", "parts.json"), self.lib_path)

    @staticmethod
    def _load_json(p, default):
        try:
            with open(p, "r", encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return default

    @staticmethod
    def _save_json(p, data):
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)

    def library(self):
        d = self._load_json(self.lib_path, None)
        if not d or "parts" not in d:
            d = self._load_json(resource_path("data", "parts.json"), {"parts": []})
        builtin = self._load_json(resource_path("data", "parts.json"), {"parts": []})
        # 新版內建零件自動補進使用者零件庫（不覆蓋使用者改過的）
        have = {p.get("id") for p in d["parts"]}
        added = [p for p in builtin["parts"] if p["id"] not in have and p["id"] not in set(d.get("deleted", []))]
        if added:
            d["parts"].extend(added)
            self._save_json(self.lib_path, d)
        return d


class Api:
    def __init__(self, store, serve=False):
        self.store = store
        self.serve = serve
        self._window = None

    # ---------- 對話框 ----------
    def _dialog(self, kind, **kw):
        import webview
        fd = getattr(webview, "FileDialog", None)
        const = {"save": getattr(fd, "SAVE", None) if fd else None, "open": getattr(fd, "OPEN", None) if fd else None,
                 "folder": getattr(fd, "FOLDER", None) if fd else None}[kind]
        if const is None:
            const = {"save": getattr(webview, "SAVE_DIALOG", 30), "open": getattr(webview, "OPEN_DIALOG", 10),
                     "folder": getattr(webview, "FOLDER_DIALOG", 20)}[kind]
        r = self._window.create_file_dialog(const, **kw)
        if isinstance(r, (list, tuple)):
            r = r[0] if r else None
        return r or None

    def _ask_save(self, name, ext, desc, folder=None):
        name = safe_name(name)
        if not name.lower().endswith(ext):
            name += ext
        if self.serve or not self._window:
            return os.path.join(folder or self.store.export_dir, name)
        p = self._dialog("save", directory=folder or self.store.export_dir, save_filename=name, file_types=("%s (*%s)" % (desc, ext),))
        if p and not p.lower().endswith(ext):
            p += ext
        return p

    def _ask_open(self, path, ext_desc, folder=None):
        if path:
            return path
        if self.serve or not self._window:
            return None
        return self._dialog("open", directory=folder or self.store.project_dir, file_types=ext_desc)

    # ---------- 啟動 ----------
    def ping(self):
        """瀏覽器模式用：確認是本程式的伺服器"""
        return True

    def init(self):
        upd = None
        if self._exe() and not self.serve:
            upd = updater.after_start(os.path.dirname(self._exe()))
            if upd and upd.get("ok"):
                self.store.settings["prevVersion"] = upd.get("from", "")
                self.store._save_json(self.store.settings_path, self.store.settings)
        lib = self.store.library()
        from pdfout import register_font
        return {"version": APP_VERSION, "library": lib["parts"], "macros": lib.get("macros", []), "settings": self.store.settings,
                "libPath": self.store.lib_path, "dataDir": self.store.root, "font": register_font() or "", "serve": self.serve, "updated": upd}

    def save_library(self, parts, macros=None, deleted=None):
        d = self.store._load_json(self.store.lib_path, {"parts": []})
        d["parts"] = parts
        if macros is not None:
            d["macros"] = macros
        if deleted is not None:
            d["deleted"] = sorted(set(d.get("deleted", [])) | set(deleted))
        d["version"] = d.get("version", 1)
        self.store._save_json(self.store.lib_path, d)
        return {"ok": True, "count": len(parts)}

    def save_settings(self, settings):
        new = dict(settings or {})
        # 零件庫位置是 Python 這邊管的，畫面送來的設定沒有就保留原本的
        for k in ("libDir", "updateDir", "prevVersion"):
            if k not in new and self.store.settings.get(k):
                new[k] = self.store.settings[k]
        self.store.settings = new
        self.store._save_json(self.store.settings_path, self.store.settings)
        return {"ok": True}

    def pick_library_folder(self, path=None):
        """選新的零件庫位置：用「另存新檔」視窗選資料夾（檔名固定 零件庫.json）。
        新位置已有零件庫就直接用；沒有就把目前的零件庫複製一份過去。馬上生效。"""
        if path is None:
            if self.serve or not self._window:
                return None
            path = self._dialog("save", directory=self.store.lib_dir, save_filename="零件庫.json", file_types=("零件庫 (*.json)",))
        if not path:
            return None
        d = path if os.path.isdir(path) else os.path.dirname(path)
        os.makedirs(d, exist_ok=True)
        target = os.path.join(d, "零件庫.json")
        if not os.path.exists(target):
            shutil.copyfile(self.store.lib_path, target)
        self.store.settings["libDir"] = d
        self.store._save_json(self.store.settings_path, self.store.settings)
        # 馬上改用新位置，之後新增的零件都存到這裡
        self.store.lib_dir = d
        self.store.lib_path = target
        return {"dir": d, "libPath": target, "library": self.store.library()}

    # ---------- 專案 ----------
    def open_project(self, path=None):
        p = self._ask_open(path, ("盤面專案 (*.panel.json;*.json)",))
        if not p:
            return None
        with open(p, "r", encoding="utf-8") as f:
            data = json.load(f)
        if data.get("app") != "panel-layout":
            raise ValueError("這不是盤面配置的專案檔")
        return {"path": p, "data": data}

    def save_project(self, data, path=None, save_as=False):
        if not path or save_as:
            path = self._ask_save((data.get("name") or "新專案") + ".panel", ".json", "盤面專案", self.store.project_dir)
            if not path:
                return None
        self.store._save_json(path, data)
        return {"path": path}

    def autosave(self, data, name):
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        p = os.path.join(self.store.backup_dir, "%s_%s.panel.json" % (safe_name(name), stamp))
        self.store._save_json(p, data)
        files = sorted(glob.glob(os.path.join(self.store.backup_dir, "*.panel.json")), key=os.path.getmtime)
        for old in files[:-10]:
            try:
                os.remove(old)
            except OSError:
                pass
        return {"path": p}

    def list_backups(self):
        files = sorted(glob.glob(os.path.join(self.store.backup_dir, "*.panel.json")), key=os.path.getmtime, reverse=True)
        return [{"name": os.path.basename(f), "path": f, "time": datetime.datetime.fromtimestamp(os.path.getmtime(f)).strftime("%Y-%m-%d %H:%M")} for f in files]

    # ---------- 輸出 ----------
    def export_pdf(self, drawing, opt, name=None, path=None):
        from pdfout import export_pdf
        path = path or self._ask_save(name or drawing.get("project", {}).get("name") or "盤面配置", ".pdf", "PDF")
        if not path:
            return None
        return export_pdf(path, drawing, opt or {})

    def export_dxf(self, drawing, opt, name=None, path=None):
        from dxfout import export_dxf
        path = path or self._ask_save(name or drawing.get("project", {}).get("name") or "盤面配置", ".dxf", "DXF")
        if not path:
            return None
        return export_dxf(path, drawing, opt or {})

    def export_bom_excel(self, bom, tags, project, name=None, path=None):
        from excelio import export_bom
        path = path or self._ask_save((name or "零件清單"), ".xlsx", "Excel")
        if not path:
            return None
        return {"path": export_bom(path, bom, tags, project)}

    def export_tags_csv(self, tags, name=None, path=None):
        from excelio import export_tags_csv
        path = path or self._ask_save((name or "位號標籤"), ".csv", "CSV")
        if not path:
            return None
        return {"path": export_tags_csv(path, tags)}

    def import_bom_excel(self, path=None):
        from excelio import import_bom
        p = self._ask_open(path, ("Excel (*.xlsx;*.xlsm)",), self.store.root)
        return {"path": p, "rows": import_bom(p)} if p else None

    def export_library_excel(self, parts, path=None):
        from excelio import export_library
        path = path or self._ask_save("零件庫", ".xlsx", "Excel")
        return {"path": export_library(path, parts)} if path else None

    def import_library_excel(self, path=None):
        from excelio import import_library
        p = self._ask_open(path, ("Excel (*.xlsx;*.xlsm)",), self.store.lib_dir)
        return {"path": p, "parts": import_library(p)} if p else None

    def import_dxf_outline(self, path=None):
        from dxfout import read_outline
        p = self._ask_open(path, ("DXF (*.dxf)",), self.store.lib_dir)
        return read_outline(p) if p else None

    def import_image(self, path=None):
        p = self._ask_open(path, ("圖片 (*.png;*.jpg;*.jpeg)",), self.store.lib_dir)
        if not p:
            return None
        ext = os.path.splitext(p)[1].lower().lstrip(".")
        with open(p, "rb") as f:
            data = f.read()
        if len(data) > 2 * 1024 * 1024:
            raise ValueError("圖片超過 2 MB，請先縮小")
        return "data:image/%s;base64,%s" % ("jpeg" if ext in ("jpg", "jpeg") else ext, base64.b64encode(data).decode())

    def open_file(self, path):
        if path and os.path.exists(path) and hasattr(os, "startfile") and not self.serve:
            try:
                os.startfile(path)
                return True
            except OSError as ex:  # 這台電腦沒有可以開這種檔的程式
                log("開啟 %s 失敗：%s" % (path, ex))
        return False

    def open_folder(self, which="export"):
        d = {"export": self.store.export_dir, "lib": self.store.lib_dir, "backup": self.store.backup_dir, "project": self.store.project_dir}.get(which, self.store.root)
        if hasattr(os, "startfile") and not self.serve:
            try:
                os.startfile(d)
            except OSError as ex:
                log("開啟資料夾 %s 失敗：%s" % (d, ex))
        return d


    # ---------- 檢查更新（從雲端 X: 槽的「更新」資料夾） ----------
    def _exe(self):
        return sys.executable if getattr(sys, "frozen", False) else None

    def _prev_exe(self):
        exe = self._exe()
        p = os.path.join(os.path.dirname(exe), updater.PREV_NAME) if exe else None
        return p if p and os.path.isfile(p) else None

    def update_info(self):
        st = self.store.settings
        folder = updater.find_folder(st.get("updateDir"))
        return {"current": APP_VERSION, "folder": folder, "auto": st.get("updateAuto", True), "canUpdate": bool(self._exe()) and not self.serve,
                "prev": st.get("prevVersion") if self._prev_exe() else None, "defaults": updater.default_folders()}

    def check_update(self, folder=None):
        st = self.store.settings
        folder = folder or updater.find_folder(st.get("updateDir"))
        r = updater.check(folder, APP_VERSION)
        if r["state"] in ("newer", "latest", "syncing") and folder != st.get("updateDir"):
            st["updateDir"] = folder
            self.store._save_json(self.store.settings_path, st)
        return r

    def pick_update_folder(self, path=None):
        """選雲端「更新」資料夾：在開檔視窗選裡面的 最新版.json"""
        if path is None:
            if self.serve or not self._window:
                return None
            start = self.store.settings.get("updateDir") or next((d for d in updater.default_folders() if os.path.isdir(d)), "")
            path = self._dialog("open", directory=start, file_types=("最新版 (*.json)",))
        if not path:
            return None
        d = path if os.path.isdir(path) else os.path.dirname(path)
        self.store.settings["updateDir"] = d
        self.store._save_json(self.store.settings_path, self.store.settings)
        return {"folder": d, "check": updater.check(d, APP_VERSION)}

    def set_update_auto(self, on):
        self.store.settings["updateAuto"] = bool(on)
        self.store._save_json(self.store.settings_path, self.store.settings)
        return True

    def _quit_soon(self):
        def go():
            import time
            time.sleep(0.8)
            os._exit(0)
        threading.Thread(target=go, daemon=True).start()

    def apply_update(self):
        exe = self._exe()
        if not exe or self.serve:
            return {"ok": False, "error": "只有直接點開的 EXE 才能更新"}
        folder = updater.find_folder(self.store.settings.get("updateDir"))
        r = updater.check(folder, APP_VERSION)
        if r["state"] != "newer":
            return {"ok": False, "error": "現在不能更新", "check": r}
        new_exe, ver = updater.prepare(folder, os.path.dirname(exe))
        updater.start_swap(exe, new_exe, "update", os.getpid(), APP_VERSION, ver, os.getppid())
        log("開始更新 v%s → v%s" % (APP_VERSION, ver))
        self._quit_soon()
        return {"ok": True, "version": ver}

    def rollback(self):
        exe = self._exe()
        prev = self._prev_exe()
        if not exe or self.serve or not prev:
            return {"ok": False, "error": "沒有上一版可以回去"}
        to = self.store.settings.get("prevVersion", "")
        updater.start_swap(exe, prev, "rollback", os.getpid(), APP_VERSION, to, os.getppid())
        log("回到上一版 v%s → v%s" % (APP_VERSION, to))
        self._quit_soon()
        return {"ok": True, "version": to}


# ---------- 瀏覽器模式（沒有 WebView2 或測試用） ----------
def make_handler(api, ui_dir):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=ui_dir, **kw)

        def log_message(self, *a):
            pass

        def do_POST(self):
            if not self.path.startswith("/api/"):
                self.send_error(404)
                return
            name = self.path[5:]
            n = int(self.headers.get("Content-Length") or 0)
            try:
                args = json.loads(self.rfile.read(n) or b"[]")
                fn = getattr(api, name, None)
                if not fn or name.startswith("_"):
                    raise ValueError("沒有這個功能：%s" % name)
                res = {"ok": True, "result": fn(*args)}
            except Exception as ex:  # noqa
                log(traceback.format_exc())
                res = {"ok": False, "error": str(ex)}
            body = json.dumps(res, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
    return H


def _log_errors(fn, name):
    """本機功能出錯時寫進 logger.log（含完整錯誤），再把錯誤訊息當成結果傳回畫面。
    不直接丟例外給畫面：pywebview 傳例外回畫面有時候會不見，畫面就一直等（例如一直顯示「輸出中」）"""
    import functools
    import traceback

    @functools.wraps(fn)
    def wrap(*a, **k):
        try:
            return fn(*a, **k)
        except Exception as ex:
            log("執行 %s 失敗：\n%s" % (name, traceback.format_exc()))
            return {"__error__": str(ex) or type(ex).__name__}
    return wrap


for _n in [n for n in dir(Api) if not n.startswith("_") and callable(getattr(Api, n))]:
    setattr(Api, _n, _log_errors(getattr(Api, _n), _n))


def serve(port=0, open_browser=True, root=None):
    store = Store(root)
    api = Api(store, serve=True)
    ui_dir = resource_path("ui")
    data_dir = resource_path("data")
    # data 資料夾也要能讀（零件庫內建檔）
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api, ui_dir))
    url = "http://127.0.0.1:%d/index.html?mode=http" % httpd.server_address[1]
    print(url, flush=True)
    if open_browser:
        webbrowser.open(url)
    httpd.serve_forever()


def message_box(text, error=False):
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, text, APP_NAME, 0x10 if error else 0x40)
            return
        except Exception:  # noqa
            pass
    print(text)


def main():
    if "--serve" in sys.argv:
        i = sys.argv.index("--serve")
        port = int(sys.argv[i + 1]) if len(sys.argv) > i + 1 and sys.argv[i + 1].isdigit() else 0
        root = None
        if "--root" in sys.argv:
            root = sys.argv[sys.argv.index("--root") + 1]
        serve(port, "--no-browser" not in sys.argv, root)
        return 0
    store = Store()
    try:
        import webview
    except Exception as ex:  # noqa
        log("載入 pywebview 失敗：%s" % ex)
        webview = None
    if webview is not None:
        api = Api(store)
        try:
            kw = dict(js_api=api, width=1440, height=900, min_size=(1200, 760), text_select=False, confirm_close=True)
            try:
                win = webview.create_window("%s v%s" % (APP_NAME, APP_VERSION), resource_path("ui", "index.html"), maximized=True, **kw)
            except TypeError:
                win = webview.create_window("%s v%s" % (APP_NAME, APP_VERSION), resource_path("ui", "index.html"), **kw)
            api._window = win
            start_kw = {"gui": "edgechromium"} if sys.platform == "win32" else {}
            # 自動化測試用：設了 PANEL_TEST_DEBUG_PORT 才開除錯埠，一般使用不會開
            if os.environ.get("PANEL_TEST_DEBUG_PORT", "").isdigit():
                try:
                    webview.settings["REMOTE_DEBUGGING_PORT"] = int(os.environ["PANEL_TEST_DEBUG_PORT"])
                except Exception as ex:  # noqa
                    log("除錯埠設定失敗：%s" % ex)
            try:
                webview.start(icon=resource_path("app.ico"), localization={"global.quitConfirmation": "確定要結束嗎？還沒儲存的內容會不見（每 5 分鐘有自動備份）"}, **start_kw)
            except TypeError:
                webview.start(**start_kw)
            return 0
        except Exception as ex:  # noqa
            log("WebView2 視窗無法開啟：%s\n%s" % (ex, traceback.format_exc()))
    message_box("這台電腦沒有可用的 WebView2，改用瀏覽器開啟。\n要結束請關掉這個黑色視窗。")
    serve(0, True)
    return 0


if __name__ == "__main__":
    if "--swap" in sys.argv:  # 換檔小幫手：等舊程式關掉後換 EXE、重開
        try:
            updater.run_swap(sys.argv)
        except Exception:  # noqa
            log("換檔失敗：\n" + traceback.format_exc())
        os._exit(0)
    try:
        code = main()
    except Exception:  # noqa
        msg = traceback.format_exc()
        log(msg)
        message_box("程式發生錯誤，詳細內容已寫入 logger.log\n\n" + msg[-600:], error=True)
        code = 1
    os._exit(code or 0)
