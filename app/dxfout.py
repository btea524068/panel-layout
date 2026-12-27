# -*- coding: utf-8 -*-
"""DXF 輸出（ezdxf）。預設 R2000，可選 R12；文字用 txt.shx＋chineset.shx（繁中大字體），舊版 AutoCAD 也能顯示"""
import math
import os
import ezdxf

LAYERS = {"外框": 7, "零件": 5, "線槽": 8, "DIN軌": 9, "散熱區": 30, "開孔": 1, "尺寸": 4, "文字": 7, "底座": 6, "銘牌": 2}


def _setup(version):
    ver = "R12" if version == "R12" else "R2000"
    doc = ezdxf.new(ver, setup=True)
    doc.header["$INSUNITS"] = 4 if ver != "R12" else doc.header.get("$INSUNITS", 4)
    doc.header["$DWGCODEPAGE"] = "ANSI_950"
    for name, col in LAYERS.items():
        if name not in doc.layers:
            doc.layers.add(name, color=col)
    if "CHT" not in doc.styles:
        st = doc.styles.add("CHT", font="txt.shx")
        try:
            st.dxf.bigfont = "chineset.shx"
        except Exception:  # noqa
            pass
    return doc


def _poly(msp, pts, layer, closed=True, dash=False, r12=False):
    attr = {"layer": layer}
    if dash:
        attr["linetype"] = "DASHED"
    if r12:
        msp.add_polyline2d(pts, close=closed, dxfattribs=attr)
    else:
        msp.add_lwpolyline(pts, close=closed, dxfattribs=attr)


def _text(msp, x, y, s, h, anchor="start", rot=0, layer="文字"):
    if not s:
        return
    t = msp.add_text(str(s), dxfattribs={"layer": layer, "height": max(h, 0.5), "style": "CHT", "rotation": rot})
    align = {"start": "MIDDLE_LEFT", "middle": "MIDDLE_CENTER", "end": "MIDDLE_RIGHT"}.get(anchor, "MIDDLE_LEFT")
    try:
        from ezdxf.enums import TextEntityAlignment
        t.set_placement((x, y), align=getattr(TextEntityAlignment, align))
    except Exception:  # noqa
        t.dxf.insert = (x, y)


