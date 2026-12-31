/* 盤面配置軟體：資料模型與幾何計算（不碰畫面，可單獨測試） */
(function (G) {
  const PL = G.PL = G.PL || {};
  let seq = 1;
  // 在事件處理裡要重畫面板時用：等這次事件跑完再畫，避免正在移除的輸入框又觸發一次重畫
  PL.later = function (fn) { setTimeout(fn, 0); };
  PL.uid = function () { return 'i' + Date.now().toString(36) + (seq++).toString(36); };
  const r1 = v => Math.round(v * 10) / 10;
  PL.r1 = r1;

  // ---------- 專案 ----------
  PL.newProject = function (o) {
    o = o || {};
    const enc = { W: o.W || 1300, H: o.H || 2050, D: o.D || 400, doors: o.doors || 'double', setback: 30 };
    const pW = o.plateW || enc.W - 101, pH = o.plateH || enc.H - 104;
    const surfaces = [];
    const sel = o.surfaces || { main: true, ldoor: enc.doors === 'double', rdoor: enc.doors === 'double', door: enc.doors !== 'double' };
    const offX = (enc.W - pW) / 2, offY = (enc.H - pH) / 2;
    if (sel.main !== false) surfaces.push({ id: 's_main', name: '主盤', kind: 'plate', W: pW, H: pH, mapX: 0, mapY: 0, items: [] });
    if (sel.lside) surfaces.push({ id: 's_lside', name: '左側盤', kind: 'plate', W: Math.max(200, enc.D - 101), H: pH, mapX: null, mapY: null, items: [] });
    if (sel.rside) surfaces.push({ id: 's_rside', name: '右側盤', kind: 'plate', W: Math.max(200, enc.D - 101), H: pH, mapX: null, mapY: null, items: [] });
    if (sel.door) surfaces.push({ id: 's_door', name: '門', kind: 'door', W: enc.W, H: enc.H, mapX: -offX, mapY: -offY, items: [] });
    if (sel.ldoor) surfaces.push({ id: 's_ldoor', name: '左門', kind: 'door', W: enc.W / 2, H: enc.H, mapX: -offX, mapY: -offY, items: [] });
    if (sel.rdoor) surfaces.push({ id: 's_rdoor', name: '右門', kind: 'door', W: enc.W / 2, H: enc.H, mapX: enc.W / 2 - offX, mapY: -offY, items: [] });
    if (sel.lpanel) surfaces.push({ id: 's_lpanel', name: '左側板', kind: 'side', W: enc.D, H: enc.H, mapX: null, mapY: null, items: [] });
    if (sel.rpanel) surfaces.push({ id: 's_rpanel', name: '右側板', kind: 'side', W: enc.D, H: enc.H, mapX: null, mapY: null, items: [] });
    if (sel.box) surfaces.push({ id: 's_box1', name: '操作箱 1', kind: 'box', W: o.boxW || 300, H: o.boxH || 200, mapX: null, mapY: null, items: [] });
    return {
      app: 'panel-layout', version: 1, name: o.name || '新專案', customer: o.customer || '', drafter: o.drafter || '',
      checker: '', date: o.date || '', rev: 'A', enclosure: enc, surfaces: surfaces,
      settings: {
        scheme: o.scheme || 'iec2019', dash: true, startNo: 1, perSurface: false, customCodes: {},
        checks: JSON.parse(JSON.stringify(o.checks || PL.DEFAULT_CHECKS)),
        snap: Object.assign({}, PL.DEFAULT_SNAP, o.snap || {}), show: Object.assign({}, PL.DEFAULT_SHOW, o.show || {}),
        duct: o.duct || '4565', rail: '35x7.5', heat: { ambient: 35, inside: 40, install: 'free_standing_single', altitude: 0 }
      },
      bom: [], macros: []
    };
  };

  // ---------- 零件幾何 ----------
  // 回傳本體矩形（mm，左上角座標），已考慮旋轉與數量
  PL.size = function (it) {
    if (it.kind === 'duct') { const d = PL.DUCTS[it.size] || [45, 65]; return it.orient === 'v' ? [d[0], it.len] : [it.len, d[0]]; }
    if (it.kind === 'rail') { return it.orient === 'v' ? [35, it.len] : [it.len, 35]; }
    if (it.kind === 'note') { return [Math.max(10, (it.text || '').length * (it.h || 8)), it.h || 8]; }
    if (it.kind === 'dim') { return [Math.abs(it.x2 - it.x1), Math.abs(it.y2 - it.y1)]; }
    const p = it.p || {};
    let w = (p.W || 50) * (p.per ? Math.max(1, it.count || 1) : 1), h = p.H || 50;
    if (it.rot === 90 || it.rot === 270) { const t = w; w = h; h = t; }
    return [w, h];
  };
  PL.rect = function (it) {
    if (it.kind === 'dim') return { x: Math.min(it.x1, it.x2), y: Math.min(it.y1, it.y2), w: Math.abs(it.x2 - it.x1), h: Math.abs(it.y2 - it.y1) };
    const s = PL.size(it); return { x: it.x, y: it.y, w: s[0], h: s[1] };
  };
  PL.depth = function (it) {
    if (it.kind === 'duct') return (PL.DUCTS[it.size] || [45, 65])[1];
    if (it.kind === 'rail') return (PL.RAILS[it.type || '35x7.5'] || [35, 7.5])[1];
    return (it.p && it.p.D) || 0;
  };
  // 散熱/間距值（已考慮單顆覆寫與旋轉）
  PL.clearOf = function (it) {
    if (it.kind !== 'part') return { t: 0, b: 0, l: 0, r: 0 };
    const c = it.clear || (it.p && it.p.clear) || { t: 0, b: 0, l: 0, r: 0 };
    const rot = it.rot || 0;
    if (rot === 90) return { t: c.l, r: c.t, b: c.r, l: c.b };
    if (rot === 180) return { t: c.b, r: c.l, b: c.t, l: c.r };
    if (rot === 270) return { t: c.r, r: c.b, b: c.l, l: c.t };
    return { t: c.t || 0, b: c.b || 0, l: c.l || 0, r: c.r || 0 };
  };
  PL.clearRect = function (it) {
    const r = PL.rect(it), c = PL.clearOf(it);
    return { x: r.x - c.l, y: r.y - c.t, w: r.w + c.l + c.r, h: r.h + c.t + c.b };
  };
  // 四條散熱帶（只算本體正上/下/左/右）
  PL.clearStrips = function (it) {
    const r = PL.rect(it), c = PL.clearOf(it), s = [];
    if (c.t > 0) s.push({ side: 't', need: c.t, x: r.x, y: r.y - c.t, w: r.w, h: c.t });
    if (c.b > 0) s.push({ side: 'b', need: c.b, x: r.x, y: r.y + r.h, w: r.w, h: c.b });
    if (c.l > 0) s.push({ side: 'l', need: c.l, x: r.x - c.l, y: r.y, w: c.l, h: r.h });
    if (c.r > 0) s.push({ side: 'r', need: c.r, x: r.x + r.w, y: r.y, w: c.r, h: r.h });
    return s;
  };
  PL.center = function (it) { const r = PL.rect(it); return [r.x + r.w / 2, r.y + r.h / 2]; };
  // 門板零件：門後底座矩形（以本體中心為中心）
  PL.baseRect = function (it) {
    const b = it.p && it.p.base; if (!b) return null;
    const c = PL.center(it); let w = b.W, h = b.H;
    if (it.rot === 90 || it.rot === 270) { const t = w; w = h; h = t; }
    return { x: c[0] - w / 2, y: c[1] - h / 2, w: w, h: h, D: b.D || 0 };
  };
  // 銘牌（勾選才有）
  PL.nameplate = function (it) {
    const n = it.p && it.p.nameplate; if (!n || !(it.np && it.np.on)) return null;
    const c = PL.center(it), r = PL.rect(it);
    if (n.shape === 'circle') return { shape: 'circle', cx: c[0], cy: c[1], r: n.d / 2, x: c[0] - n.d / 2, y: c[1] - n.d / 2, w: n.d, h: n.d, model: n.model };
    const gap = n.gap == null ? 3 : n.gap;
    return { shape: 'rect', x: c[0] - n.W / 2, y: r.y - gap - n.H, w: n.W, h: n.H, model: n.model, text: (it.np && it.np.text) || it.desc || '' };
  };
  // 開孔（門板、側板零件）
  PL.cutout = function (it) {
    const k = it.p && it.p.cutout; if (!k) return null;
    const c = PL.center(it);
    if (k.shape === 'circle') return { shape: 'circle', cx: c[0], cy: c[1], d: k.d, notch: k.notch || 0 };
    let w = k.w, h = k.h; if (it.rot === 90 || it.rot === 270) { const t = w; w = h; h = t; }
    return { shape: 'rect', x: c[0] - w / 2, y: c[1] - h / 2, w: w, h: h };
  };
  PL.holes = function (it) {
    const h = it.p && it.p.holes; if (!h || !h.px) return [];
    const c = PL.center(it); let px = h.px, py = h.py || 0;
    if (it.rot === 90 || it.rot === 270) { const t = px; px = py; py = t; }
    const out = [];
    if (py) { [[-1, -1], [1, -1], [-1, 1], [1, 1]].forEach(s => out.push({ cx: c[0] + s[0] * px / 2, cy: c[1] + s[1] * py / 2, d: h.d || 5 })); }
    else { [-1, 1].forEach(s => out.push({ cx: c[0] + s * px / 2, cy: c[1], d: h.d || 5 })); }
    return out;
  };
  // DIN 軌中心到零件上緣的距離
  PL.railOffset = function (it) {
    const p = it.p || {}; let ro = p.railY != null ? p.railY : (p.H || 0) / 2;
    if (it.rot === 90 || it.rot === 270) ro = (p.W || 0) / 2;
    return ro;
  };

  // ---------- 矩形工具 ----------
  PL.hit = function (a, b, tol) { tol = tol || 0; return a.x < b.x + b.w - tol && b.x < a.x + a.w - tol && a.y < b.y + b.h - tol && b.y < a.y + a.h - tol; };
  PL.inter = function (a, b) {
    const x = Math.max(a.x, b.x), y = Math.max(a.y, b.y), x2 = Math.min(a.x + a.w, b.x + b.w), y2 = Math.min(a.y + a.h, b.y + b.h);
    return (x2 > x && y2 > y) ? { x: x, y: y, w: x2 - x, h: y2 - y } : null;
  };
  // 兩矩形間的距離（各軸），重疊時為負
  PL.gapXY = function (a, b) {
    const gx = Math.max(b.x - (a.x + a.w), a.x - (b.x + b.w));
    const gy = Math.max(b.y - (a.y + a.h), a.y - (b.y + b.h));
    return [gx, gy];
  };
  // 兩矩形最近距離與最近點對
  PL.nearest = function (a, b) {
    const ax = clampIv(a.x, a.x + a.w, b.x, b.x + b.w), ay = clampIv(a.y, a.y + a.h, b.y, b.y + b.h);
    return { p1: [ax[0], ay[0]], p2: [ax[1], ay[1]], dx: Math.abs(ax[1] - ax[0]), dy: Math.abs(ay[1] - ay[0]) };
  };
  function clampIv(a0, a1, b0, b1) {
    if (a1 <= b0) return [a1, b0];
    if (b1 <= a0) return [a0, b1];
    const m = (Math.max(a0, b0) + Math.min(a1, b1)) / 2; return [m, m];
  }

  // ---------- 位號 ----------
  PL.codeFor = function (proj, dev) {
    const s = proj.settings.scheme, d = PL.DEVICES[dev] || PL.DEVICES.misc;
    if (s === 'custom') return (proj.settings.customCodes || {})[dev] || d.iec2019;
    return d[s] || d.iec2019;
  };
  PL.tagPrefix = function (proj, dev) {
    const sc = PL.SCHEMES.find(x => x.id === proj.settings.scheme) || PL.SCHEMES[0];
    const dash = proj.settings.dash != null ? proj.settings.dash : sc.dash;
    return (dash && proj.settings.scheme !== 'tw' ? '-' : '') + PL.codeFor(proj, dev);
  };
  PL.allParts = function (proj) { const a = []; proj.surfaces.forEach(s => s.items.forEach(it => { if (it.kind === 'part') a.push([s, it]); })); return a; };
  PL.nextTag = function (proj, dev, surface) {
    const pre = PL.tagPrefix(proj, dev); let max = (proj.settings.startNo || 1) - 1;
    const pool = proj.settings.perSurface && surface ? surface.items.map(it => [surface, it]) : PL.allParts(proj);
    pool.forEach(([s, it]) => {
      if (!it.tag || it.tag.indexOf(pre) !== 0) return;
      const m = /^(\d+)/.exec(it.tag.slice(pre.length)); if (m) max = Math.max(max, +m[1]);
    });
    return pre + (max + 1);
  };
  // 依安裝面、由上而下由左而右重新編號
  PL.renumber = function (proj) {
    const counters = {};
    proj.surfaces.forEach(s => {
      if (proj.settings.perSurface) Object.keys(counters).forEach(k => delete counters[k]);
      const parts = s.items.filter(it => it.kind === 'part').slice().sort((a, b) => (Math.round(a.y / 50) - Math.round(b.y / 50)) || (a.x - b.x));
      parts.forEach(it => {
        const pre = PL.tagPrefix(proj, it.p.dev);
        counters[pre] = (counters[pre] || (proj.settings.startNo || 1) - 1) + 1;
        it.tag = pre + counters[pre];
      });
    });
  };

  // ---------- 建立項目 ----------
  PL.makePart = function (proj, surface, part, x, y) {
    const it = { id: PL.uid(), kind: 'part', pid: part.id, p: JSON.parse(JSON.stringify(part)), x: r1(x), y: r1(y), rot: 0, count: part.per ? 10 : 1,
      tag: '', desc: '', locked: false, clear: null, np: { on: !!part.nameplate && surface.kind !== 'plate', text: '' } };
    it.tag = PL.nextTag(proj, part.dev, surface);
    return it;
  };
  PL.makeDuct = function (size, orient, x, y, len) { return { id: PL.uid(), kind: 'duct', size: size || '4565', orient: orient || 'h', x: r1(x), y: r1(y), len: r1(len || 500) }; };
  PL.makeRail = function (orient, x, y, len) { return { id: PL.uid(), kind: 'rail', type: '35x7.5', orient: orient || 'h', x: r1(x), y: r1(y), len: r1(len || 500) }; };

  // ---------- 對齊、均分、陣列、排緊 ----------
  PL.align = function (items, mode) {
    if (items.length < 2) return;
    const rs = items.map(PL.rect);
    const minX = Math.min.apply(null, rs.map(r => r.x)), maxX = Math.max.apply(null, rs.map(r => r.x + r.w));
    const minY = Math.min.apply(null, rs.map(r => r.y)), maxY = Math.max.apply(null, rs.map(r => r.y + r.h));
    items.forEach((it, i) => {
      const r = rs[i];
      if (mode === 'left') it.x = minX; if (mode === 'right') it.x = r1(maxX - r.w);
      if (mode === 'top') it.y = minY; if (mode === 'bottom') it.y = r1(maxY - r.h);
      if (mode === 'hcenter') it.x = r1((minX + maxX) / 2 - r.w / 2);
      if (mode === 'vcenter') it.y = r1((minY + maxY) / 2 - r.h / 2);
    });
  };
  PL.distribute = function (items, axis) {
    if (items.length < 3) return;
    const k = axis === 'h' ? 'x' : 'y', wk = axis === 'h' ? 'w' : 'h';
    const arr = items.map(it => [it, PL.rect(it)]).sort((a, b) => a[1][k] - b[1][k]);
    const first = arr[0][1], last = arr[arr.length - 1][1];
    const total = arr.reduce((s, a) => s + a[1][wk], 0);
    const gap = ((last[k] + last[wk]) - first[k] - total) / (arr.length - 1);
    let pos = first[k];
    arr.forEach(a => { a[0][k] = r1(pos); pos += a[1][wk] + gap; });
  };
  PL.arrayCopy = function (proj, surface, items, n, dx, dy) {
    const out = [];
    for (let i = 1; i < n; i++) items.forEach(it => {
      const c = JSON.parse(JSON.stringify(it)); c.id = PL.uid(); c.x = r1(it.x + dx * i); c.y = r1(it.y + dy * i);
      if (c.kind === 'part') c.tag = PL.nextTag(proj, c.p.dev, surface);
      surface.items.push(c); out.push(c);
    });
    return out;
  };
  // 排緊：同一排零件由最左邊開始，依間距排在一起（考慮散熱左右間距）
  PL.pack = function (items, gap, useClear) {
    const arr = items.filter(it => it.kind === 'part').sort((a, b) => a.x - b.x);
    if (arr.length < 2) return;
    let x = PL.rect(arr[0]).x + PL.rect(arr[0]).w;
    for (let i = 1; i < arr.length; i++) {
      const prev = PL.clearOf(arr[i - 1]), cur = PL.clearOf(arr[i]);
      // DIN 軌上的模組（斷路器、繼電器等）本來就並排靠緊；其他零件留零件間距
      const din = arr[i - 1].p.mount === 'din' && arr[i].p.mount === 'din';
      const need = Math.max(din ? 0 : gap, useClear ? Math.max(prev.r, cur.l) : 0);
      arr[i].x = r1(x + need); x = arr[i].x + PL.rect(arr[i]).w;
    }
  };

  // ---------- 量測 ----------
  PL.measurePoints = function (p1, p2) {
    const dx = p2[0] - p1[0], dy = p2[1] - p1[1];
    return { dx: r1(Math.abs(dx)), dy: r1(Math.abs(dy)), dist: r1(Math.hypot(dx, dy)), ang: r1(Math.abs(Math.atan2(Math.abs(dy), Math.abs(dx)) * 180 / Math.PI)), p1: p1, p2: p2 };
  };
  PL.measureItems = function (a, b, mode) {
    if (mode === 'center') { const m = PL.measurePoints(PL.center(a), PL.center(b)); m.dz = r1(Math.abs(PL.depth(a) - PL.depth(b))); return m; }
    const n = PL.nearest(PL.rect(a), PL.rect(b));
    const m = PL.measurePoints(n.p1, n.p2); m.dz = r1(Math.abs(PL.depth(a) - PL.depth(b))); return m;
  };

  // ---------- 空間使用率 ----------
  PL.usage = function (surface) {
    const total = surface.W * surface.H; let used = 0;
    surface.items.forEach(it => { if (it.kind === 'part' || it.kind === 'duct') { const r = PL.rect(it); const c = PL.inter(r, { x: 0, y: 0, w: surface.W, h: surface.H }); if (c) used += c.w * c.h; } });
    // 線槽之間可放零件的區域才算可用：用總面積扣線槽，再看零件佔多少
    let ductArea = 0, partArea = 0;
    surface.items.forEach(it => { const r = PL.rect(it); const c = PL.inter(r, { x: 0, y: 0, w: surface.W, h: surface.H }); if (!c) return; if (it.kind === 'duct') ductArea += c.w * c.h; else if (it.kind === 'part') { const z = PL.clearRect(it); const cc = PL.inter(z, { x: 0, y: 0, w: surface.W, h: surface.H }); partArea += cc ? cc.w * cc.h : 0; } });
    const usable = Math.max(1, total - ductArea);
    return { total: total, usable: usable, parts: partArea, pct: Math.min(100, Math.round(partArea / usable * 1000) / 10) };
  };

  // ---------- 線槽、DIN 軌長度 ----------
  PL.cutList = function (proj) {
    const rows = [], sum = {};
    proj.surfaces.forEach(s => s.items.forEach(it => {
      if (it.kind !== 'duct' && it.kind !== 'rail') return;
      const name = it.kind === 'duct' ? '線槽 ' + it.size : 'DIN 軌 ' + (it.type || '35x7.5');
      rows.push({ surface: s.name, name: name, len: it.len });
      sum[name] = (sum[name] || 0) + it.len;
    }));
    return { rows: rows, sum: Object.keys(sum).map(k => ({ name: k, len: r1(sum[k]), bars2m: Math.ceil(sum[k] / 2000) })) };
  };

  // ---------- 零件清單（BOM） ----------
  PL.bomRows = function (proj) {
    const map = {};
    PL.allParts(proj).forEach(([s, it]) => {
      const key = it.p.brand + '|' + it.p.model;
      const m = map[key] || (map[key] = { brand: it.p.brand, model: it.p.model, cat: it.p.cat, name: it.p.name || '', qty: 0, tags: [], surfaces: {} });
      m.qty += it.p.per ? (it.count || 1) : 1; m.tags.push(it.tag); m.surfaces[s.name] = 1;
    });
    return Object.keys(map).map(k => { const m = map[k]; return Object.assign(m, { tags: m.tags.join(', '), surfaces: Object.keys(m.surfaces).join('、') }); })
      .sort((a, b) => (a.tags > b.tags ? 1 : -1));
  };
  PL.tagRows = function (proj) {
    return PL.allParts(proj).map(([s, it]) => ({ tag: it.tag, model: it.p.model, desc: it.desc || it.p.name || it.p.cat, surface: s.name }))
      .sort((a, b) => (a.tag > b.tag ? 1 : a.tag < b.tag ? -1 : 0));
  };
  // 待放零件：BOM 匯入的數量減掉已放的
  PL.unplaced = function (proj) {
    const placed = {};
    PL.allParts(proj).forEach(([s, it]) => { const k = norm(it.p.model); placed[k] = (placed[k] || 0) + (it.p.per ? 1 : 1); });
    return (proj.bom || []).map(b => {
      const k = norm(b.model), used = Math.min(b.qty, placed[k] || 0); placed[k] = (placed[k] || 0) - used;
      return Object.assign({}, b, { placed: used, left: b.qty - used });
    });
  };
  function norm(s) { return String(s || '').toUpperCase().replace(/[\s\-_/]/g, ''); }
  PL.normModel = norm;
  PL.findPart = function (lib, model) {
    const k = norm(model); if (!k) return null;
    return lib.find(p => norm(p.model) === k) || lib.find(p => norm(p.model).indexOf(k) === 0) || lib.find(p => k.indexOf(norm(p.model)) === 0 && norm(p.model).length >= 5) || null;
  };

  // ---------- 發熱量估算（IEC TR 60890 有效面積、Rittal 公式） ----------
  PL.AREA = {
    free_standing_single: { zh: '單台落地（四面空）', f: (W, H, D) => 1.8 * H * (W + D) + 1.4 * W * D },
    wall_mounted_single: { zh: '單台靠牆', f: (W, H, D) => 1.4 * W * (H + D) + 1.8 * D * H },
    row_end_free_standing: { zh: '並排最外側（落地）', f: (W, H, D) => 1.4 * D * (H + W) + 1.8 * W * H },
    row_end_wall_mounted: { zh: '並排最外側（靠牆）', f: (W, H, D) => 1.4 * H * (W + D) + 1.4 * W * D },
    row_middle_free_standing: { zh: '並排中間（落地）', f: (W, H, D) => 1.8 * W * H + 1.4 * W * D + D * H },
    row_middle_wall_mounted: { zh: '並排中間（靠牆）', f: (W, H, D) => 1.4 * W * (H + D) + D * H },
    row_middle_wall_roof: { zh: '並排中間（靠牆、頂部被蓋）', f: (W, H, D) => 1.4 * W * H + 0.7 * W * D + D * H }
  };
  PL.heat = function (proj) {
    const h = proj.settings.heat || {}, e = proj.enclosure;
    const k = 5.5; // W/m²K 鋼板（Rittal）
    let P = 0, unknown = [];
    PL.allParts(proj).forEach(([s, it]) => {
      if (it.heatW != null) { P += +it.heatW; return; }
      if (it.p.heatW != null) P += it.p.heatW * (it.p.per ? 0 : 1);
      else if (['vfd', 'servo', 'psu', 'plc', 'contactor', 'mccb', 'mcb', 'trafo', 'hmi', 'relay', 'safety', 'phase', 'switch'].indexOf(it.p.dev) >= 0) unknown.push(it.tag + ' ' + it.p.model);
    });
    const A = (PL.AREA[h.install] || PL.AREA.free_standing_single).f(e.W / 1000, e.H / 1000, e.D / 1000);
    const Ti = h.inside || 40, Tu = h.ambient || 35, dT = Ti - Tu;
    const alt = h.altitude || 0, f = alt < 100 ? 3.1 : alt < 250 ? 3.2 : alt < 500 ? 3.3 : alt < 750 ? 3.4 : 3.5;
    const Qs = k * A * dT; // 箱體自然散熱
    const res = { P: r1(P), A: Math.round(A * 100) / 100, k: k, Ti: Ti, Tu: Tu, Qs: r1(Qs), unknown: unknown, f: f };
    if (dT <= 0) { res.need = 'ac'; res.Qk = r1(P - k * A * (Ti - Tu)); res.msg = '外氣比盤內允許溫度高，風扇沒用，要裝冷氣：冷氣能力至少 ' + res.Qk + ' W'; }
    else if (P <= Qs) { res.need = 'none'; res.msg = '箱體自然散熱 ' + res.Qs + ' W 夠用，不用另外裝風扇'; }
    else { res.need = 'fan'; res.V = r1(f * (P - Qs) / dT); res.msg = '需要風扇：風量至少 ' + res.V + ' m³/h（或改裝冷氣 ' + r1(P - Qs) + ' W）'; }
    return res;
  };

  // ---------- 復原 ----------
  PL.History = function (limit) { this.stack = []; this.redo = []; this.limit = limit || 100; };
  PL.History.prototype.push = function (snap) { this.stack.push(snap); if (this.stack.length > this.limit) this.stack.shift(); this.redo = []; };
  PL.History.prototype.undo = function (cur) { if (!this.stack.length) return null; this.redo.push(cur); return this.stack.pop(); };
  PL.History.prototype.redoOne = function (cur) { if (!this.redo.length) return null; this.stack.push(cur); return this.redo.pop(); };

  if (typeof module !== 'undefined') module.exports = PL;
})(typeof window !== 'undefined' ? window : globalThis);
