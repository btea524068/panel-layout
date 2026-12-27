# -*- coding: utf-8 -*-
"""從 tools/src_data 的查詢結果產生內建零件庫 app/data/parts.json 與位號代碼表 app/data/codes.json
執行：python tools/build_library.py"""
import json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src_data")
OUT = os.path.join(HERE, "..", "app", "data")
def L(n): return json.load(open(os.path.join(SRC, n + ".json"), encoding="utf-8"))

PARTS = []
def add(brand, dev, cat, model, W, H, D, mount, status="ok", src="", note="", name="", **kw):
    p = dict(id=re.sub(r"[^A-Za-z0-9]+", "-", (brand + "-" + model)).strip("-").lower(),
             brand=brand, dev=dev, cat=cat, model=model, name=name, W=W, H=H, D=D, mount=mount,
             status=status, source=src, note=note)
    p.update(kw)
    # 同 id 時加流水號
    ids = {x["id"] for x in PARTS}
    base, i = p["id"], 2
    while p["id"] in ids:
        p["id"] = "%s-%d" % (base, i); i += 1
    PARTS.append(p)
    return p

def st(note):
    return "partial" if (note and "未確認" in note) else "ok"

heat = {p["model"]: p["heat_w"] for p in L("heat")["parts"]}
def H(*keys):
    for k in keys:
        if heat.get(k) is not None:
            return heat[k]
    return None

# ---------- 三菱 ----------
for x in L("mitsubishi"):
    m = x["model"]; n = x.get("note") or ""
    clear = None
    if x.get("clear_top") is not None:
        clear = dict(t=x["clear_top"] or 0, b=x["clear_bottom"] or 0, l=x["clear_left"] or 0, r=x["clear_right"] or 0)
    src = "%s %s" % (x.get("source") or "", ("p." + str(x["page"])) if x.get("page") else "")
    if m.startswith("GS2110"):
        add("三菱", "hmi", "人機", m, 272, 214, 56, "door", "partial", src, "門後深度約 50 未確認",
            cutout=dict(shape="rect", w=258, h=200), base=dict(W=258, H=200, D=50), heatW=H("GS2110-WTBD-N"), clear=dict(t=10, b=10, l=10, r=10))
    elif m.startswith("FX5U"):
        add("三菱", "plc", "PLC iQ-F", m, 285, 90, 83, "din", "ok", src, "50 mm 是整組 PLC 對其他設備", clear=clear, heatW=H("FX5U-80MT/ES"),
            holes=dict(px=258, py=80, d=4.5))
    elif m.startswith("FX5-16EX"):
        add("三菱", "plcio", "PLC iQ-F", m, 40, 90, 83, "din", "ok", src, "發熱已含在 FX5U 45 W 內", clear=clear, heatW=0)
    elif m.endswith("-ADP"):
        add("三菱", "plcio", "PLC iQ-F", m, 17.6, 106, 89.1, "din", "ok", src, "裝在 CPU 左側", clear=clear, heatW=0)
    elif m == "R35B":
        add("三菱", "plc", "PLC iQ-R", m, 245, 101, 32.5, "screw", "partial", src, "5 槽主基板；模組直接放在基板上", clear=dict(t=30, b=30, l=0, r=0), holes=dict(px=224.5, py=80, d=4.5), heatW=0, isBase=True)
    elif m == "R61P":
        add("三菱", "plc", "PLC iQ-R", m, 54.6, 106, 110, "module", "partial", src, "裝在基板電源槽", heatW=H("R61P"))
    elif m == "R04ENCPU":
        add("三菱", "plc", "PLC iQ-R", m, 56, 106, 110, "module", "partial", src, "裝在基板 CPU 槽", heatW=H("R04ENCPU"))
    elif m.startswith("MR-J4"):
        add("三菱", "servo", "伺服驅動器", m, 90, 168, 195, "screw", "ok", src, "2 台以上：上 100、下 40、單台間 10", clear=clear,
            holes=dict(px=78, py=156, d=5), heatW=H("MR-J4-200A"))
    elif m.startswith("FR-E840"):
        k = m[:12]
        pitch = {108: (96, 118), 140: (128, 138), 220: (208, 138)}[int(x["W"])]
        add("三菱", "vfd", "變頻器", m, x["W"], x["H"], x["D"], "screw", "ok", src, "垂直安裝；40 °C 以下可並排", clear=clear,
            holes=dict(px=pitch[0], py=pitch[1], d=5), heatW=H(k))

