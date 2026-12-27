/* 盤面配置軟體：3D 預覽（用零件庫的深度把 2D 配置長出方塊，只看不改） */
(function (G) {
  const PL = G.PL, S = PL.S;
  PL.view3d = function (cv) {
    const ctx = cv.getContext('2d'), s = PL.curSurface();
    let yaw = 26, pit = 20, zoom = 1, drag = null;
    function boxes() {
      const out = [], showDuct = document.getElementById('v3Duct') ? document.getElementById('v3Duct').checked : true;
      s.items.forEach(it => {
        if (it.kind === 'dim' || it.kind === 'note') return;
        if (!showDuct && (it.kind === 'duct' || it.kind === 'rail')) return;
        const r = PL.rect(it), d = PL.depth(it) || 5;
        const col = it.kind === 'duct' ? '#c9ced6' : it.kind === 'rail' ? '#9aa3b0' : ((PL.GROUP_COLOR[it.p.group] || PL.GROUP_COLOR.misc)[0]);
        const z0 = it.kind === 'part' && it.p.mount === 'din' ? 7.5 : 0;
        out.push({ x: r.x, y: r.y, w: r.w, h: r.h, z0: z0, d: d, c: col });
      });
      return out;
    }
    function shade(hex, f) { const n = parseInt(hex.slice(1), 16); const c = [n >> 16, (n >> 8) & 255, n & 255].map(v => Math.min(255, Math.round(v * f))); return 'rgb(' + c.join(',') + ')'; }
    function draw() {
      const ya = yaw * Math.PI / 180, pa = pit * Math.PI / 180;
      const P = (X, Y, Z) => { const x1 = X * Math.cos(ya) + Z * Math.sin(ya), z1 = -X * Math.sin(ya) + Z * Math.cos(ya); const y2 = Y * Math.cos(pa) + z1 * Math.sin(pa), z2 = -Y * Math.sin(pa) + z1 * Math.cos(pa); return [x1, y2, z2]; };
      const faces = [];
      const plate = [[0, 0, 0], [s.W, 0, 0], [s.W, s.H, 0], [0, s.H, 0]].map(q => P.apply(null, q));
      faces.push({ pts: plate, c: '#f4f6f8', z: -1e9 });
      // 散熱區不畫，盤門半透明
      boxes().forEach(b => {
        const f = b.z0 + b.d, z0 = b.z0;
        const fr = [[b.x, b.y, f], [b.x + b.w, b.y, f], [b.x + b.w, b.y + b.h, f], [b.x, b.y + b.h, f]];
        const tp = [[b.x, b.y, z0], [b.x + b.w, b.y, z0], [b.x + b.w, b.y, f], [b.x, b.y, f]];
        const lf = [[b.x, b.y, z0], [b.x, b.y + b.h, z0], [b.x, b.y + b.h, f], [b.x, b.y, f]];
        const rt = [[b.x + b.w, b.y, z0], [b.x + b.w, b.y + b.h, z0], [b.x + b.w, b.y + b.h, f], [b.x + b.w, b.y, f]];
        const bt = [[b.x, b.y + b.h, z0], [b.x + b.w, b.y + b.h, z0], [b.x + b.w, b.y + b.h, f], [b.x, b.y + b.h, f]];
        const side = yaw >= 0 ? lf : rt, vert = pit >= 0 ? tp : bt;
        [[fr, 1], [vert, 1.1], [side, 0.8]].forEach(([q, k]) => { const pp = q.map(v => P.apply(null, v)); faces.push({ pts: pp, c: shade(b.c, k), z: pp.reduce((a, v) => a + v[2], 0) / 4 }); });
      });
      if (document.getElementById('v3Door') && document.getElementById('v3Door').checked) {
        const D = S.proj.enclosure.D - (S.proj.enclosure.setback || 30);
        faces.push({ pts: [[0, 0, D], [s.W, 0, D], [s.W, s.H, D], [0, s.H, D]].map(q => P.apply(null, q)), c: 'rgba(160,180,210,0.25)', z: 1e9 });
      }
      faces.sort((a, b) => a.z - b.z);
      const all = faces.reduce((a, f) => a.concat(f.pts), []);
      const mnx = Math.min.apply(null, all.map(p => p[0])), mxx = Math.max.apply(null, all.map(p => p[0])), mny = Math.min.apply(null, all.map(p => p[1])), mxy = Math.max.apply(null, all.map(p => p[1]));
      const k = Math.min((cv.width - 40) / (mxx - mnx), (cv.height - 40) / (mxy - mny)) * zoom;
      const ox = (cv.width - (mxx - mnx) * k) / 2 - mnx * k, oy = (cv.height - (mxy - mny) * k) / 2 - mny * k;
      ctx.clearRect(0, 0, cv.width, cv.height);
      faces.forEach(f => { ctx.beginPath(); f.pts.forEach((p, i) => { const x = ox + p[0] * k, y = oy + p[1] * k; if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); }); ctx.closePath(); ctx.fillStyle = f.c; ctx.fill(); ctx.strokeStyle = 'rgba(60,70,85,0.6)'; ctx.lineWidth = 0.6; ctx.stroke(); });
    }
    cv.onmousedown = e => { drag = { x: e.clientX, y: e.clientY, yaw: yaw, pit: pit }; };
    cv.onmousemove = e => { if (!drag) return; yaw = Math.max(-80, Math.min(80, drag.yaw + (e.clientX - drag.x) * 0.4)); pit = Math.max(-60, Math.min(70, drag.pit + (e.clientY - drag.y) * 0.4)); draw(); };
    G.addEventListener('mouseup', () => { drag = null; });
    cv.onwheel = e => { e.preventDefault(); zoom = Math.max(0.3, Math.min(6, zoom * (e.deltaY < 0 ? 1.12 : 1 / 1.12))); draw(); };
    ['v3Duct', 'v3Door'].forEach(id => { const el = document.getElementById(id); if (el) el.onchange = draw; });
    draw();
    return { draw: draw };
  };
})(window);
