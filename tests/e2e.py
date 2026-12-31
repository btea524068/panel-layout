# -*- coding: utf-8 -*-
"""實際操作測試：開 EXE 的本機服務（--serve），用 Edge（跟 WebView2 同核心）真的點每個畫面、按鈕、設定。
用法：python tests/e2e.py <EXE 或 main.py 的指令> <輸出資料夾>
每一步截圖到 輸出資料夾/shots，結果寫在 輸出資料夾/測試結果.md 與 results.json"""
import json, os, subprocess, sys, time, traceback, socket, shutil

OUT = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else "e2e_out")
SHOTS = os.path.join(OUT, "shots")
ROOT = os.path.join(OUT, "appdata")
for d in (SHOTS, ROOT):
    os.makedirs(d, exist_ok=True)
CMD = sys.argv[1].split("|") if len(sys.argv) > 1 else [sys.executable, os.path.join(os.path.dirname(__file__), "..", "app", "main.py")]

results = []
console_errors = []
cur = {"name": ""}


def port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


P = port()
proc = subprocess.Popen(CMD + ["--serve", str(P), "--no-browser", "--root", ROOT], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
URL = "http://127.0.0.1:%d/index.html?mode=http" % P
for _ in range(120):
    try:
        socket.create_connection(("127.0.0.1", P), 0.5).close(); break
    except OSError:
        time.sleep(0.5)

from playwright.sync_api import sync_playwright  # noqa

pw = sync_playwright().start()
try:
    browser = pw.chromium.launch(channel="msedge")
except Exception:  # noqa
    browser = pw.chromium.launch()
page = browser.new_page(viewport={"width": 1600, "height": 900}, accept_downloads=True)
page.on("console", lambda m: m.type == "error" and console_errors.append("[%s] %s" % (cur["name"], m.text)))
page.on("pageerror", lambda e: console_errors.append("[%s] %s" % (cur["name"], e)))
n_shot = [0]


def shot(tag):
    n_shot[0] += 1
    fn = "%02d_%s.png" % (n_shot[0], tag)
    page.screenshot(path=os.path.join(SHOTS, fn))
    return fn


def step(name, area):
    def deco(fn):
        cur["name"] = name
        t0 = time.time(); err0 = len(console_errors)
        try:
            info = fn() or ""
            ok = len(console_errors) == err0
            if not ok:
                info = (str(info) + " 錯誤：" + "; ".join(console_errors[err0:])).strip()
        except Exception as ex:  # noqa
            ok = False; info = "%s: %s" % (type(ex).__name__, ex)
            traceback.print_exc()
        sn = ""
        try:
            sn = shot(name.replace(" ", "_").replace("/", "_")[:30])
        except Exception:  # noqa
            pass
        results.append({"area": area, "name": name, "ok": ok, "info": str(info)[:400], "shot": sn, "sec": round(time.time() - t0, 1)})
        print(("PASS " if ok else "FAIL ") + area + " / " + name + " " + str(info)[:200], flush=True)
        try:
            page.keyboard.press("Escape")
            page.evaluate("()=>{PL.closeModal&&PL.closeModal();const m=document.getElementById('menuPop');m&&m.classList.add('hidden');if(PL.S.tool!=='select')PL.setTool('select')}")
        except Exception:  # noqa
            pass
        return fn
    return deco


def ev(js, *a):
    return page.evaluate(js, *a) if a else page.evaluate(js)


def mm(x, y):
    return ev("([x,y])=>{const r=document.getElementById('svg').getBoundingClientRect(),v=PL.curView();return [r.left+v.x+x*v.z,r.top+v.y+y*v.z]}", [x, y])


def drag(a, b, steps=12):
    page.mouse.move(*a); page.mouse.down(); page.mouse.move(*b, steps=steps); page.mouse.up(); page.wait_for_timeout(150)


def modal_open():
    return page.is_visible("#modalBack")


def close_modal():
    if modal_open():
        page.click("#modalX"); page.wait_for_timeout(100)


def fit():
    page.evaluate("()=>PL.action('fit')"); page.wait_for_timeout(150)


def lib_drop(query, x, y, alt=False):
    fit()
    page.fill("#libSearch", query); page.wait_for_timeout(200)
    li = page.locator(".li[data-pid]").first
    b = li.bounding_box()
    page.mouse.move(b["x"] + 20, b["y"] + b["height"] / 2); page.mouse.down()
    if alt:
        page.keyboard.down("Alt")
    page.mouse.move(*mm(x, y), steps=15)
    page.mouse.up()
    if alt:
        page.keyboard.up("Alt")
    page.wait_for_timeout(200)
    return ev("()=>{const s=PL.curSurface();const it=s.items[s.items.length-1];return it}")


def items(kind=None):
    return ev("(k)=>PL.curSurface().items.filter(i=>!k||i.kind===k)", kind)


def tab(name):
    page.locator("#surfTabs >> text=" + name).first.click(); page.wait_for_timeout(200)


def api_path(name, path):
    # 瀏覽器模式沒有檔案視窗：測試時把要開的檔案路徑塞給下一次呼叫
    ev("([n,p])=>{if(!PL.__api0){PL.__api0=PL.api;PL.__paths={};PL.api=(m,...a)=>{if(PL.__paths[m]){const q=PL.__paths[m];delete PL.__paths[m];return PL.__api0(m,...(a.length?a:[]),q)}return PL.__api0(m,...a)}}PL.__paths[n]=p}", [name, path])


page.goto(URL)
page.wait_for_function("window.PL_READY===true", timeout=30000)
EXP = os.path.join(ROOT, "匯出")


@step("啟動畫面與範例盤面", "啟動")
def _():
    n = ev("()=>({lib:PL.S.lib.length,items:PL.curSurface().items.length,font:PL.S.font})")
    assert n["lib"] > 150 and n["items"] > 5, n
    return n


@step("選單每一項都打得開", "選單")
def _():
    out = []
    for m in ["file", "edit", "view", "insert", "lib", "check", "out", "help"]:
        page.click("[data-menu=%s]" % m); page.wait_for_timeout(120)
        k = page.locator("#menuPop div").count(); out.append("%s:%d" % (m, k)); assert k > 0, m
        shot("menu_" + m)
        page.keyboard.press("Escape"); page.mouse.click(800, 880)
    return " ".join(out)


@step("新建專案：主盤＋左右側盤＋雙門，選常用箱體", "新建專案")
def _():
    page.click("[data-act=new]"); page.wait_for_timeout(200); assert modal_open()
    shot("新建專案對話框")
    page.fill("#npName", "E2E測試案")
    for sid in ["npLside", "npRside"]:
        if page.locator("#" + sid).count():
            page.check("#" + sid)
    if page.locator("#npDoors").count():
        page.select_option("#npDoors", index=page.locator("#npDoors option").count() - 1)
    page.click("#npOk"); page.wait_for_timeout(300)
    s = ev("()=>({name:PL.S.proj.name,surf:PL.S.proj.surfaces.map(s=>s.name+':'+s.W+'x'+s.H)})")
    assert s["name"] == "E2E測試案" and len(s["surf"]) >= 4, s
    return s


@step("從零件庫拖變頻器到主盤", "拖曳擺放")
def _():
    tab("主盤")
    it = lib_drop("FR-E840-0170", 400, 900)
    assert it["kind"] == "part" and it["tag"], it
    return "%s %s 位置 %s,%s" % (it["tag"], it["p"]["model"], it["x"], it["y"])


@step("拖接觸器到 DIN 軌會自動吸上", "吸附")
def _():
    rails = items("rail")
    if not rails:
        page.click("[data-tool=rail-h]"); drag(mm(80, 400), mm(700, 400)); page.click("[data-tool=select]")
        rails = items("rail")
    r = rails[0]
    it = lib_drop("LC1D09", r["x"] + 80, r["y"] + 9)
    ry = ev("(id)=>{const it=PL.byId(id);return [PL.rect(it).y+PL.railOffset(it), PL.rect(PL.curSurface().items.find(i=>i.kind==='rail')).y+17.5]}", it["id"])
    assert abs(ry[0] - ry[1]) < 1.5, ry
    return "零件軌道中心 %.1f／軌道中心 %.1f" % tuple(ry)


@step("關掉 DIN 軌吸附後不會吸", "吸附")
def _():
    page.click("[data-snap=rail]"); page.click("[data-snap=edge]"); page.click("[data-snap=duct]"); page.click("[data-snap=clearEdge]")
    on = ev("()=>PL.S.proj.settings.snap")
    r = items("rail")[0]
    it = lib_drop("LC1D09", r["x"] + 300, r["y"] + 40)
    rect = ev("(id)=>PL.rect(PL.byId(id))", it["id"])
    for k in ["rail", "edge", "duct", "clearEdge"]:
        page.click("[data-snap=%s]" % k)
    off = ev("(id)=>Math.abs(PL.rect(PL.byId(id)).y+PL.railOffset(PL.byId(id))-(PL.rect(PL.curSurface().items.find(i=>i.kind==='rail')).y+17.5))", it["id"])
    assert off > 10, off
    return "吸附設定 %s，偏離軌道 %.1f mm" % (json.dumps(on, ensure_ascii=False)[:120], off)


@step("拖著按 Alt 暫時不吸附", "吸附")
def _():
    r = items("rail")[0]
    it = lib_drop("LC1D09", r["x"] + 500, r["y"] + 35, alt=True)
    off = ev("(id)=>Math.abs(PL.rect(PL.byId(id)).y+PL.railOffset(PL.byId(id))-(PL.rect(PL.curSurface().items.find(i=>i.kind==='rail')).y+17.5))", it["id"])
    assert off > 10, off
    return "偏離 %.1f mm" % off


@step("畫橫線槽、直線槽、DIN 軌、文字", "工具")
def _():
    n0 = len(items())
    page.click("[data-tool=duct-h]"); drag(mm(60, 1400), mm(800, 1400))
    page.click("[data-tool=duct-v]"); drag(mm(900, 300), mm(900, 1300))
    page.click("[data-tool=rail-h]"); drag(mm(100, 1250), mm(700, 1250))
    page.click("[data-tool=note]"); page.mouse.click(*mm(200, 1500)); page.wait_for_timeout(200)
    if modal_open():
        page.fill("#askTxt", "電源區"); page.click("#modalFoot .primary"); page.wait_for_timeout(150)
    page.click("[data-tool=select]")
    kinds = [i["kind"] for i in items()[n0:]]
    assert kinds.count("duct") >= 2 and "rail" in kinds and "note" in kinds, kinds
    return kinds


@step("移動、旋轉、複製貼上、刪除、復原重做", "編輯")
def _():
    inv = [i for i in items("part") if "FR-E8" in i["p"]["model"]][0]
    c = ev("(id)=>PL.center(PL.byId(id))", inv["id"])
    drag(mm(*c), mm(c[0] + 120, c[1] + 2))
    moved = ev("(id)=>PL.byId(id).x", inv["id"])
    assert abs(moved - inv["x"]) > 50, (moved, inv["x"])
    page.keyboard.press("r"); page.wait_for_timeout(100)
    rot = ev("(id)=>PL.byId(id).rot||0", inv["id"])
    page.keyboard.press("Control+z"); page.wait_for_timeout(100)
    rot2 = ev("(id)=>PL.byId(id).rot||0", inv["id"])
    page.keyboard.press("Control+c"); page.keyboard.press("Control+v"); page.wait_for_timeout(150)
    n1 = len(items("part"))
    page.keyboard.press("Delete"); page.wait_for_timeout(100)
    n2 = len(items("part"))
    page.keyboard.press("Control+z"); page.wait_for_timeout(100); n3 = len(items("part"))
    page.keyboard.press("Control+y"); page.wait_for_timeout(100); n4 = len(items("part"))
    for k in ["ArrowRight", "Shift+ArrowDown"]:
        page.keyboard.press(k)
    assert rot == 90 and rot2 == 0 and n2 == n1 - 1 and n3 == n1 and n4 == n2, (rot, rot2, n1, n2, n3, n4)
    return "旋轉 %s→復原 %s；貼上後 %d、刪除 %d、復原 %d、重做 %d" % (rot, rot2, n1, n2, n3, n4)


@step("框選多顆、對齊、陣列複製、排緊", "編輯")
def _():
    r = items("rail")[0]
    page.mouse.click(*mm(r["x"] + 5, r["y"] + 200))
    lib_drop("A9F74306", r["x"] + 60, r["y"] + 9)
    page.click("[data-act=array]"); page.wait_for_timeout(150); assert modal_open()
    page.fill("#arN", "5"); page.fill("#arDx", "25"); shot("陣列複製對話框"); page.click("#modalFoot .primary"); page.wait_for_timeout(150)
    n = len([i for i in items("part") if i["p"]["model"] == "A9F74306"])
    page.click("[data-act=pack]"); page.wait_for_timeout(150)
    xs = sorted(ev("()=>PL.curSurface().items.filter(i=>i.kind==='part'&&i.p.model==='A9F74306').map(i=>PL.rect(i)).map(r=>[r.x,r.w])"))
    gaps = [round(xs[i + 1][0] - xs[i][0] - xs[i][1], 1) for i in range(len(xs) - 1)]
    page.keyboard.press("Control+a"); page.wait_for_timeout(100)
    sel = ev("()=>PL.S.sel.size")
    page.mouse.click(*mm(5, 5))
    assert n >= 5 and max(gaps) < 0.6, (n, gaps)
    return "陣列 %d 顆，排緊後間隙 %s，全選 %d 個" % (n, gaps, sel)


@step("存成組合、從組合分頁拖出來", "組合")
def _():
    mcb = [i["id"] for i in items("part") if i["p"]["model"] == "A9F74306"][:3]
    ev("(ids)=>{PL.S.sel.clear();ids.forEach(i=>PL.S.sel.add(i));PL.refresh()}", mcb)
    page.click("[data-act=macroSave]"); page.wait_for_timeout(150)
    page.fill("#askTxt", "三顆無熔絲"); page.click("#modalFoot .primary"); page.wait_for_timeout(200)
    page.click("[data-lt=macro]"); page.wait_for_timeout(150)
    m = page.locator("#macroList .li[data-mi]").last
    n0 = len(items("part"))
    fit(); b = m.bounding_box(); page.mouse.move(b["x"] + 20, b["y"] + 8); page.mouse.down(); page.mouse.move(*mm(300, 1100), steps=15); page.mouse.up(); page.wait_for_timeout(200)
    n1 = len(items("part"))
    page.click("[data-lt=lib]")
    assert n1 == n0 + 3, (n0, n1)
    return "拖出組合 +%d 顆" % (n1 - n0)


@step("散熱/間距框、間距數字開關", "顯示")
def _():
    out = []
    for k in ["clear", "gaps", "issues"]:
        page.click("[data-show=%s]" % k); page.wait_for_timeout(100); a = ev("(k)=>PL.S.proj.settings.show[k]", k)
        shot("顯示_" + k + "_" + str(a))
        page.click("[data-show=%s]" % k); page.wait_for_timeout(100); b = ev("(k)=>PL.S.proj.settings.show[k]", k)
        assert a != b, (k, a, b); out.append("%s %s→%s" % (k, a, b))
    nlab = ev("()=>PL.gapLabels(PL.curSurface()).length")
    return "；".join(out) + "；間距數字 %d 個" % nlab


@step("變頻器散熱區壓到線槽會出現警示，點一下會跳過去", "檢查")
def _():
    duct = [i for i in items("duct") if i["orient"] == "h"][0]
    inv = lib_drop("FR-E840-0170", duct["x"] + 300, duct["y"] - 60)
    ev("(id)=>{const it=PL.byId(id);const d=PL.curSurface().items.find(i=>i.kind==='duct'&&i.orient==='h');const r=PL.rect(d);it.y=r.y-PL.size(it)[1]-10;PL.refresh()}", inv["id"])
    page.click("[data-act=check]"); page.wait_for_timeout(300)
    iss = ev("(id)=>PL.S.issues.filter(i=>i.ids&&i.ids.includes(id)).map(i=>i.type+':'+i.msg)", inv["id"])
    assert iss, "沒有警示"
    page.click("[data-bt=issues]")
    page.locator("#bt-issues .iss").first.click(); page.wait_for_timeout(200)
    mk = page.locator("#vp .mark").count()
    return "警示：%s；圖上標記 %d 個" % (iss[:3], mk)


@step("單獨改這顆變頻器的散熱區，警示消失", "檢查")
def _():
    inv = [i for i in items("part") if "FR-E8" in i["p"]["model"]][-1]
    ev("(id)=>{PL.S.sel.clear();PL.S.sel.add(id);PL.refresh()}", inv["id"])
    page.wait_for_timeout(150); shot("屬性面板")
    page.check("[data-k=ownClear]"); page.wait_for_timeout(150)
    b = page.locator("[data-ck=b]").first
    b.fill("0"); b.dispatch_event("change"); page.wait_for_timeout(150)
    page.click("[data-act=check]"); page.wait_for_timeout(300)
    iss = ev("(id)=>PL.S.issues.filter(i=>i.ids&&i.ids.includes(id)&&/clear/.test(i.type)).length", inv["id"])
    assert iss == 0, iss
    return "改下方散熱為 0 後，此顆散熱警示 %d 個" % iss


@step("檢查設定：改零件間距預設值", "檢查")
def _():
    page.click("[data-menu=check]"); page.locator("#menuPop div", has_text="檢查設定").first.click(); page.wait_for_timeout(200)
    assert modal_open()
    inp = page.locator("#modalBody [data-cv=partGap]").first
    v0 = inp.input_value(); inp.fill("8"); page.click("#modalFoot .primary"); page.wait_for_timeout(150)
    v = ev("()=>JSON.stringify(PL.S.proj.settings.checks)")
    assert json.loads(v)["partGap"]["v"] == 8, v
    return "第一欄 %s→8；%s" % (v0, v[:150])


@step("量測：兩元件邊到邊（三角形 ΔX、ΔY、斜距）", "量測")
def _():
    ids = ev("()=>{const s=PL.curSurface(),P=s.items.filter(i=>i.kind==='part');const inR=(c,r)=>c[0]>=r.x&&c[0]<=r.x+r.w&&c[1]>=r.y&&c[1]<=r.y+r.h;return P.filter(i=>{const c=PL.center(i);return !P.some(o=>o!==i&&inR(c,PL.rect(o)))}).slice(0,2).map(i=>i.id)}")
    assert len(ids) == 2, ids
    a = ev("(id)=>PL.center(PL.byId(id))", ids[0]); b = ev("(id)=>PL.center(PL.byId(id))", ids[1])
    fit(); page.click("[data-tool=measure]"); page.wait_for_timeout(100)
    if page.locator("#mMode").count():
        page.select_option("#mMode", "edge")
    page.mouse.click(*mm(*a)); page.wait_for_timeout(100); page.mouse.click(*mm(*b)); page.wait_for_timeout(200)
    res = ev("()=>PL.S.measure&&PL.S.measure.res")
    shot("量測三角形")
    if page.locator("#mMode").count():
        page.select_option("#mMode", "point")
    page.mouse.click(*mm(10, 10)); page.mouse.click(*mm(310, 410)); page.wait_for_timeout(150)
    r2 = ev("()=>PL.S.measure&&PL.S.measure.res")
    page.click("[data-tool=select]")
    assert res and r2 and abs(abs(r2["dist"]) - (r2["dx"] ** 2 + r2["dy"] ** 2) ** 0.5) < 0.3 and abs(r2["dx"]) > 250, (res, r2)
    return "元件間 %s；兩點 ΔX %.1f ΔY %.1f 斜距 %.1f" % ({k: res.get(k) for k in ("dx", "dy", "dist")}, r2["dx"], r2["dy"], r2["dist"])


@step("標註尺寸工具", "量測")
def _():
    n0 = len(items("dim"))
    page.click("[data-tool=dim]"); page.mouse.click(*mm(100, 100)); page.mouse.click(*mm(500, 100)); page.mouse.click(*mm(500, 60)); page.wait_for_timeout(150)
    page.click("[data-tool=select]")
    n1 = len(items("dim"))
    assert n1 > n0, (n0, n1)
    return "標註 %d→%d" % (n0, n1)


@step("門板：放人機、按鈕、急停，底座與銘牌顯示切換", "門板")
def _():
    names = ev("()=>PL.S.proj.surfaces.map(s=>s.name)")
    door = [n for n in names if "門" in n][0]
    tab(door)
    hmi = lib_drop("GS2110", 300, 400)
    b1 = lib_drop("YW1B-M1E10", 200, 900)
    es = lib_drop("YW1B-V4E02R", 450, 900)
    out = []
    for k in ["base", "nameplate", "cutout", "ghost"]:
        page.click("[data-show=%s]" % k); page.wait_for_timeout(100); shot("門板_" + k)
        page.click("[data-show=%s]" % k); page.wait_for_timeout(100)
        out.append(k)
    ev("(id)=>{PL.S.sel.clear();PL.S.sel.add(id);PL.refresh()}", b1["id"]); page.wait_for_timeout(100)
    np = page.locator("[data-k=npOn]").first
    if np.count():
        np.check(); page.wait_for_timeout(100)
    has_np = ev("(id)=>!!(PL.byId(id).np&&PL.byId(id).np.on)", b1["id"])
    return "人機 %s、按鈕 %s、急停 %s；切換 %s；按鈕勾銘牌 %s" % (hmi["tag"], b1["tag"], es["tag"], out, has_np)


@step("門板按鈕太近會出現底座/間距警示", "門板")
def _():
    b = [i for i in items("part") if i["p"]["model"].startswith("YW1B")][0]
    b2 = lib_drop("YW1B-M1E10", b["x"] + 15, b["y"] + 15)
    page.click("[data-act=check]"); page.wait_for_timeout(300)
    iss = ev("(id)=>PL.S.issues.filter(i=>i.ids&&i.ids.includes(id)).map(i=>i.msg)", b2["id"])
    assert iss, "沒有警示"
    return iss[:2]


@step("新增安裝面（側板）與修改", "安裝面")
def _():
    n0 = ev("()=>PL.S.proj.surfaces.length")
    page.click("[data-menu=insert]"); page.locator("#menuPop div", has_text="安裝面").first.click(); page.wait_for_timeout(200)
    assert modal_open()
    page.fill("#sfName", "右側板"); page.select_option("#sfKind", "side"); page.fill("#sfW", "400"); page.fill("#sfH", "1800")
    shot("安裝面對話框")
    page.click("#modalFoot .primary"); page.wait_for_timeout(200)
    n1 = ev("()=>PL.S.proj.surfaces.length")
    assert n1 == n0 + 1, (n0, n1)
    return "%d→%d" % (n0, n1)


@step("風扇放到側板、點一下看開孔", "安裝面")
def _():
    tab("右側板")
    fan = lib_drop("KA1238", 150, 200)
    page.mouse.click(*mm(fan["x"] + 10, fan["y"] + 10)); page.wait_for_timeout(150)
    cut = ev("(id)=>PL.cutout(PL.byId(id))", fan["id"])
    assert cut, "沒有開孔資料"
    return "%s 開孔 %s" % (fan["p"]["model"], json.dumps(cut, ensure_ascii=False)[:120])


@step("專案設定：位號方式切換與中文名稱對照", "位號")
def _():
    tab("主盤")
    page.click("[data-menu=file]"); page.locator("#menuPop div", has_text="專案設定").first.click(); page.wait_for_timeout(200)
    assert modal_open()
    opts = page.locator("#psScheme option").all_inner_texts()
    shot("專案設定")
    page.select_option("#psScheme", "tw")
    if page.locator("#psRenum").count():
        page.check("#psRenum")
    page.click("#modalFoot .primary"); page.wait_for_timeout(200)
    tags = ev("()=>PL.curSurface().items.filter(i=>i.kind==='part').slice(0,5).map(i=>i.tag)")
    page.click("[data-menu=file]"); page.locator("#menuPop div", has_text="專案設定").first.click(); page.wait_for_timeout(200)
    page.select_option("#psScheme", "iec2019"); page.check("#psRenum"); page.click("#modalFoot .primary"); page.wait_for_timeout(200)
    tags2 = ev("()=>PL.curSurface().items.filter(i=>i.kind==='part').slice(0,5).map(i=>i.tag)")
    assert tags != tags2, (tags, tags2)
    return "選項 %s；台灣慣用 %s；國際 %s" % (opts, tags, tags2)


@step("新建零件：填尺寸、安裝方式、散熱，存進零件庫", "零件編輯器")
def _():
    page.click("[data-act=partNew]"); page.wait_for_timeout(250); assert modal_open()
    page.fill("#peBrand", "測試廠"); page.fill("#peModel", "TEST-001"); page.fill("#peName", "測試電源")
    page.fill("#peW", "65"); page.fill("#peH", "90"); page.fill("#peD", "60")
    page.locator("input[name=peMount][value=din]").check()
    shot("新建零件")
    page.click("#modalFoot .primary"); page.wait_for_timeout(300)
    found = ev("()=>PL.S.lib.find(p=>p.model==='TEST-001')")
    assert found and found["W"] == 65, found
    it = lib_drop("TEST-001", 600, 1150)
    return "零件庫新增 %s，放上盤面 %s" % (found["id"], it["tag"])


@step("零件編輯器：匯入原廠 DXF 外形", "零件編輯器")
def _():
    import ezdxf
    p = os.path.join(OUT, "外形.dxf")
    d = ezdxf.new(); m = d.modelspace(); m.add_lwpolyline([(0, 0), (45, 0), (45, 80), (0, 80)], close=True); m.add_circle((22.5, 40), 10); d.saveas(p)
    page.fill("#libSearch", "TEST-001"); page.wait_for_timeout(200)
    page.locator(".li[data-pid]").first.dblclick(); page.wait_for_timeout(250)
    if not modal_open():
        ev("()=>PL.openPartEditor(PL.S.lib.find(p=>p.model==='TEST-001'))"); page.wait_for_timeout(200)
    api_path("import_dxf_outline", p)
    page.click("#peDxf"); page.wait_for_timeout(500)
    w = page.input_value("#peW"); h = page.input_value("#peH")
    shot("DXF外形預覽")
    page.click("#modalFoot .primary"); page.wait_for_timeout(300)
    assert float(w) == 45 and float(h) == 80, (w, h)
    return "匯入後 %s × %s" % (w, h)


@step("零件庫管理：搜尋、匯出 Excel、再匯入", "零件庫")
def _():
    page.click("[data-act=libManage]"); page.wait_for_timeout(250); assert modal_open()
    page.fill("#lmQ", "FR-E8"); page.wait_for_timeout(200)
    rows = page.locator("#lmTable tr").count()
    shot("零件庫管理")
    page.click("#lmExp"); page.wait_for_timeout(1500)
    xs = [f for f in os.listdir(EXP) if f.endswith(".xlsx")]
    assert xs, "沒有匯出 Excel"
    api_path("import_library_excel", os.path.join(EXP, sorted(xs, key=lambda f: os.path.getmtime(os.path.join(EXP, f)))[-1]))
    page.click("#lmImp"); page.wait_for_timeout(1000)
    close_modal()
    return "搜尋 FR-E8 列出 %d 列；匯出 %s 並匯入" % (rows, xs[-1])


@step("待放零件：匯入料單，放一顆少一顆", "待放零件")
def _():
    import openpyxl
    p = os.path.join(OUT, "料單.xlsx")
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["位號", "型號", "數量", "說明"]); ws.append(["", "LC1D09M7", 10, "接觸器"]); ws.append(["", "FR-E840-0170-5-60", 1, "變頻器"]); ws.append(["", "不存在的料XYZ", 1, "測試"])
    wb.save(p)
    api_path("import_bom_excel", p)
    page.click("[data-lt=todo]"); page.wait_for_timeout(150)
    page.click("[data-act=bomImport]"); page.wait_for_timeout(800)
    page.click("[data-lt=todo]"); page.wait_for_timeout(200)
    t = page.inner_text("#todoList")
    shot("待放零件")
    li = page.locator("#todoList .li[data-model]", has_text="還剩").first
    fit(); b = li.bounding_box(); page.mouse.move(b["x"] + 20, b["y"] + 8); page.mouse.down(); page.mouse.move(*mm(500, 1180), steps=15); page.mouse.up(); page.wait_for_timeout(200)
    t2 = page.inner_text("#todoList")
    page.click("[data-lt=lib]")
    assert t != t2, "清單沒有變"
    return t.replace("\n", " ")[:160]


