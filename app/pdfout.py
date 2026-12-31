# -*- coding: utf-8 -*-
"""分頁 PDF 輸出（reportlab）。輸入是畫面送來的繪圖指令（exporter.js 的 buildDrawing）"""
import os
import math
import datetime
from reportlab.pdfgen import canvas
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

FONT = "CJK"
_font_ok = None

FONT_CANDIDATES = [
    (r"C:\Windows\Fonts\msjh.ttc", 0), (r"C:\Windows\Fonts\msjh.ttf", None), (r"C:\Windows\Fonts\mingliu.ttc", 0),
    (r"C:\Windows\Fonts\kaiu.ttf", None), (r"C:\Windows\Fonts\msyh.ttc", 0), (r"C:\Windows\Fonts\simsun.ttc", 0),
    (r"C:\Windows\Fonts\simhei.ttf", None), (r"C:\Windows\Fonts\mingliub.ttc", 0), (r"C:\Windows\Fonts\NotoSansTC-Regular.ttf", None),
    ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0), ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ("/System/Library/Fonts/PingFang.ttc", 0),
]


def register_font():
    global _font_ok
    if _font_ok is not None:
        return _font_ok
    for path, idx in FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                if idx is None:
                    pdfmetrics.registerFont(TTFont(FONT, path))
                else:
                    pdfmetrics.registerFont(TTFont(FONT, path, subfontIndex=idx))
                _font_ok = path
                return path
            except Exception:  # noqa
                continue
    # 電腦上找不到中文字型：用 PDF 內建的繁中字型（不內嵌，看 PDF 的程式會用自己的中文字型顯示）
    try:
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        pdfmetrics.registerFont(UnicodeCIDFont("MSung-Light"))
        _font_ok = "PDF 內建繁中字型 MSung-Light"
        return _font_ok
    except Exception:  # noqa
        pass
    _font_ok = False
    return False


def font_name():
    f = register_font()
    if not f:
        return "Helvetica"
    return "MSung-Light" if f.startswith("PDF 內建") else FONT


LAYER_STYLE = {  # 線色, 線寬 mm
    "外框": ((0.1, 0.1, 0.1), 0.5), "零件": ((0.15, 0.15, 0.2), 0.25), "線槽": ((0.35, 0.38, 0.42), 0.25),
    "DIN軌": ((0.45, 0.48, 0.52), 0.2), "散熱區": ((0.83, 0.34, 0.16), 0.18), "開孔": ((0.8, 0.1, 0.1), 0.35),
    "尺寸": ((0.1, 0.3, 0.7), 0.18), "文字": ((0.1, 0.1, 0.1), 0.2), "底座": ((0.42, 0.25, 0.63), 0.18), "銘牌": ((0.3, 0.3, 0.3), 0.2),
}


def _hex(c):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


class Page:
    """一頁：把安裝面上 region(mm) 對映到紙上 area(mm)"""

    def __init__(self, c, pw, ph, area, region, scale):
        self.c, self.pw, self.ph, self.area, self.region, self.s = c, pw, ph, area, region, scale

    def X(self, x):
        return (self.area[0] + (x - self.region[0]) * self.s) * mm

    def Y(self, y):  # 安裝面 y 向下，PDF y 向上
        return (self.ph - (self.area[1] + (y - self.region[1]) * self.s)) * mm


def _style(c, layer, dash=False):
    col, w = LAYER_STYLE.get(layer, ((0, 0, 0), 0.2))
    c.setStrokeColorRGB(*col)
    c.setLineWidth(w * mm)
    c.setDash([1.2 * mm, 0.8 * mm] if dash else [])


def _text(c, x, y, s, h, anchor="start", rot=0, fn=None, color=(0.1, 0.1, 0.1)):
    fn = fn or font_name()
    c.saveState()
    c.setFillColorRGB(*color)
    c.setFont(fn, max(h, 0.5) * 2.834645)  # mm -> pt
    c.translate(x, y)
    if rot:
        c.rotate(rot)
    w = pdfmetrics.stringWidth(s, fn, max(h, 0.5) * 2.834645)
    dx = -w if anchor == "end" else (-w / 2 if anchor == "middle" else 0)
    c.drawString(dx, -h * 2.834645 * 0.35, s)
    c.restoreState()