# ---------- 施耐德 / OMRON / 其他（第一批） ----------
for x in L("others"):
    m = x["model"]; n = x.get("note") or ""; W, Hh, D = x.get("W"), x.get("H"), x.get("D")
    src = x.get("source") or ""
    if m.startswith("A9F74"):
        pol = int(m[5]); amp = int(m[6:8])
        hw = (2.1 if amp <= 16 else 5.6 if amp >= 63 else None)
        add("施耐德", "mcb", "微型斷路器", m, W, Hh, D, "din", "ok", src, "iC60N %dP C%dA" % (pol, amp), name="iC60N %dP C%dA" % (pol, amp),
            heatW=(round(hw * pol, 1) if hw else None))
    elif m == "EZC100F3100":
        add("施耐德", "mccb", "塑殼斷路器", m, W, Hh, D, "screw", "partial", src, "孔距未確認", name="EasyPact 3P 100A")
    elif m in ("LC1D09M7", "LC1D18M7", "LC1D32M7", "LC1D95M7"):
        add("施耐德", "contactor", "接觸器", m, W, Hh, D, "din", st(n), src, n[:40], heatW=heat.get(m))
    elif m.startswith("LR3D"):
        add("施耐德", "overload", "積熱電驛", m, W, Hh, D, "din", "ok", src, "掛在接觸器下方；通常用組合件", heatW=None)
    elif "+LR3D" in m:
        add("施耐德", "contactor", "接觸器+積熱", m, W, Hh, D, "din", "ok", src, "接觸器下方直掛積熱", heatW=heat.get(m.split("+")[0]),
            railY=(85 / 2 if m.startswith("LC1D32") else 77 / 2))
    elif m.startswith("LAD9R1V"):
        add("施耐德", "contactor", "正逆轉接觸器", "LC1D09 正逆轉組（含 LAD9R1V）", 90, 77, 86, "din", "ok", src, "兩台 LC1D09＋正逆轉套件", heatW=7.2)
    elif m.startswith("G2R-2"):
        add("OMRON", "relay", "繼電器", "G2R-2-SN DC24(S)＋P2RFZ-08-E", W, Hh, D, "din", "partial", src, "深度取 70.5（範圍 62–70.5）", heatW=H("G2R-2 DC24"))
    elif m.startswith("K8AK"):
        add("OMRON", "phase", "相序電驛", m, W, Hh, D, "din", "ok", src, "", heatW=H("K8AK-PH1"))
    elif m.startswith("777301"):
        add("PILZ", "safety", "安全繼電器", "777301 PNOZ X2.8P", W, Hh, D, "din", "ok", src, "", heatW=2.5)
    elif m.startswith("FN2010"):
        add("Schaffner", "filter", "雜訊濾波器", m, W, Hh, D, "screw", "partial", src, "字母對應未確認", heatW=None)
    elif m.startswith("AD1048-12FS"):
        add("Acro", "psu", "電源供應器", m, W, Hh, D, "din", "ok", src, "12V 48W", heatW=9.83)
    elif m.startswith("AD1048-24F"):
        pass  # 由第二批 AD1048-24FS 取代
    elif m.startswith("AD1240-24S"):
        add("Acro", "psu", "電源供應器", m, W, Hh, D, "din", "partial", src, "S 版尺寸未公開，暫用 C 版", heatW=H("AD1240-24C"))
    elif m.startswith("AD1360-24S"):
        add("Acro", "psu", "電源供應器", m, W, Hh, D, "din", "partial", src, "S 版尺寸未公開，暫用 C 版", heatW=H("AD1360-24C"))
    elif m.startswith("ABR"):
        add("—", "resistor", "煞車電阻", m, None, None, None, "screw", "missing", "", "尺寸待補")
    elif m.startswith("XZ-035"):
        add("—", "trafo", "隔離變壓器", "XZ-035 380→220V 6kVA", None, None, None, "screw", "missing", "", "訂製品，尺寸待補")
    elif m.startswith("UT 4-HESI"):
        add("Phoenix", "fuse", "保險絲座", "UT 4-HESI (5×20)", W, Hh, D, "din", "ok", src, "玻璃保險絲 5×20 用", heatW=None)
    elif m.startswith("DILM9+ZB12"):
        pass
    elif m in ("DILM17", "DILM32", "DILM95"):
        add("EATON", "contactor", "接觸器", m, W, Hh, D, "din", st(n), src, "", heatW=H(m + "-10(230V50HZ,240V60HZ)"))