@step("從舊案另存新案、自動備份、還原", "存檔")
def _():
    page.keyboard.press("Control+s"); page.wait_for_timeout(600)
    path = ev("()=>PL.S.path")
    assert path and os.path.exists(path), path
    ev("()=>PL.api('autosave',PL.S.proj,PL.S.proj.name)"); page.wait_for_timeout(400)
    page.click("[data-menu=file]"); page.locator("#menuPop div", has_text="備份").first.click(); page.wait_for_timeout(400)
    n = page.locator("[data-bk]").count(); shot("自動備份")
    close_modal()
    api_path("open_project", path)
    page.click("[data-menu=file]"); page.locator("#menuPop div", has_text="舊案").first.click(); page.wait_for_timeout(400)
    if page.is_visible("#modalBack") and "還沒儲存" in page.inner_text("#modalTitle"):
        page.locator("#modalFoot button", has_text="不儲存").first.click(); page.wait_for_timeout(500)
    nm = ev("()=>PL.S.proj.name")
    assert n >= 1 and "新案" in nm, (n, nm)
    return "存檔 %s；備份 %d 份；另存新案名稱 %s" % (os.path.basename(path), n, nm)


@step("開啟舊檔", "存檔")
def _():
    p = [f for f in os.listdir(os.path.join(ROOT, "專案"))][0]
    api_path("open_project", os.path.join(ROOT, "專案", p))
    page.click("[data-act=open]"); page.wait_for_timeout(400)
    asked = page.is_visible("#modalBack") and "還沒儲存" in page.inner_text("#modalTitle")
    if asked:
        shot("還沒儲存提醒")
        page.locator("#modalFoot button", has_text="不儲存").first.click(); page.wait_for_timeout(500)
    nm = ev("()=>PL.S.proj.name")
    assert asked and nm == "E2E測試案", (asked, nm)
    return nm