def draw_prims(pg, prims, min_text=1.6, layers=None):
    c = pg.c
    for p in prims:
        lay = p.get("layer", "")
        if layers and lay not in layers:
            continue
        k = p["k"]
        if k == "rect":
            _style(c, lay, p.get("dash"))
            x, y = pg.X(p["x"]), pg.Y(p["y"] + p["h"])
            if p.get("fill"):
                c.setFillColorRGB(*_hex(p["fill"]))
                c.rect(x, y, p["w"] * pg.s * mm, p["h"] * pg.s * mm, stroke=1, fill=1)
            else:
                c.rect(x, y, p["w"] * pg.s * mm, p["h"] * pg.s * mm, stroke=1, fill=0)
        elif k == "circle":
            _style(c, lay, p.get("dash"))
            if p.get("fill"):
                c.setFillColorRGB(*_hex(p["fill"]))
            c.circle(pg.X(p["cx"]), pg.Y(p["cy"]), p["r"] * pg.s * mm, stroke=1, fill=1 if p.get("fill") else 0)
        elif k == "line":
            _style(c, lay, p.get("dash"))
            c.line(pg.X(p["x1"]), pg.Y(p["y1"]), pg.X(p["x2"]), pg.Y(p["y2"]))
        elif k == "text":
            h = max(min_text, p.get("h", 3) * pg.s)
            if p.get("maxw"):
                # 字不能超出零件框：用 PDF 字型實際量寬度，放不下就縮小；縮到太小看不清就不寫
                fn = font_name()
                w1 = pdfmetrics.stringWidth(str(p.get("s", "")), fn, 2.834645) / 2.834645  # 字高 1 mm 時的寬度（mm）
                fit = p["maxw"] * pg.s / w1 if w1 > 0 else h
                if fit < min_text * 0.7:
                    continue
                h = min(h, fit)
            _text(c, pg.X(p["x"]), pg.Y(p["y"]), str(p.get("s", "")), h, p.get("anchor", "start"), p.get("rot", 0) or 0)
        elif k == "dim":
            draw_dim(pg, p, min_text)


def draw_dim(pg, p, min_text=1.6):
    c = pg.c
    _style(c, "尺寸")
    x1, y1, x2, y2, o = p["x1"], p["y1"], p["x2"], p["y2"], p.get("orient", "a")
    off = p.get("off", 0)
    if o == "h":
        val = abs(x2 - x1)
        ya = min(y1, y2) + off if off else min(y1, y2) - 10 / max(pg.s, 1e-6)
        a, b = (x1, ya), (x2, ya)
        c.line(pg.X(x1), pg.Y(y1), pg.X(x1), pg.Y(ya))
        c.line(pg.X(x2), pg.Y(y2), pg.X(x2), pg.Y(ya))
    elif o == "v":
        val = abs(y2 - y1)
        xa = min(x1, x2) + off if off else min(x1, x2) - 10 / max(pg.s, 1e-6)
        a, b = (xa, y1), (xa, y2)
        c.line(pg.X(x1), pg.Y(y1), pg.X(xa), pg.Y(y1))
        c.line(pg.X(x2), pg.Y(y2), pg.X(xa), pg.Y(y2))
    else:
        val = math.hypot(x2 - x1, y2 - y1)
        a, b = (x1, y1), (x2, y2)
    c.line(pg.X(a[0]), pg.Y(a[1]), pg.X(b[0]), pg.Y(b[1]))
    # 斜線端點
    for q in (a, b):
        X, Y = pg.X(q[0]), pg.Y(q[1])
        c.line(X - 1 * mm, Y - 1 * mm, X + 1 * mm, Y + 1 * mm)
    s = ("%.1f" % val).rstrip("0").rstrip(".")
    h = max(min_text, 2.5)
    ang = 0
    if o == "v":
        ang = 90
    elif o == "a":
        ang = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if ang > 90 or ang < -90:
            ang += 180
    mx, my = pg.X((a[0] + b[0]) / 2), pg.Y((a[1] + b[1]) / 2)
    _text(pg.c, mx, my + 1.2 * mm if o != "v" else my, s, h, "middle", ang, color=(0.1, 0.3, 0.7))


