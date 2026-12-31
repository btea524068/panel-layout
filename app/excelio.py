# -*- coding: utf-8 -*-
"""Excel：零件清單匯出、料單匯入（待放零件）、零件庫匯入匯出"""
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

HEAD_FILL = PatternFill("solid", fgColor="EEF1F5")
LIB_COLS = [("brand", "廠牌"), ("cat", "分類"), ("dev", "種類代碼"), ("model", "型號"), ("name", "名稱"), ("W", "寬W"), ("H", "高H"), ("D", "深D"),
            ("mount", "安裝(din/screw/door)"), ("heatW", "發熱W"), ("source", "資料來源"), ("note", "備註"), ("status", "狀態")]


def _sheet(ws, head, rows, widths=None):
    ws.append(head)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = HEAD_FILL
    for r in rows:
        ws.append(r)
    for i, w in enumerate(widths or [], 1):
        ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = w
    ws.freeze_panes = "A2"


def export_bom(path, bom, tags, project):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "零件清單"
    _sheet(ws, ["位號", "品名", "廠牌", "型號", "數量", "安裝面"],
           [[b["tags"], b.get("name") or b["cat"], b["brand"], b["model"], b["qty"], b["surfaces"]] for b in bom], [40, 20, 12, 30, 8, 16])
    for row in ws.iter_rows(min_row=2):
        row[0].alignment = Alignment(wrap_text=True, vertical="top")
    ws2 = wb.create_sheet("位號")
    _sheet(ws2, ["位號", "型號", "說明", "安裝面"], [[t["tag"], t["model"], t["desc"], t["surface"]] for t in tags], [14, 30, 24, 14])
    ws3 = wb.create_sheet("專案")
    for k, v in [("專案", project.get("name", "")), ("客戶", project.get("customer", "")), ("繪製", project.get("drafter", ""))]:
        ws3.append([k, v])
    wb.save(path)
    return path


def export_tags_csv(path, tags):
    import csv
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["位號", "型號", "說明", "安裝面"])
        for t in tags:
            w.writerow([t["tag"], t["model"], t["desc"], t["surface"]])
    return path


def _find_cols(ws, names):
    for r in range(1, min(ws.max_row, 15) + 1):
        vals = [str(c.value or "").strip() for c in ws[r]]
        hit = {}
        for key, cands in names.items():
            # 依別名的先後順序找：例如「說明」和「品名」都有時用「說明」
            for c in cands:
                idx = [i for i, v in enumerate(vals) if c.lower() in v.lower()]
                if idx:
                    hit[key] = idx[0]
                    break
        if "model" in hit:
            return r, hit
    return 0, {}


def import_bom(path):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        hr, cols = _find_cols(ws, {"model": ["型號", "model", "品號", "料號"], "qty": ["數量", "qty", "數"], "tag": ["位號", "tag"], "desc": ["說明", "品名", "名稱"]})
        start = hr + 1 if hr else 1
        mc, qc = cols.get("model", 0), cols.get("qty", 1 if not hr else None)
        for row in ws.iter_rows(min_row=start, values_only=True):
            if not row or mc >= len(row) or row[mc] in (None, ""):
                continue
            model = str(row[mc]).strip()
            qty = 1
            if qc is not None and qc < len(row) and row[qc] not in (None, ""):
                try:
                    qty = int(float(row[qc]))
                except (TypeError, ValueError):
                    qty = 1
            desc = str(row[cols["desc"]]).strip() if "desc" in cols and cols["desc"] < len(row) and row[cols["desc"]] else ""
            out.append({"model": model, "qty": max(1, qty), "desc": desc})
        if out:
            break
    return out


def export_library(path, parts):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "零件庫"
    _sheet(ws, [c[1] for c in LIB_COLS], [[p.get(k) for k, _ in LIB_COLS] for p in parts], [12, 14, 10, 30, 20, 8, 8, 8, 18, 8, 30, 30, 8])
    wb.save(path)
    return path


def import_library(path):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    head = [str(h or "").strip() for h in rows[0]]
    idx = {}
    for k, zh in LIB_COLS:
        for i, h in enumerate(head):
            if h == zh or h.lower() == k.lower() or (zh[:2] in h and k not in idx):
                idx.setdefault(k, i)
    out = []
    for r in rows[1:]:
        if not r or "model" not in idx or r[idx["model"]] in (None, ""):
            continue
        p = {}
        for k, i in idx.items():
            v = r[i] if i < len(r) else None
            if k in ("W", "H", "D", "heatW"):
                try:
                    v = float(v) if v not in (None, "") else None
                except (TypeError, ValueError):
                    v = None
            p[k] = v if v is not None else ("" if k not in ("W", "H", "D", "heatW") else None)
        p["mount"] = (p.get("mount") or "din").split("(")[0].strip() or "din"
        p["dev"] = p.get("dev") or "misc"
        out.append(p)
    return out