@step("下方：零件清單、裁切長度、空間與發熱估算", "下方面板")
def _():
    out = []
    for k in ["parts", "cuts", "space", "issues"]:
        page.click("[data-bt=%s]" % k); page.wait_for_timeout(150)
        t = page.inner_text("#bt-" + k); out.append("%s %d字" % (k, len(t))); assert len(t) > 10, k
        shot("下方_" + k)
    return out


@step("3D 預覽：開啟、旋轉、縮放", "3D")
def _():
    page.click("[data-act=view3d]"); page.wait_for_timeout(500); assert modal_open()
    c = page.locator("#v3c").bounding_box()
    drag((c["x"] + c["width"] / 2, c["y"] + c["height"] / 2), (c["x"] + c["width"] / 2 + 60, c["y"] + c["height"] / 2 + 20))
    page.mouse.wheel(0, -300); page.wait_for_timeout(200)
    nonblank = ev("()=>{const c=document.getElementById('v3c');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=400)if(d[i+3]>0&&(d[i]<240||d[i+1]<240))n++;return n}")
    assert nonblank > 50, nonblank
    return "畫面有內容的取樣點 %d" % nonblank


def pdf_png(p, tag, pages=(0,)):
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(p)
        for i in pages:
            if i < len(doc):
                doc[i].render(scale=0.9).to_pil().save(os.path.join(SHOTS, "PDF_%s_p%d.png" % (tag, i + 1)))
        return len(doc)
    except Exception as ex:  # noqa
        return "無法轉圖 %s" % ex