def paper_size(opt):
    w, h = opt.get("paperW", 420), opt.get("paperH", 297)
    if opt.get("landscape") == "auto":
        return max(w, h), min(w, h)
    if opt.get("landscape", True) and h > w:
        w, h = h, w
    if not opt.get("landscape", True) and w > h:
        w, h = h, w
    return w, h


TB_H = 20  # 標題欄高度 mm


def title_block(c, pw, ph, m, info, page_title, scale_txt, no, total):
    fn = font_name()
    x0, y0, w = m["l"], ph - m["b"] - TB_H, pw - m["l"] - m["r"]
    c.setDash([])
    c.setStrokeColorRGB(0, 0, 0)
    c.setLineWidth(0.35 * mm)
    c.rect(x0 * mm, (ph - (y0 + TB_H)) * mm, w * mm, TB_H * mm)
    cols = [("公司", info.get("company", "")), ("專案", info.get("name", "")), ("客戶", info.get("customer", "")),
            ("圖名", page_title), ("比例", scale_txt), ("日期", info.get("date") or datetime.date.today().isoformat()),
            ("繪製 / 審核", "%s / %s" % (info.get("drafter", ""), info.get("checker", ""))), ("版次 / 頁", "%s / %d-%d" % (info.get("rev", "A"), no, total))]
    cw = w / len(cols)
    for i, (k, v) in enumerate(cols):
        cx = x0 + i * cw
        if i:
            c.line(cx * mm, (ph - y0) * mm, cx * mm, (ph - y0 - TB_H) * mm)
        _text(c, (cx + 1.5) * mm, (ph - y0 - 4) * mm, k, 2.2, fn=fn, color=(0.35, 0.35, 0.35))
        size = 3.2
        while size > 1.8 and pdfmetrics.stringWidth(str(v), fn, size * 2.834645) > (cw - 3) * mm:
            size -= 0.2
        _text(c, (cx + 1.5) * mm, (ph - y0 - 12) * mm, str(v), size, fn=fn)


