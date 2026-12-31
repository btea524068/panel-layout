/* 盤面配置軟體：SVG 繪圖 */
(function (G) {
  const PL = G.PL = G.PL || {};
  const esc = s => String(s == null ? '' : s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  PL.esc = esc;
  const n = v => Math.round(v * 100) / 100;
  PL.render = function () {
    const S = PL.S; if (!S || !S.proj) return;
    const s = PL.curSurface(), v = PL.curView(), z = v.z, show = S.proj.settings.show;
    const svg = document.getElementById('svg');
    const vp = document.getElementById('vp');
    vp.setAttribute('transform', 'translate(' + n(v.x) + ',' + n(v.y) + ') scale(' + z + ')');
    const px = p => p / z; // 螢幕 px 轉 mm
    const o = [];
    const isDoor = s.kind !== 'plate';
    o.push('<rect x="0" y="0" width="' + s.W + '" height="' + s.H + '" fill="' + (isDoor ? '#f7f8fa' : '#ffffff') + '" stroke="#6b7686" stroke-width="' + px(1.5) + '"/>');
    // 尺規
    const step = z > 0.8 ? 50 : z > 0.3 ? 100 : 200;
    for (let x = 0; x <= s.W; x += step) o.push('<line x1="' + x + '" y1="' + (-px(12)) + '" x2="' + x + '" y2="0" stroke="#9aa3b0" stroke-width="' + px(1) + '"/><text x="' + (x + px(2)) + '" y="' + (-px(3)) + '" font-size="' + px(10) + '" fill="#4a5568">' + x + '</text>');
    for (let y = 0; y <= s.H; y += step) o.push('<line x1="' + (-px(12)) + '" y1="' + y + '" x2="0" y2="' + y + '" stroke="#9aa3b0" stroke-width="' + px(1) + '"/><text x="' + (-px(3)) + '" y="' + (y + px(10)) + '" font-size="' + px(10) + '" fill="#4a5568" text-anchor="end">' + y + '</text>');
    // 門後背板（淡）
    if (isDoor && show.ghost && s.mapX != null) {
      const main = S.proj.surfaces.find(q => q.kind === 'plate');
      if (main) main.items.forEach(it => {
        if (it.kind !== 'part' && it.kind !== 'duct') return; const r = PL.rect(it);
        o.push('<rect x="' + n(r.x - s.mapX) + '" y="' + n(r.y - s.mapY) + '" width="' + n(r.w) + '" height="' + n(r.h) + '" fill="rgba(107,118,134,0.08)" stroke="#b8c0cb" stroke-width="' + px(1) + '" stroke-dasharray="' + px(4) + ' ' + px(3) + '"/>');
      });
    }
    const sel = S.sel;
    // DIN 軌、線槽
    s.items.forEach(it => {
      if (it.kind !== 'rail' && it.kind !== 'duct') return;
      const r = PL.rect(it), on = sel.has(it.id);
      if (it.kind === 'rail') {
        o.push('<g data-id="' + it.id + '"><rect x="' + r.x + '" y="' + r.y + '" width="' + r.w + '" height="' + r.h + '" fill="#b8c0cb" stroke="' + (on ? '#1f5fbf' : '#8a94a3') + '" stroke-width="' + px(on ? 2 : 1) + '"/>');
        if (it.orient === 'h') o.push('<line x1="' + r.x + '" y1="' + (r.y + r.h / 2) + '" x2="' + (r.x + r.w) + '" y2="' + (r.y + r.h / 2) + '" stroke="#8a94a3" stroke-dasharray="' + px(6) + ' ' + px(4) + '" stroke-width="' + px(1) + '"/>');
        o.push('</g>');
      } else {
        o.push('<g data-id="' + it.id + '"><rect x="' + r.x + '" y="' + r.y + '" width="' + r.w + '" height="' + r.h + '" fill="url(#ductPat)" stroke="' + (on ? '#1f5fbf' : '#9aa3b0') + '" stroke-width="' + px(on ? 2 : 1) + '"/>');
        const fs = Math.max(px(9), Math.min(14, Math.min(r.w, r.h) * 0.4));
        if (it.orient === 'h') o.push('<text x="' + (r.x + r.w - px(4)) + '" y="' + (r.y + r.h / 2 + fs * 0.35) + '" font-size="' + fs + '" text-anchor="end" fill="#4a5568">線槽 ' + it.size + '　L ' + it.len + '</text>');
        else o.push('<text transform="translate(' + (r.x + r.w / 2 + fs * 0.35) + ',' + (r.y + r.h - px(4)) + ') rotate(-90)" font-size="' + fs + '" fill="#4a5568">線槽 ' + it.size + '　L ' + it.len + '</text>');
        o.push('</g>');
      }
    });
    // 散熱帶
    if (show.clear) s.items.forEach(it => {
      if (it.kind !== 'part') return;
      const warn = S.issueIds.has(it.id + ':散熱');
      PL.clearStrips(it).forEach(z2 => o.push('<rect x="' + n(z2.x) + '" y="' + n(z2.y) + '" width="' + n(z2.w) + '" height="' + n(z2.h) + '" fill="' + (warn ? 'rgba(212,87,42,0.08)' : 'rgba(31,95,191,0.04)') + '" stroke="' + (warn ? '#d4572a' : '#7fa6de') + '" stroke-dasharray="' + px(5) + ' ' + px(3) + '" stroke-width="' + px(1) + '" pointer-events="none"/>'));
    });
    // 門板：底座、銘牌、開孔
    if (isDoor) s.items.forEach(it => {
      if (it.kind !== 'part') return;
      if (show.base) { const b = PL.baseRect(it); if (b) o.push('<rect x="' + n(b.x) + '" y="' + n(b.y) + '" width="' + n(b.w) + '" height="' + n(b.h) + '" fill="rgba(107,63,160,0.07)" stroke="#6b3fa0" stroke-dasharray="' + px(4) + ' ' + px(3) + '" stroke-width="' + px(1) + '" pointer-events="none"/>'); }
      if (show.nameplate) {
        const np = PL.nameplate(it);
        if (np && np.shape === 'circle') o.push('<circle cx="' + n(np.cx) + '" cy="' + n(np.cy) + '" r="' + n(np.r) + '" fill="#f2c230" stroke="#9a6a00" stroke-width="' + px(1) + '" pointer-events="none"/>');
        if (np && np.shape === 'rect') o.push('<rect x="' + n(np.x) + '" y="' + n(np.y) + '" width="' + n(np.w) + '" height="' + n(np.h) + '" fill="#e9ecf0" stroke="#4a5568" stroke-width="' + px(1) + '" pointer-events="none"/><text x="' + n(np.x + np.w / 2) + '" y="' + n(np.y + np.h * 0.7) + '" font-size="' + n(np.h * 0.55) + '" text-anchor="middle" fill="#1d2633" pointer-events="none">' + esc(np.text) + '</text>');
      }
    });
    // 零件
    s.items.forEach(it => {
      if (it.kind !== 'part') return;
      const r = PL.rect(it), on = sel.has(it.id), col = PL.GROUP_COLOR[it.p.group] || PL.GROUP_COLOR.misc;
      const miss = it.p.status === 'missing';
      const stroke = on ? '#1f5fbf' : col[1], sw = px(on ? 2.2 : 1.1);
      o.push('<g data-id="' + it.id + '">');
      const round = isDoor && it.p.cutout && it.p.cutout.shape === 'circle' && Math.abs((it.p.W || 0) - (it.p.H || 0)) < 0.5;
      if (round) {
        o.push('<circle cx="' + n(r.x + r.w / 2) + '" cy="' + n(r.y + r.h / 2) + '" r="' + n(r.w / 2) + '" fill="#e9ecf0" stroke="' + stroke + '" stroke-width="' + sw + '"/>');
        o.push('<circle cx="' + n(r.x + r.w / 2) + '" cy="' + n(r.y + r.h / 2) + '" r="' + n(r.w * 0.4) + '" fill="' + (it.p.dev === 'estop' ? '#d4572a' : (it.color || '#9fb3c8')) + '" stroke="#4a5568" stroke-width="' + px(1) + '"/>');
      } else {
        o.push('<rect x="' + n(r.x) + '" y="' + n(r.y) + '" width="' + n(r.w) + '" height="' + n(r.h) + '" fill="' + col[0] + '" stroke="' + stroke + '" stroke-width="' + sw + '"' + (miss ? ' stroke-dasharray="' + px(5) + ' ' + px(3) + '"' : '') + '/>');
        if (it.p.outline && it.p.outline.paths && !it.rot) {
          const sx = r.w / (it.p.outline.W || r.w), sy = r.h / (it.p.outline.H || r.h);
          it.p.outline.paths.slice(0, 400).forEach(pth => o.push('<polyline points="' + pth.map(q => n(r.x + q[0] * sx) + ',' + n(r.y + q[1] * sy)).join(' ') + '" fill="none" stroke="' + col[1] + '" stroke-width="' + px(0.8) + '"/>'));
        }
        if (it.p.img && !it.rot) o.push('<image href="' + it.p.img + '" x="' + n(r.x) + '" y="' + n(r.y) + '" width="' + n(r.w) + '" height="' + n(r.h) + '" preserveAspectRatio="none" opacity="0.85"/>');
        if (it.p.per && it.count > 1) for (let i = 1; i < it.count; i++) {
          if (it.rot === 90 || it.rot === 270) o.push('<line x1="' + r.x + '" y1="' + n(r.y + i * it.p.W) + '" x2="' + (r.x + r.w) + '" y2="' + n(r.y + i * it.p.W) + '" stroke="' + col[1] + '" stroke-width="' + px(0.6) + '"/>');
          else o.push('<line x1="' + n(r.x + i * it.p.W) + '" y1="' + r.y + '" x2="' + n(r.x + i * it.p.W) + '" y2="' + (r.y + r.h) + '" stroke="' + col[1] + '" stroke-width="' + px(0.6) + '"/>');
        }
      }
      if (!isDoor && show.holes) PL.holes(it).forEach(h => o.push('<circle cx="' + n(h.cx) + '" cy="' + n(h.cy) + '" r="' + n(h.d / 2) + '" fill="#fff" stroke="#1d2633" stroke-width="' + px(1) + '" pointer-events="none"/>'));
      if (isDoor && show.cutout) {
        const k = PL.cutout(it);
        if (k && k.shape === 'circle') o.push('<circle cx="' + n(k.cx) + '" cy="' + n(k.cy) + '" r="' + n(k.d / 2) + '" fill="none" stroke="#d4572a" stroke-dasharray="' + px(4) + ' ' + px(2) + '" stroke-width="' + px(1.2) + '" pointer-events="none"/>');
        if (k && k.shape === 'rect') o.push('<rect x="' + n(k.x) + '" y="' + n(k.y) + '" width="' + n(k.w) + '" height="' + n(k.h) + '" fill="none" stroke="#d4572a" stroke-dasharray="' + px(4) + ' ' + px(2) + '" stroke-width="' + px(1.2) + '" pointer-events="none"/>');
        PL.holes(it).forEach(h => o.push('<circle cx="' + n(h.cx) + '" cy="' + n(h.cy) + '" r="' + n(h.d / 2) + '" fill="#fff" stroke="#1d2633" stroke-width="' + px(1) + '" pointer-events="none"/>'));
      }
      // 文字
      const tag = it.tag || '', model = it.p.model || '';
      const vert = r.h > r.w * 2.2 && r.w < 40;
      if (vert) {
        const fs = Math.max(px(8), Math.min(r.w * 0.55, 10));
        o.push('<text transform="translate(' + n(r.x + r.w / 2 + fs * 0.35) + ',' + n(r.y + r.h - px(3)) + ') rotate(-90)" font-size="' + fs + '" fill="' + col[1] + '" font-weight="700" pointer-events="none">' + esc(tag) + '</text>');
      } else if (!round) {
        const fs = Math.max(px(8), Math.min(r.h * 0.22, r.w / Math.max(3, tag.length) * 1.3, 18));
        o.push('<text x="' + n(r.x + px(3)) + '" y="' + n(r.y + fs + px(2)) + '" font-size="' + fs + '" font-weight="700" fill="' + col[1] + '" pointer-events="none">' + esc(tag) + '</text>');
        const fs2 = fs * 0.72;
        if (r.h > fs * 2.6 && r.w > model.length * fs2 * 0.45) o.push('<text x="' + n(r.x + px(3)) + '" y="' + n(r.y + fs + fs2 + px(5)) + '" font-size="' + fs2 + '" fill="#4a5568" pointer-events="none">' + esc(model) + '</text>');
        if (it.desc && r.h > fs * 4) o.push('<text x="' + n(r.x + px(3)) + '" y="' + n(r.y + fs + fs2 * 2 + px(8)) + '" font-size="' + fs2 + '" fill="#4a5568" pointer-events="none">' + esc(it.desc) + '</text>');
      } else {
        o.push('<text x="' + n(r.x + r.w / 2) + '" y="' + n(r.y + r.h + Math.max(px(10), 6)) + '" font-size="' + Math.max(px(9), 5) + '" text-anchor="middle" fill="#1d2633" pointer-events="none">' + esc(tag) + '</text>');
      }
      if (it.locked) o.push('<text x="' + n(r.x + r.w - px(12)) + '" y="' + n(r.y + px(12)) + '" font-size="' + px(11) + '" pointer-events="none">🔒</text>');
      o.push('</g>');
    });
    // 尺寸、文字
    s.items.forEach(it => {
      if (it.kind === 'dim') o.push(dimSvg(it, sel.has(it.id), px));
      if (it.kind === 'note') o.push('<g data-id="' + it.id + '"><text x="' + it.x + '" y="' + (it.y + (it.h || 8)) + '" font-size="' + (it.h || 8) + '" fill="' + (sel.has(it.id) ? '#1f5fbf' : '#1d2633') + '">' + esc(it.text) + '</text></g>');
    });
    // 間距數字
    if (show.gaps) PL.gapLabels(s).forEach(g => {
      const fs = px(10);
      o.push('<line x1="' + n(g.x1) + '" y1="' + n(g.y1) + '" x2="' + n(g.x2) + '" y2="' + n(g.y2) + '" stroke="#1f5fbf" stroke-width="' + px(1) + '" pointer-events="none"/>');
      const tx = (g.x1 + g.x2) / 2, ty = (g.y1 + g.y2) / 2;
      o.push('<text x="' + n(tx) + '" y="' + n(g.o === 'h' ? ty - px(3) : ty + fs * 0.35) + '" font-size="' + fs + '" fill="#1f5fbf" text-anchor="middle" pointer-events="none" paint-order="stroke" stroke="#fff" stroke-width="' + px(3) + '">' + g.v + '</text>');
    });
    // 選取把手（線槽、DIN 軌兩端可拉長）
    s.items.forEach(it => {
      if (!sel.has(it.id)) return;
      const r = PL.rect(it), hs = px(9);
      if (it.kind === 'duct' || it.kind === 'rail') {
        const e = it.orient === 'h' ? [[r.x, r.y + r.h / 2, 'a'], [r.x + r.w, r.y + r.h / 2, 'b']] : [[r.x + r.w / 2, r.y, 'a'], [r.x + r.w / 2, r.y + r.h, 'b']];
        e.forEach(q => o.push('<rect data-handle="' + q[2] + '" data-hid="' + it.id + '" x="' + n(q[0] - hs / 2) + '" y="' + n(q[1] - hs / 2) + '" width="' + n(hs) + '" height="' + n(hs) + '" fill="#fff" stroke="#1f5fbf" stroke-width="' + px(1.5) + '" style="cursor:' + (it.orient === 'h' ? 'ew-resize' : 'ns-resize') + '"/>'));
      }
    });
    // 問題標記
    if (show.issues) S.issues.filter(i => i.s === s.id && i.sev !== 'info').forEach((i, k) => {
      const rr = px(9);
      o.push('<g class="mark" data-issue="' + S.issues.indexOf(i) + '" style="cursor:pointer"><circle cx="' + n(i.x) + '" cy="' + n(i.y) + '" r="' + rr + '" fill="' + (i.sev === 'err' ? '#d4572a' : '#d99a00') + '"/><text x="' + n(i.x) + '" y="' + n(i.y + rr * 0.45) + '" font-size="' + n(rr * 1.3) + '" font-weight="700" fill="#fff" text-anchor="middle">!</text><title>' + esc(i.msg) + '</title></g>');
    });
    vp.innerHTML = '<defs><pattern id="ductPat" width="' + 6 + '" height="6" patternUnits="userSpaceOnUse"><rect width="6" height="6" fill="#e1e5ea"/><rect width="3" height="6" fill="#c9ced6"/></pattern></defs>' + o.join('');
    PL.renderOverlay();
  };
  function dimSvg(it, on, px) {
    const c = on ? '#1f5fbf' : '#1f5fbf', w = px(on ? 1.8 : 1);
    let a, b, val, ext = '';
    const off = it.off || 0;
    if (it.orient === 'h') { const ya = Math.min(it.y1, it.y2) + off; a = [it.x1, ya]; b = [it.x2, ya]; val = Math.abs(it.x2 - it.x1); ext = ln(it.x1, it.y1, it.x1, ya) + ln(it.x2, it.y2, it.x2, ya); }
    else if (it.orient === 'v') { const xa = Math.min(it.x1, it.x2) + off; a = [xa, it.y1]; b = [xa, it.y2]; val = Math.abs(it.y2 - it.y1); ext = ln(it.x1, it.y1, xa, it.y1) + ln(it.x2, it.y2, xa, it.y2); }
    else { a = [it.x1, it.y1]; b = [it.x2, it.y2]; val = Math.hypot(it.x2 - it.x1, it.y2 - it.y1); }
    function ln(x1, y1, x2, y2) { return '<line x1="' + n(x1) + '" y1="' + n(y1) + '" x2="' + n(x2) + '" y2="' + n(y2) + '" stroke="' + c + '" stroke-width="' + px(0.8) + '"/>'; }
    const fs = Math.max(px(10), 6), mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
    const ang = it.orient === 'v' ? -90 : it.orient === 'h' ? 0 : Math.atan2(b[1] - a[1], b[0] - a[0]) * 180 / Math.PI;
    return '<g data-id="' + it.id + '">' + ext + '<line x1="' + n(a[0]) + '" y1="' + n(a[1]) + '" x2="' + n(b[0]) + '" y2="' + n(b[1]) + '" stroke="' + c + '" stroke-width="' + w + '"/>' +
      '<line x1="' + n(a[0] - px(4)) + '" y1="' + n(a[1] + px(4)) + '" x2="' + n(a[0] + px(4)) + '" y2="' + n(a[1] - px(4)) + '" stroke="' + c + '" stroke-width="' + w + '"/>' +
      '<line x1="' + n(b[0] - px(4)) + '" y1="' + n(b[1] + px(4)) + '" x2="' + n(b[0] + px(4)) + '" y2="' + n(b[1] - px(4)) + '" stroke="' + c + '" stroke-width="' + w + '"/>' +
      '<text transform="translate(' + n(mx) + ',' + n(my) + ') rotate(' + n(ang) + ')" y="' + n(-px(3)) + '" font-size="' + fs + '" fill="' + c + '" text-anchor="middle" paint-order="stroke" stroke="#fff" stroke-width="' + px(3) + '">' + PL.r1(val) + '</text></g>';
  }
  // 拖曳中的輔助線、框選框、量測三角形（畫在同一座標）
  PL.renderOverlay = function () {
    const S = PL.S, v = PL.curView(), z = v.z, px = p => p / z, ov = document.getElementById('overlay');
    ov.setAttribute('transform', 'translate(' + n(v.x) + ',' + n(v.y) + ') scale(' + z + ')');
    const o = [], s = PL.curSurface();
    (S.guides || []).forEach(g => {
      if (g.x != null) o.push('<line x1="' + g.x + '" y1="0" x2="' + g.x + '" y2="' + s.H + '" stroke="#e0457b" stroke-width="' + px(1) + '" stroke-dasharray="' + px(4) + ' ' + px(3) + '"/>');
      if (g.y != null) o.push('<line x1="0" y1="' + g.y + '" x2="' + s.W + '" y2="' + g.y + '" stroke="#e0457b" stroke-width="' + px(1) + '" stroke-dasharray="' + px(4) + ' ' + px(3) + '"/>');
    });
    if (S.band) { const b = S.band; o.push('<rect x="' + n(Math.min(b.x0, b.x1)) + '" y="' + n(Math.min(b.y0, b.y1)) + '" width="' + n(Math.abs(b.x1 - b.x0)) + '" height="' + n(Math.abs(b.y1 - b.y0)) + '" fill="rgba(31,95,191,0.08)" stroke="#1f5fbf" stroke-width="' + px(1) + '" stroke-dasharray="' + px(4) + ' ' + px(3) + '"/>'); }
    if (S.draft) { const d = S.draft; o.push('<line x1="' + n(d.x0) + '" y1="' + n(d.y0) + '" x2="' + n(d.x1) + '" y2="' + n(d.y1) + '" stroke="#1f5fbf" stroke-width="' + px(2) + '" stroke-dasharray="' + px(5) + ' ' + px(3) + '"/>'); }
    const m = S.measure;
    if (m && m.res) {
      const p1 = m.res.p1, p2 = m.res.p2, fs = px(12);
      o.push('<line x1="' + n(p1[0]) + '" y1="' + n(p1[1]) + '" x2="' + n(p2[0]) + '" y2="' + n(p1[1]) + '" stroke="#1f5fbf" stroke-width="' + px(1.5) + '" stroke-dasharray="' + px(5) + ' ' + px(3) + '"/>');
      o.push('<line x1="' + n(p2[0]) + '" y1="' + n(p1[1]) + '" x2="' + n(p2[0]) + '" y2="' + n(p2[1]) + '" stroke="#1f5fbf" stroke-width="' + px(1.5) + '" stroke-dasharray="' + px(5) + ' ' + px(3) + '"/>');
      o.push('<line x1="' + n(p1[0]) + '" y1="' + n(p1[1]) + '" x2="' + n(p2[0]) + '" y2="' + n(p2[1]) + '" stroke="#d4572a" stroke-width="' + px(2) + '"/>');
      [p1, p2].forEach(p => o.push('<circle cx="' + n(p[0]) + '" cy="' + n(p[1]) + '" r="' + px(4) + '" fill="#d4572a"/>'));
      const lab = (x, y, t, c) => o.push('<text x="' + n(x) + '" y="' + n(y) + '" font-size="' + fs + '" font-weight="700" fill="' + c + '" text-anchor="middle" paint-order="stroke" stroke="#fff" stroke-width="' + px(4) + '">' + t + '</text>');
      lab((p1[0] + p2[0]) / 2, p1[1] - px(6), 'ΔX ' + m.res.dx, '#1f5fbf');
      lab(p2[0] + px(34), (p1[1] + p2[1]) / 2, 'ΔY ' + m.res.dy, '#1f5fbf');
      lab((p1[0] + p2[0]) / 2 - px(20), (p1[1] + p2[1]) / 2 + px(16), '斜距 ' + m.res.dist, '#d4572a');
    } else if (m && m.p1) o.push('<circle cx="' + n(m.p1[0]) + '" cy="' + n(m.p1[1]) + '" r="' + px(4) + '" fill="#d4572a"/>');
    ov.innerHTML = o.join('');
  };
})(window);