# ---------- 第二批：EATON / 富士 / Acro ----------
for x in L("batch2"):
    m = x["model"]; n = x.get("note") or ""; W, Hh, D = x.get("W"), x.get("H"), x.get("D"); src = x.get("source") or ""
    if m.startswith(("NZMN3", "NZMB2", "NZMB1")):
        add("EATON", "mccb", "塑殼斷路器", m, W, Hh, D, "screw", "partial", src, "孔距未確認", heatW=heat.get(m))
    elif m.startswith("DILM9-01"):
        add("EATON", "contactor", "接觸器", "DILM9-01", W, Hh, D, "din", "ok", src, "", heatW=H("DILM9-10(230V50HZ,240V60HZ)"))
    elif m.startswith("DIULM9"):
        add("EATON", "contactor", "正逆轉接觸器", "DIULM9/21（2×DILM9＋機械連鎖）", W, Hh, D, "din", "ok", src, "", heatW=4.0)
    elif m == "ZB12":
        add("EATON", "overload", "積熱電驛", "ZB12（單體）", W, Hh, D, "din", "ok", src, "插在 DILM7–15 下方", heatW=H("ZB12-12"))
    elif m == "FAZ-XHIN11":
        add("EATON", "mcb", "輔助接點", m, W, Hh, D, "din", "ok", src, "裝在 FAZ 旁", heatW=0)
    elif m.startswith("SC-E"):
        k = "SC-E02~SC-E05 (AC線圈)" if m in ("SC-E02", "SC-E03", "SC-E04", "SC-E05") else ("SC-E1~SC-E2S (AC線圈)" if m in ("SC-E1", "SC-E2", "SC-E2S") else None)
        add("富士", "contactor", "接觸器", m, W, Hh, D, "din", "ok", src, "", heatW=heat.get(k) if k else None)
    elif m.startswith("BC63"):
        add("富士", "mcb", "微型斷路器", m, W, 77, 78, "din", "partial", src, "高 77、深 78 取自經銷商，未確認")
    elif m.startswith("BC62"):
        add("富士", "mcb", "微型斷路器", "BC62", None, None, None, "din", "missing", "", "型號待確認")
    elif m.startswith("BW"):
        add("富士", "mccb", "塑殼斷路器", m, W, Hh, D, "screw", "partial", src, "孔距未確認")
    elif m.startswith("AD1150"):
        add("Acro", "psu", "電源供應器", m, W, Hh, D, "din", "ok", src, "24V 150W", heatW=37.5)
    elif m.startswith("AD1048-24FS"):
        add("Acro", "psu", "電源供應器", m, W, Hh, D, "din", "ok", src, "24V 48W", heatW=9.83)
    elif m.startswith("AD1040"):
        add("Acro", "psu", "電源供應器", m, None, None, None, "din", "missing", "", "尺寸待補")

# FAZ：依電料表型號，用 1P/2P/3P 外形
FAZ = ["FAZ-C63/3", "FAZ-C50/3", "FAZ-C40/3", "FAZ-C32/3", "FAZ-C20/3", "FAZ-C16/3", "FAZ-C10/3", "FAZ-C6/3", "FAZ-C1/3",
       "FAZ-C16/2", "FAZ-C10/2", "FAZ-C6/2", "FAZ-C3/2", "FAZ-C6/1", "FAZ-C4/1", "FAZ-C2/1", "FAZ-C1/1"]