def draw_surface(msp, sf, ox, oy, r12=False):
    H = sf["H"]

    def P(x, y):
        return (ox + x, oy + H - y)

    for p in sf["prims"]:
        k, lay = p["k"], p.get("layer", "零件")
        if k == "rect":
            x, y, w, h = p["x"], p["y"], p["w"], p["h"]
            _poly(msp, [P(x, y), P(x + w, y), P(x + w, y + h), P(x, y + h)], lay, True, p.get("dash"), r12)
        elif k == "circle":
            attr = {"layer": lay}
            if p.get("dash"):
                attr["linetype"] = "DASHED"
            msp.add_circle(P(p["cx"], p["cy"]), p["r"], dxfattribs=attr)
        elif k == "line":
            attr = {"layer": lay}
            if p.get("dash"):
                attr["linetype"] = "DASHED"
            msp.add_line(P(p["x1"], p["y1"]), P(p["x2"], p["y2"]), dxfattribs=attr)
        elif k == "text":
            _text(msp, *P(p["x"], p["y"]), s=p.get("s", ""), h=p.get("h", 3), anchor=p.get("anchor", "start"), rot=p.get("rot", 0), layer=lay)
        elif k == "dim":
            x1, y1, x2, y2, o, off = p["x1"], p["y1"], p["x2"], p["y2"], p.get("orient", "a"), p.get("off", 0)
            th = max(2.5, (sf["W"] + sf["H"]) / 400.0)
            if o == "h":
                ya = min(y1, y2) + (off or -10)
                a, b = (x1, ya), (x2, ya)
                msp.add_line(P(x1, y1), P(x1, ya), dxfattribs={"layer": "尺寸"})
                msp.add_line(P(x2, y2), P(x2, ya), dxfattribs={"layer": "尺寸"})
                val, rot = abs(x2 - x1), 0
            elif o == "v":
                xa = min(x1, x2) + (off or -10)
                a, b = (xa, y1), (xa, y2)
                msp.add_line(P(x1, y1), P(xa, y1), dxfattribs={"layer": "尺寸"})
                msp.add_line(P(x2, y2), P(xa, y2), dxfattribs={"layer": "尺寸"})
                val, rot = abs(y2 - y1), 90
            else:
                a, b = (x1, y1), (x2, y2)
                val, rot = math.hypot(x2 - x1, y2 - y1), -math.degrees(math.atan2(y2 - y1, x2 - x1))
            msp.add_line(P(*a), P(*b), dxfattribs={"layer": "尺寸"})
            for q in (a, b):
                X, Y = P(*q)
                msp.add_line((X - th * 0.4, Y - th * 0.4), (X + th * 0.4, Y + th * 0.4), dxfattribs={"layer": "尺寸"})
            mx, my = P((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
            s = ("%.1f" % val).rstrip("0").rstrip(".")
            _text(msp, mx, my + (th * 0.8 if o != "v" else 0), s, th, "middle", rot, "尺寸")
    # 開孔編號
    for q in sf.get("cutouts", []):
        X, Y = P(q["cx"], q["cy"])
        _text(msp, X + 6, Y + 6, str(q["no"]), 4, "middle", 0, "開孔")


def export_dxf(path, drawing, opt):
    """opt: version(R2000|R12), split(True=每個安裝面一個檔)"""
    version = opt.get("version", "R2000")
    r12 = version == "R12"
    files = []
    sfs = drawing.get("surfaces", [])
    if opt.get("split", True) and len(sfs) > 1:
        base, ext = os.path.splitext(path)
        for sf in sfs:
            doc = _setup(version)
            draw_surface(doc.modelspace(), sf, 0, 0, r12)
            fp = "%s_%s%s" % (base, sf["name"], ext or ".dxf")
            doc.saveas(fp)
            files.append(fp)
    else:
        doc = _setup(version)
        msp = doc.modelspace()
        ox = 0
        for sf in sfs:
            draw_surface(msp, sf, ox, 0, r12)
            _text(msp, ox, sf["H"] + 40, sf["name"], 20, "start", 0, "文字")
            ox += sf["W"] + 300
        doc.saveas(path)
        files.append(path)
    return {"files": files, "version": version}


def read_outline(path):
    """讀 DXF 正視圖外形，回傳 {W,H,paths}（mm，原點左上）"""
    doc = ezdxf.readfile(path)
    msp = doc.modelspace()
    paths = []
    for e in msp:
        t = e.dxftype()
        try:
            if t == "LINE":
                paths.append([(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
            elif t == "LWPOLYLINE":
                pts = [(p[0], p[1]) for p in e.get_points("xy")]
                if e.closed and pts:
                    pts.append(pts[0])
                paths.append(pts)
            elif t == "POLYLINE":
                pts = [(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]
                if e.is_closed and pts:
                    pts.append(pts[0])
                paths.append(pts)
            elif t in ("CIRCLE", "ARC"):
                cx, cy, r = e.dxf.center.x, e.dxf.center.y, e.dxf.radius
                a0, a1 = (0, 360) if t == "CIRCLE" else (e.dxf.start_angle, e.dxf.end_angle)
                if a1 < a0:
                    a1 += 360
                n = max(8, int((a1 - a0) / 10))
                paths.append([(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)])
        except Exception:  # noqa
            continue
    pts = [p for path in paths for p in path]
    if not pts:
        raise ValueError("DXF 裡找不到線條")
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
    W, H = x1 - x0, y1 - y0
    norm = [[(round(x - x0, 2), round(y1 - y, 2)) for x, y in path] for path in paths]
    return {"W": round(W, 2), "H": round(H, 2), "paths": norm[:2000]}