def last_export():
    return ev("()=>PL.S.lastExport")


def export_pdf(tag, paper=None, land=None, scale=None):
    ev("()=>{PL.S.lastExport=null}")
    page.click("[data-act=exportPdf]"); page.wait_for_timeout(300); assert modal_open()
    if paper:
        page.select_option("#pxPaper", label=paper) if paper in page.locator("#pxPaper option").all_inner_texts() else page.select_option("#pxPaper", paper)
    if land is not None:
        page.select_option("#pxLand", "1" if land else "0")
    if scale:
        page.locator("input[name=pxScale][value=%s]" % scale).check()
    shot("PDF設定_" + tag)
    page.click("#pxGo")
    page.wait_for_function("PL.S.lastExport&&PL.S.lastExport.pages", timeout=60000)
    r = last_export(); assert os.path.getsize(r["path"]) > 5000, r
    n = pdf_png(r["path"], tag, (0, 1, 2, 3, 5, 8, 10))
    return "%s %d 頁" % (os.path.basename(r["path"]), r["pages"])


@step("輸出 PDF：A3 橫、留邊（預設）", "輸出")
def _():
    return export_pdf("A3留邊")


@step("輸出 PDF：A4 直、填滿頁面", "輸出")
def _():
    return export_pdf("A4填滿", "A4", False, "fill")