def export_pdf(path, drawing, opt):
    """opt: paperW, paperH, landscape, scaleMode(fill|margin|fixed), margins{t,b,l,r}, ratio, paging(surface|segments|tile),
    pages{layout, cutout, bom, cuts, title}, company"""
    register_font()
    pw, ph = paper_size(opt)
    base = (pw, ph)
    auto = opt.get("landscape") == "auto"
    m = dict(t=5, b=5, l=5, r=5)
    if opt.get("scaleMode") == "margin":
        m.update(opt.get("margins") or {})
    use_tb = opt.get("pages", {}).get("title", True)
    info = dict(drawing.get("project", {}))
    info["company"] = opt.get("company", "")
    jobs = []  # (title, func(page_canvas))
    pages = opt.get("pages", {})

    def area():
        bottom = m["b"] + (TB_H + 3 if use_tb else 0)
        return (m["l"], m["t"], pw - m["l"] - m["r"], ph - m["t"] - bottom)

    def fit(region, pad=1.0):
        a = area()
        # 留 6% 給尺寸線
        rw, rh = region[2] * 1.12 + 1, region[3] * 1.12 + 1
        if opt.get("scaleMode") == "fixed":
            return 1.0 / max(1, opt.get("ratio", 10))
        return min(a[2] / rw, a[3] / rh) * pad

    def scale_txt(s):
        n = 1 / s if s else 0
        return "1:%s" % (("%.1f" % n).rstrip("0").rstrip("."))

    def layout_job(sf, region, title, layers=None, extra=None):
        def run(c):
            s = fit(region)
            a = area()
            # 置中
            ox = a[0] + (a[2] - region[2] * s) / 2
            oy = a[1] + (a[3] - region[3] * s) / 2
            pg = Page(c, pw, ph, (ox, oy), region, s)
            c.saveState()
            p = c.beginPath()
            # 只畫這一段（區域外的不畫），也不超出可用範圍
            cx0, cy0 = max(a[0], ox), max(a[1], oy)
            cx1, cy1 = min(a[0] + a[2], ox + region[2] * s), min(a[1] + a[3], oy + region[3] * s)
            p.rect(cx0 * mm, (ph - cy1) * mm, (cx1 - cx0) * mm, (cy1 - cy0) * mm)
            c.clipPath(p, stroke=0, fill=0)
            draw_prims(pg, sf["prims"], layers=layers)
            if extra:
                extra(pg)
            c.restoreState()
            return scale_txt(s)
        # 方向「自動」：寬的圖用橫式、高的圖用直式
        jobs.append((title, run, ("L" if region[2] >= region[3] else "P") if auto else None))

    for sf in drawing.get("surfaces", []):
        full = (-40, -40, sf["W"] + 80, sf["H"] + 80)
        if pages.get("layout", True):
            paging = opt.get("paging", "segments")
            if paging == "tile" or opt.get("scaleMode") == "fixed":
                s = 1.0 / max(1, opt.get("ratio", 10))
                a = area()
                tw, th = a[2] / s, a[3] / s
                nx, ny = max(1, math.ceil(full[2] / tw)), max(1, math.ceil(full[3] / th))
                for j in range(ny):
                    for i in range(nx):
                        reg = (full[0] + i * tw, full[1] + j * th, tw, th)
                        layout_job(sf, reg, "%s 配置圖（%d/%d）" % (sf["name"], j * nx + i + 1, nx * ny))
            else:
                layout_job(sf, full, "%s 配置圖" % sf["name"])
                if paging == "segments" and sf.get("segments"):
                    for i, sg in enumerate(sf["segments"]):
                        y0, y1 = sg[0], sg[1]
                        x0, x1 = (sg[2], sg[3]) if len(sg) > 3 else (-30, sf["W"] + 30)
                        layout_job(sf, (x0, y0 - 10, x1 - x0, (y1 - y0) + 20), "%s 第 %d 段（%d～%d）" % (sf["name"], i + 1, y0, y1))
        if pages.get("cutout", True) and sf.get("cutouts"):
            cuts = sf["cutouts"]

            def numbers(pg, cuts=cuts):
                for q in cuts:
                    X, Y = pg.X(q["cx"]), pg.Y(q["cy"])
                    pg.c.setStrokeColorRGB(0.8, 0.1, 0.1)
                    pg.c.setFillColorRGB(1, 1, 1)
                    pg.c.circle(X + 3 * mm, Y + 3 * mm, 1.8 * mm, stroke=1, fill=1)
                    _text(pg.c, X + 3 * mm, Y + 3 * mm, str(q["no"]), 2.0, "middle", color=(0.8, 0.1, 0.1))
            layout_job(sf, full, "%s 開孔圖" % sf["name"], layers=("外框", "開孔", "尺寸"), extra=numbers)
            rows = [["編號", "位號", "型號", "開孔", "中心 X", "中心 Y"]] + [[str(q["no"]), q["tag"], q["model"], q["shape"] + (" 缺口 %.1f" % q["notch"] if q.get("notch") else ""), "%.1f" % q["cx"], "%.1f" % q["cy"]] for q in cuts]
            for t, chunk in _table_pages(rows, "%s 開孔表（座標從左上角起算，mm）" % sf["name"], ph, area, [12, 22, 40, 26, 18, 18]):
                jobs.append(t + (None,))
    if pages.get("bom", True) and drawing.get("bom"):
        rows = [["位號", "品名", "廠牌", "型號", "數量", "安裝面"]] + [[b["tags"], b.get("name") or b["cat"], b["brand"], b["model"], str(b["qty"]), b["surfaces"]] for b in drawing["bom"]]
        jobs.extend(t + (None,) for t, _ in _table_pages(rows, "零件清單", ph, area, [34, 18, 12, 26, 6, 14]))
    if pages.get("cuts", True) and drawing.get("cuts", {}).get("rows"):
        cu = drawing["cuts"]
        rows = [["安裝面", "項目", "長度 mm"]] + [[r["surface"], r["name"], "%.0f" % r["len"]] for r in cu["rows"]]
        rows += [["合計", s["name"], "%.0f（約 %d 支 2 m）" % (s["len"], s["bars2m"])] for s in cu["sum"]]
        jobs.extend(t + (None,) for t, _ in _table_pages(rows, "線槽與 DIN 軌裁切長度", ph, area, [30, 40, 30]))
    c = canvas.Canvas(path, pagesize=(pw * mm, ph * mm))
    c.setTitle(info.get("name", "盤面配置"))
    total = len(jobs)
    for i, (title, run, orient) in enumerate(jobs, 1):
        if orient == "P":
            pw, ph = min(base), max(base)
        else:
            pw, ph = base
        c.setPageSize((pw * mm, ph * mm))
        st = run(c) or "—"
        if use_tb:
            title_block(c, pw, ph, m, info, title, st, i, total)
        else:
            _text(c, m["l"] * mm, (ph - m["t"] - 3) * mm, title, 3.0)
        c.showPage()
    c.save()
    return {"path": path, "pages": total, "titles": [j[0] for j in jobs], "font": _font_ok or ""}