for m in FAZ:
    pol = int(m[-1])
    add("EATON", "mcb", "微型斷路器", m, round(17.7 * pol, 1) if pol != 3 else 54, 80, 80, "din", "ok", "Eaton 產品頁",
        "高取 80（官方高 75.5、深 80 方向不明，取大值）", heatW=(6.4 if m == "FAZ-C16/3" else None))
for m in ["ZB12-12", "ZB12-2.4", "ZB12-1.6", "ZB12-1", "ZB12-0.6", "ZB12-0.4", "ZB12-0.16"]:
    add("EATON", "contactor", "接觸器+積熱", "DILM9＋" + m, 45, 135, 88, "din", "partial", "Eaton 產品頁",
        "總高 135 是兩者相加上限，實際較矮", railY=34, heatW=round(2.0 + (6.9 if m == "ZB12-12" else 0), 1) if m == "ZB12-12" else 2.0)

# ---------- 門板零件、風扇、冷氣（第三批與門板查詢） ----------
NP = dict(model="HWNP", W=27, H=12, gap=3)
for m, name, cat, dev, D in [("YW1B-M1E20Y", "平頭按鈕 黃", "按鈕", "pb", 56.8), ("YW1B-M1E20S", "平頭按鈕 藍", "按鈕", "pb", 56.8),
                              ("YW1B-M1E10B", "平頭按鈕 黑 1a", "按鈕", "pb", 56.8), ("YW1B-M1E20B", "平頭按鈕 黑", "按鈕", "pb", 56.8),
                              ("YW1L-MF2E20Q4G", "帶燈按鈕 綠", "按鈕", "pb", 64.8), ("YW1L-MF2E20Q4S", "帶燈按鈕 藍", "按鈕", "pb", 64.8),
                              ("YW1S-2E20", "選擇開關 2 段", "選擇開關", "selector", 69.8), ("YW1S-3E20", "選擇開關 3 段", "選擇開關", "selector", 69.8),
                              ("YW1S-33E20", "選擇開關 3 段自動復歸", "選擇開關", "selector", 69.8)]:
    add("IDEC", dev, cat, m, 29, 29, D, "door", "partial", "IDEC 型錄", "底座尺寸由型錄圖面讀出，未確認", name=name,
        cutout=dict(shape="circle", d=22.3, notch=3.2), base=dict(W=30, H=41.4, D=45.8), nameplate=NP, pitch=dict(h=30, v=50))
add("IDEC", "estop", "急停", "YW1B-V4E02R", 40, 40, 78.3, "door", "partial", "IDEC 型錄", "底座尺寸由型錄圖面讀出，未確認", name="急停 Ø40",
    cutout=dict(shape="circle", d=22.3, notch=3.2), base=dict(W=30, H=41.4, D=45.8), nameplate=dict(model="HWAV-0", shape="circle", d=60, gap=0), pitch=dict(h=50, v=50))
add("TOCOS", "pot", "可變電阻", "RV24YN20S＋RV2100-24", 24.6, 24.6, 13.5, "door", "partial", "經銷商資料", "旋鈕尺寸未確認",
    cutout=dict(shape="circle", d=9.3), base=dict(W=24.6, H=24.6, D=13.5), nameplate=NP, pitch=dict(h=30, v=40))
add("PATLITE", "tower", "警示燈", "WE-302-RYG", 90, 176, 37.5, "screw", "partial", "PATLITE 型錄", "孔距未確認；裝箱頂或側面")
add("PATLITE", "buzzer", "警報喇叭", "EHS-M1HA", 166.5, 149.5, 198.2, "screw", "ok", "阿量確認型號", "支架 3-Ø9")
add("舞光", "light", "盤內照明", "LED-T5BA2DSW-9W", 600, 26, 37, "screw", "partial", "", "2 尺長度暫用 600，未確認")
for f in L("user"):
    m = f["model"]
    if m.startswith("0401-0584"):
        add("—", "switch", "網路交換器", "0401-0584 8 埠", 40, 110.6, 90.5, "din", "ok", f["source"], "")
    elif m.startswith("0401-0553"):
        add("—", "switch", "網路交換器", "0401-0553 5 埠", 25.5, 110.6, 69, "din", "ok", f["source"], "")
    elif m.startswith("LK-3011K"):
        add("—", "socket", "插座", "LK-3011K", 50, 50, 33, "screw", "ok", f["source"], "15A 125V 明插座")
    elif m.startswith("KA1238"):
        add("KAKU", "fan", "風扇", "KA1238HA2（4 吋）", 120, 120, 38.5, "door", "partial", f["source"], "開孔用一般做法 Ø114，可改",
            cutout=dict(shape="circle", d=114), holes=dict(px=104.8, py=104.8, d=4.2), heatW=0)
    elif m.startswith("KA1725"):
        add("KAKU", "fan", "風扇", "KA1725HA2（6 吋）", 172, 150, 51, "door", "partial", f["source"], "開孔 Ø147 由外形圖推定，可改",
            cutout=dict(shape="circle", d=147), holes=dict(px=162, py=None, d=4.5), heatW=0)
