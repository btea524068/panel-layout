/* 盤面配置軟體：吸附（DIN 軌、線槽、零件邊緣、間距框、格點） */
(function (G) {
  const PL = G.PL = G.PL || {};
  // it：正在移動的項目（x,y 已是未吸附位置）；others：同一安裝面其他項目；tol：吸附距離 mm
  PL.snapItem = function (proj, surface, it, others, tol, opt) {
    const S = Object.assign({}, proj.settings.snap, opt || {}), C = proj.settings.checks;
    const r = PL.rect(it), guides = [];
    let bestX = null, bestY = null;
    const tryX = (x, why, g) => { const d = Math.abs(x - it.x); if (d <= tol && (!bestX || d < bestX.d)) bestX = { v: x, d: d, why: why, g: g }; };
    const tryY = (y, why, g) => { const d = Math.abs(y - it.y); if (d <= tol && (!bestY || d < bestY.d)) bestY = { v: y, d: d, why: why, g: g }; };
    const isPart = it.kind === 'part';
    const ductGap = C.ductGap.on ? C.ductGap.v : 0, gap = C.partGap.on ? C.partGap.v : 0;
    const myC = PL.clearOf(it);
    // 安裝面邊緣
    tryX(0, '邊緣'); tryX(surface.W - r.w, '邊緣'); tryY(0, '邊緣'); tryY(surface.H - r.h, '邊緣');
    others.forEach(o => {
      if (o === it || o.kind === 'dim' || o.kind === 'note') return;
      const q = PL.rect(o);
      if (o.kind === 'rail' && S.rail && isPart && it.p.mount === 'din' && o.orient === 'h') {
        const ro = PL.railOffset(it), cy = q.y + q.h / 2;
        if (r.x + r.w > q.x && r.x < q.x + q.w) tryY(cy - ro, 'DIN 軌', { y: cy });
      }
      if (o.kind === 'rail' && S.rail && isPart && it.p.mount === 'din' && o.orient === 'v') {
        const cx = q.x + q.w / 2; if (r.y + r.h > q.y && r.y < q.y + q.h) tryX(cx - r.w / 2, 'DIN 軌', { x: cx });
      }
      if (o.kind === 'duct' && S.duct) {
        const g = isPart ? ductGap : 0;
        if (r.x + r.w > q.x && r.x < q.x + q.w) { tryY(q.y + q.h + g, '線槽', { y: q.y + q.h }); tryY(q.y - r.h - g, '線槽', { y: q.y }); }
        if (r.y + r.h > q.y && r.y < q.y + q.h) { tryX(q.x + q.w + g, '線槽', { x: q.x + q.w }); tryX(q.x - r.w - g, '線槽', { x: q.x }); }
        if (!isPart) { tryX(q.x, '對齊'); tryX(q.x + q.w - r.w, '對齊'); tryY(q.y, '對齊'); tryX(q.x + q.w, '接續'); tryX(q.x - r.w, '接續'); tryY(q.y + q.h, '接續'); tryY(q.y - r.h, '接續'); }
      }
      if (o.kind === 'part' && (S.edge || S.clearEdge)) {
        if (S.edge) {
          tryX(q.x, '對齊', { x: q.x }); tryX(q.x + q.w - r.w, '對齊', { x: q.x + q.w }); tryY(q.y, '對齊', { y: q.y }); tryY(q.y + q.h - r.h, '對齊', { y: q.y + q.h });
          if (r.y + r.h > q.y && r.y < q.y + q.h) { tryX(q.x + q.w + gap, '間距 ' + gap, { x: q.x + q.w }); tryX(q.x - r.w - gap, '間距 ' + gap, { x: q.x }); }
          if (r.x + r.w > q.x && r.x < q.x + q.w) { tryY(q.y + q.h + gap, '間距 ' + gap, { y: q.y + q.h }); tryY(q.y - r.h - gap, '間距 ' + gap, { y: q.y }); }
        }
        if (S.clearEdge && isPart) {
          const oc = PL.clearOf(o);
          if (r.y + r.h > q.y && r.y < q.y + q.h) {
            const gr = Math.max(myC.l, oc.r, gap), gl = Math.max(myC.r, oc.l, gap);
            tryX(q.x + q.w + gr, '間距框 ' + gr, { x: q.x + q.w }); tryX(q.x - r.w - gl, '間距框 ' + gl, { x: q.x });
          }
          if (r.x + r.w > q.x && r.x < q.x + q.w) {
            const gb = Math.max(myC.t, oc.b, gap), gt = Math.max(myC.b, oc.t, gap);
            tryY(q.y + q.h + gb, '間距框 ' + gb, { y: q.y + q.h }); tryY(q.y - r.h - gt, '間距框 ' + gt, { y: q.y });
          }
        }
      }
    });
    if (S.grid && S.gridSize > 0) {
      const gx = Math.round(it.x / S.gridSize) * S.gridSize, gy = Math.round(it.y / S.gridSize) * S.gridSize;
      if (!bestX) bestX = { v: gx, d: 0, why: '格點' }; if (!bestY) bestY = { v: gy, d: 0, why: '格點' };
    }
    if (bestX) { it.x = PL.r1(bestX.v); if (bestX.g) guides.push(bestX.g); }
    if (bestY) { it.y = PL.r1(bestY.v); if (bestY.g) guides.push(bestY.g); }
    return { x: bestX && bestX.why, y: bestY && bestY.why, guides: guides };
  };
  // 鄰居間距數字：同一排（另一軸重疊）最近的右邊、下面鄰居
  PL.gapLabels = function (surface) {
    const items = surface.items.filter(i => i.kind === 'part' || i.kind === 'duct'), out = [];
    items.forEach(a => {
      const ra = PL.rect(a); let right = null, below = null;
      items.forEach(b => {
        if (a === b) return; const rb = PL.rect(b), g = PL.gapXY(ra, rb);
        if (a.kind === 'duct' && b.kind === 'duct') return;
        if (g[1] < 0 && rb.x >= ra.x + ra.w - 0.05 && g[0] >= 0 && (!right || g[0] < right.g)) right = { g: g[0], b: rb };
        if (g[0] < 0 && rb.y >= ra.y + ra.h - 0.05 && g[1] >= 0 && (!below || g[1] < below.g)) below = { g: g[1], b: rb };
      });
      // 靠緊（0 mm）的不標，畫面才不會一堆 0
      if (right && right.g >= 0.5 && right.g < 400 && a.kind === 'part') { const y = (Math.max(ra.y, right.b.y) + Math.min(ra.y + ra.h, right.b.y + right.b.h)) / 2; out.push({ x1: ra.x + ra.w, x2: ra.x + ra.w + right.g, y1: y, y2: y, v: PL.r1(right.g), o: 'h' }); }
      if (below && below.g >= 0.5 && below.g < 400 && a.kind === 'part') { const x = (Math.max(ra.x, below.b.x) + Math.min(ra.x + ra.w, below.b.x + below.b.w)) / 2; out.push({ x1: x, x2: x, y1: ra.y + ra.h, y2: ra.y + ra.h + below.g, v: PL.r1(below.g), o: 'v' }); }
    });
    return out;
  };
  if (typeof module !== 'undefined') module.exports = PL;
})(typeof window !== 'undefined' ? window : globalThis);