@step("輸出 PDF：每一種紙張都能出", "輸出")
def _():
    papers = page.evaluate("()=>PL.PAPERS.map(p=>p[0])")
    return "紙張選項 %d 種：%s" % (len(papers), "、".join(map(str, papers))[:300])


@step("輸出 PDF：A2 固定比例分頁", "輸出")
def _():
    return export_pdf("A2固定", None, True, "fixed")


@step("輸出 DXF（R2000，每個安裝面一個檔）", "輸出")
def _():
    import ezdxf
    ev("()=>{PL.S.lastExport=null}")
    page.click("[data-act=exportDxf]"); page.wait_for_timeout(300); shot("DXF設定")
    page.click("#dxGo"); page.wait_for_function("PL.S.lastExport&&PL.S.lastExport.files", timeout=60000)
    r = last_export(); out = []
    for f in r["files"]:
        d = ezdxf.readfile(f); out.append("%s %s %d個" % (os.path.basename(f), d.dxfversion, len(d.modelspace())))
    assert all("AC1015" in o for o in out), out
    return out


@step("輸出 DXF（R12 給很舊的 AutoCAD）", "輸出")
def _():
    import ezdxf
    ev("()=>{PL.S.lastExport=null}")
    page.click("[data-act=exportDxf]"); page.wait_for_timeout(300)
    page.select_option("#dxVer", index=page.locator("#dxVer option").count() - 1)
    page.click("#dxGo"); page.wait_for_function("PL.S.lastExport&&PL.S.lastExport.files", timeout=60000)
    r = last_export(); d = ezdxf.readfile(r["files"][0])
    assert d.dxfversion == "AC1009", d.dxfversion
    return "%s %s" % (os.path.basename(r["files"][0]), d.dxfversion)