def _table_pages(rows, title, ph, area_fn, weights):
    """把表格切成多頁；回傳 [((title, run), rows_chunk)]"""
    a = area_fn()
    rh = 6.0
    per = max(5, int((a[3] - 12) / rh) - 1)
    head, body = rows[0], rows[1:]
    chunks = [body[i:i + per] for i in range(0, len(body), per)] or [[]]
    out = []
    for n, ch in enumerate(chunks, 1):
        t = title + ("（%d/%d）" % (n, len(chunks)) if len(chunks) > 1 else "")

        def run(c, ch=ch, t=t):
            a = area_fn()
            tot = sum(weights)
            ws = [a[2] * w / tot for w in weights]
            fn = font_name()
            _text(c, a[0] * mm, (ph - a[1] - 5) * mm, t, 4.0)
            y = a[1] + 10
            for r_i, row in enumerate([head] + ch):
                x = a[0]
                c.setDash([])
                c.setStrokeColorRGB(0.6, 0.6, 0.6)
                c.setLineWidth(0.15 * mm)
                if r_i == 0:
                    c.setFillColorRGB(0.93, 0.95, 0.97)
                    c.rect(a[0] * mm, (ph - y - rh) * mm, a[2] * mm, rh * mm, stroke=0, fill=1)
                c.line(a[0] * mm, (ph - y - rh) * mm, (a[0] + a[2]) * mm, (ph - y - rh) * mm)
                for j, cell in enumerate(row):
                    s = str(cell)
                    size = 2.8
                    while size > 1.6 and pdfmetrics.stringWidth(s, fn, size * 2.834645) > (ws[j] - 2) * mm:
                        size -= 0.2
                    if pdfmetrics.stringWidth(s, fn, size * 2.834645) > (ws[j] - 2) * mm:
                        while s and pdfmetrics.stringWidth(s + "…", fn, size * 2.834645) > (ws[j] - 2) * mm:
                            s = s[:-1]
                        s += "…"
                    _text(c, (x + 1) * mm, (ph - y - rh / 2) * mm, s, size, fn=fn)
                    x += ws[j]
                y += rh
            return "—"
        out.append(((t, run), ch))
    return out
