/* 盤面配置軟體：把安裝面轉成繪圖指令（給 PDF、DXF 共用） */
(function (G) {
  // 估計文字長度（mm）：英數字約 0.7 字高、中文約 1.05 字高（照 PDF 字型實際寬度抓寬一點）
  function textLen(t, h) { let n = 0; for (const c of String(t || '')) n += c.charCodeAt(0) < 0x2E80 ? 0.7 : 1.05; return n * h; }
  const PL = G.PL = G.PL || {};
  const r1 = PL.r1;
  // opt: { surfaces:[id], clear, base, nameplate, autoDims, holes }
  PL.buildDrawing = function (proj, opt) {
    opt = Object.assign({ clear: true, base: true, nameplate: true, autoDims: true, holes: true }, opt || {});
    const out = { project: { name: proj.name, customer: proj.customer, drafter: proj.drafter, checker: proj.checker || '', rev: proj.rev || 'A', date: proj.date || '' }, surfaces: [] };
    proj.surfaces.filter(s => !opt.surfaces || opt.surfaces.indexOf(s.id) >= 0).forEach(s => {
      const P = [], L = (k, o) => P.push(Object.assign({ k: k }, o));
      L('rect', { x: 0, y: 0, w: s.W, h: s.H, layer: '外框' });
      const isDoor = s.kind !== 'plate';
      s.items.forEach(it => {
        const r = PL.rect(it);
        if (it.kind === 'duct') {
          L('rect', { x: r.x, y: r.y, w: r.w, h: r.h, layer: '線槽', fill: '#dfe3e8' });
          const t = it.size + ' L=' + r1(it.len);
          if (it.orient === 'h') L('text', { x: r.x + r.w - 4, y: r.y + r.h / 2, s: t, h: Math.min(14, r.h * 0.45), anchor: 'end', layer: '文字' });
          else L('text', { x: r.x + r.w / 2, y: r.y + r.h - 4, s: t, h: Math.min(14, r.w * 0.45), anchor: 'start', rot: 90, layer: '文字' });
        } else if (it.kind === 'rail') {
          L('rect', { x: r.x, y: r.y, w: r.w, h: r.h, layer: 'DIN軌', fill: '#c9ced6' });
          if (it.orient === 'h') L('line', { x1: r.x, y1: r.y + r.h / 2, x2: r.x + r.w, y2: r.y + r.h / 2, layer: 'DIN軌', dash: true });
          else L('line', { x1: r.x + r.w / 2, y1: r.y, x2: r.x + r.w / 2, y2: r.y + r.h, layer: 'DIN軌', dash: true });
        } else if (it.kind === 'part') {
          if (opt.clear) PL.clearStrips(it).forEach(z => L('rect', { x: z.x, y: z.y, w: z.w, h: z.h, layer: '散熱區', dash: true }));
          if (isDoor && opt.base) { const b = PL.baseRect(it); if (b) L('rect', { x: b.x, y: b.y, w: b.w, h: b.h, layer: '底座', dash: true }); }
          const col = (PL.GROUP_COLOR[it.p.group] || PL.GROUP_COLOR.misc)[0];
          const round = isDoor && it.p.cutout && it.p.cutout.shape === 'circle' && Math.abs((it.p.W || 0) - (it.p.H || 0)) < 0.5;
          if (round) L('circle', { cx: r.x + r.w / 2, cy: r.y + r.h / 2, r: r.w / 2, layer: '零件', fill: col });
          else L('rect', { x: r.x, y: r.y, w: r.w, h: r.h, layer: '零件', fill: col });
          if (it.p.per && (it.count || 1) > 1) for (let i = 1; i < it.count; i++) {
            if (it.rot === 90 || it.rot === 270) L('line', { x1: r.x, y1: r.y + i * it.p.W, x2: r.x + r.w, y2: r.y + i * it.p.W, layer: '零件' });
            else L('line', { x1: r.x + i * it.p.W, y1: r.y, x2: r.x + i * it.p.W, y2: r.y + r.h, layer: '零件' });
          }
          if (!isDoor && opt.holes) PL.holes(it).forEach(h => L('circle', { cx: h.cx, cy: h.cy, r: h.d / 2, layer: '安裝孔' }));
          if (isDoor) {
            const k = PL.cutout(it);
            if (k && k.shape === 'circle') L('circle', { cx: k.cx, cy: k.cy, r: k.d / 2, layer: '開孔' });
            if (k && k.shape === 'rect') L('rect', { x: k.x, y: k.y, w: k.w, h: k.h, layer: '開孔' });
            if (opt.holes) PL.holes(it).forEach(h => L('circle', { cx: h.cx, cy: h.cy, r: h.d / 2, layer: '開孔' }));
            if (opt.nameplate) { const n = PL.nameplate(it); if (n && n.shape === 'rect') { L('rect', { x: n.x, y: n.y, w: n.w, h: n.h, layer: '銘牌' }); if (n.text) L('text', { x: n.x + n.w / 2, y: n.y + n.h / 2, s: n.text, h: Math.min(4, n.h * 0.5), anchor: 'middle', layer: '銘牌' }); }
              if (n && n.shape === 'circle') L('circle', { cx: n.cx, cy: n.cy, r: n.r, layer: '銘牌' }); }
          }
          // 文字：位號＋型號（字高依零件大小）
          const th = Math.max(2.5, Math.min(12, Math.min(r.w / Math.max(4, (it.tag || '').length) * 1.4, r.h * 0.25)));
          const vert = r.h > r.w * 2.2 && r.w < 40;
          // 字不能超出零件框：放不下就縮小字，再放不下就只寫位號
          if (vert) {
            const room = r.h - 6; let vh = Math.min(th, r.w * 0.6), vs = it.tag + ' ' + it.p.model;
            if (textLen(vs, vh) > room) vs = it.tag;
            if (textLen(vs, vh) > room) vh = Math.max(1.5, room / Math.max(1, textLen(vs, 1)));
            L('text', { x: r.x + r.w / 2 + vh * 0.35, y: r.y + r.h - 3, s: vs, h: vh, anchor: 'start', rot: 90, layer: '文字', maxw: room });
          } else {
            const room = r.w - 2, th2 = Math.min(th, room / Math.max(1, textLen(it.tag, 1)));
            L('text', { x: r.x + r.w / 2, y: r.y + Math.min(r.h / 2, th2 * 1.3), s: it.tag, h: th2, anchor: 'middle', layer: '文字', bold: true, maxw: room });
            const mh = Math.min(Math.max(2, th2 * 0.6), room / Math.max(1, textLen(it.p.model, 1)));
            if (r.h > th2 * 3 && mh >= 1.2) L('text', { x: r.x + r.w / 2, y: r.y + th2 * 2.5, s: it.p.model, h: mh, anchor: 'middle', layer: '文字', maxw: room });
          }
        } else if (it.kind === 'dim') {
          L('dim', { x1: it.x1, y1: it.y1, x2: it.x2, y2: it.y2, orient: it.orient || 'a', off: it.off || 0, layer: '尺寸' });
        } else if (it.kind === 'note') {
          L('text', { x: it.x, y: it.y + (it.h || 8), s: it.text, h: it.h || 8, anchor: 'start', layer: '文字' });
        }
      });
      if (opt.autoDims) {
        L('dim', { x1: 0, y1: 0, x2: s.W, y2: 0, orient: 'h', off: -Math.max(20, s.W * 0.03), layer: '尺寸' });
        L('dim', { x1: 0, y1: 0, x2: 0, y2: s.H, orient: 'v', off: -Math.max(20, s.W * 0.03), layer: '尺寸' });
        // 橫線槽位置：在右側標鏈狀尺寸
        const hd = s.items.filter(i => i.kind === 'duct' && i.orient === 'h').map(PL.rect).sort((a, b) => a.y - b.y);
        let prev = 0; const xr = s.W + Math.max(15, s.W * 0.02);
        hd.forEach(r => { if (r.y - prev > 1) L('dim', { x1: s.W, y1: prev, x2: s.W, y2: r.y, orient: 'v', off: xr - s.W, layer: '尺寸' }); prev = r.y + r.h; });
        if (hd.length && s.H - prev > 1) L('dim', { x1: s.W, y1: prev, x2: s.W, y2: s.H, orient: 'v', off: xr - s.W, layer: '尺寸' });
      }
      // 依橫線槽分段（每段一頁放大）
      const bands = s.items.filter(i => i.kind === 'duct' && i.orient === 'h' && i.len >= s.W * 0.5).map(PL.rect).sort((a, b) => a.y - b.y);
      let segs = [];
      for (let i = 0; i + 1 < bands.length; i++) { const a = bands[i], b = bands[i + 1]; if (b.y - (a.y + a.h) > 20) segs.push([r1(a.y), r1(b.y + b.h)]); }
      if (bands.length && bands[0].y > 60) segs.unshift([0, r1(bands[0].y + bands[0].h)]);
      if (bands.length && s.H - (bands[bands.length - 1].y + bands[bands.length - 1].h) > 60) segs.push([r1(bands[bands.length - 1].y), s.H]);
      const partRects = s.items.filter(i => i.kind === 'part').map(PL.rect);
      // 沒有零件的段不出頁
      segs = segs.filter(g => partRects.some(r => r.y < g[1] && r.y + r.h > g[0]));
      // 門板、側板沒有線槽時：依零件上下分群，每群一頁放大
      if (!bands.length && partRects.length) {
        const ys = partRects.map(r => [r.y, r.y + r.h, r.x, r.x + r.w]).sort((a, b) => a[0] - b[0]); const grp = [];
        ys.forEach(q => { const g = grp[grp.length - 1]; if (g && q[0] - g[1] < 150) { g[1] = Math.max(g[1], q[1]); g[2] = Math.min(g[2], q[2]); g[3] = Math.max(g[3], q[3]); } else grp.push(q.slice()); });
        // 只放大有零件的那一塊（上下、左右都留 60 mm）
        segs = grp.map(g => [r1(Math.max(0, g[0] - 60)), r1(Math.min(s.H, g[1] + 60)), r1(Math.max(-30, g[2] - 60)), r1(Math.min(s.W + 30, g[3] + 60))]).filter(g => (g[1] - g[0]) < s.H * 0.7);
      }
      // 開孔清單（門板、側板）
      const cut = []; let no = 1;
      if (isDoor) s.items.forEach(it => {
        if (it.kind !== 'part') return; const k = PL.cutout(it); if (!k) return;
        cut.push({ no: no++, tag: it.tag, model: it.p.model, shape: k.shape === 'circle' ? 'Ø' + k.d : r1(k.w) + '×' + r1(k.h), cx: r1(k.shape === 'circle' ? k.cx : k.x + k.w / 2), cy: r1(k.shape === 'circle' ? k.cy : k.y + k.h / 2), notch: k.notch || 0 });
        PL.holes(it).forEach(h => cut.push({ no: no++, tag: it.tag, model: '固定孔', shape: 'Ø' + h.d, cx: r1(h.cx), cy: r1(h.cy) }));
      });
      out.surfaces.push({ id: s.id, name: s.name, kind: s.kind, W: s.W, H: s.H, prims: P, segments: segs, cutouts: cut });
    });
    out.bom = PL.bomRows(proj); out.cuts = PL.cutList(proj); out.tags = PL.tagRows(proj);
    return out;
  };
  if (typeof module !== 'undefined') module.exports = PL;
})(typeof window !== 'undefined' ? window : globalThis);