add("KAKU", "fan", "風扇", "KA2072HA2（8 吋）", 206, 206, 72, "door", "partial", "KAKU 型錄", "開孔 Ø195 一般做法；孔距未確認", cutout=dict(shape="circle", d=195), heatW=0)
add("KAKU", "fan", "風扇濾網", "KA-08 濾網組（8 吋）", None, None, None, "door", "missing", "", "尺寸待補")
for x in L("batch3")["parts"]:
    m = x["model"]; W, Hh, D = x.get("W"), x.get("H"), x.get("D")
    if x["brand"].startswith("町洋") and W:
        add("町洋", "terminal", "端子台", m, W, Hh, D, "din", "ok", x.get("source") or "", "每極寬；放置時填數量", per=True)
    elif x["brand"].startswith("町洋"):
        add("町洋", "terminal", "端子台", m, None, None, None, "din", "missing", "", "尺寸待補", per=True)
    elif x["brand"].startswith("天得") and "擋片" not in x["category"]:
        add("天得", "terminal", "端子台", m, None, None, None, "din", "missing", "", "尺寸待補（官網讀不到）", per=True)
    elif x["brand"].startswith("天得"):
        add("天得", "terminal", "端子台擋片", m, W, Hh, D, "din", "partial", x.get("source") or "", "經銷商資料")
    elif x["brand"] == "賀電":
        add("賀電", "terminal", "端子台", "NHT 系列", None, None, None, "din", "missing", "", "查無資料，尺寸待補", per=True)
    elif x["brand"] == "Rittal":
        dev = "ac" if "冷氣" in x["category"] else "hex"
        add("Rittal", dev, x["category"], m, W, Hh, D, "door", "partial", x.get("source") or "", "開孔依原廠鑽孔樣板，請自行填", cutout=None)
    elif x["brand"].startswith("台灣旋流") and W:
        add("台灣旋流", "ac", "電控箱冷氣", m, W, Hh, D, "door", "partial", x.get("source") or "", "外形 寬×高×深；開孔請自行填", cutout=None)
# 通用範本
add("通用", "ac", "電控箱冷氣", "盤用冷氣（自訂尺寸）", 300, 560, 180, "door", "partial", "", "範本：改成實際尺寸與開孔", cutout=dict(shape="rect", w=200, h=400))
add("通用", "hex", "熱交換器", "熱交換器（自訂尺寸）", 280, 550, 150, "door", "partial", "", "範本：改成實際尺寸與開孔", cutout=dict(shape="rect", w=200, h=400))

# 顏色群組
GROUP = dict(plc="plc", plcio="plc", hmi="plc", switch="plc", servo="drv", vfd="drv", mccb="brk", mcb="brk", fuse="brk",
             contactor="ctr", overload="ctr", relay="rly", safety="rly", phase="rly", psu="psu", trafo="psu", filter="psu",
             resistor="psu", terminal="term")
for p in PARTS:
    p["group"] = GROUP.get(p["dev"], "misc")
    if p["status"] != "missing" and (p["W"] is None or p["H"] is None):
        p["status"] = "missing"

codes = L("codes")
os.makedirs(OUT, exist_ok=True)
json.dump(dict(version=1, parts=PARTS), open(os.path.join(OUT, "parts.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("零件", len(PARTS), "缺尺寸", sum(1 for p in PARTS if p["status"] == "missing"))