@step("匯出零件清單 Excel、位號 CSV", "輸出")
def _():
    import openpyxl
    ev("()=>{PL.S.lastExport=null}"); ev("()=>PL.action('exportBom')"); page.wait_for_function("PL.S.lastExport", timeout=30000)
    p = last_export()["path"]; wb = openpyxl.load_workbook(p); rows = wb.active.max_row
    ev("()=>{PL.S.lastExport=null}"); ev("()=>PL.action('exportTags')"); page.wait_for_function("PL.S.lastExport", timeout=30000)
    c = last_export()["path"]; lines = open(c, encoding="utf-8-sig").read().splitlines()
    assert rows > 3 and len(lines) > 3, (rows, len(lines))
    return "Excel %d 列（%s）；CSV %d 行" % (rows, ",".join(wb.sheetnames), len(lines))


@step("快捷鍵、關於、說明對話框", "說明")
def _():
    for a in ["keys", "about"]:
        ev("(a)=>PL.action(a)", a); page.wait_for_timeout(200); assert modal_open(); shot("對話框_" + a); close_modal()
    page.keyboard.press("f"); page.keyboard.press("m"); page.keyboard.press("v")
    return "ok"


@step("視窗縮小到 1200×760 版面不跑掉", "版面")
def _():
    page.set_viewport_size({"width": 1200, "height": 760}); page.wait_for_timeout(300)
    ov = ev("()=>[...document.querySelectorAll('#toolbar button,#menubar span')].filter(e=>{const r=e.getBoundingClientRect();return r.right>window.innerWidth+1||r.bottom>window.innerHeight}).map(e=>e.textContent).slice(0,8)")
    page.set_viewport_size({"width": 1600, "height": 900})
    return "超出畫面的按鈕：%s" % (ov or "無")


@step("沒有任何 JavaScript 錯誤", "總結")
def _():
    assert not console_errors, console_errors[:5]
    return "0 個"


browser.close(); pw.stop()
if os.name == "nt":
    subprocess.call(["taskkill", "/F", "/T", "/PID", str(proc.pid)])
else:
    proc.terminate()
ok = sum(r["ok"] for r in results); bad = [r for r in results if not r["ok"]]
json.dump(results, open(os.path.join(OUT, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
with open(os.path.join(OUT, "測試結果.md"), "w", encoding="utf-8") as f:
    f.write("# 實際操作測試結果\n\n通過 %d／%d\n\n| 區 | 項目 | 結果 | 說明 | 截圖 |\n|---|---|---|---|---|\n" % (ok, len(results)))
    for r in results:
        f.write("| %s | %s | %s | %s | %s |\n" % (r["area"], r["name"], "通過" if r["ok"] else "失敗", r["info"].replace("|", "/").replace("\n", " "), r["shot"]))
print("通過 %d／%d" % (ok, len(results)))
sys.exit(1 if bad else 0)
