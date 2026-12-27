/* 盤面配置軟體：檢查（重疊、間距、散熱、線槽、門板間距、底座深度、預留空間） */
(function (G) {
  const PL = G.PL = G.PL || {};
  const r1 = PL.r1;
  // 可以疊在一起：模組裝在基板上
  function canOverlap(a, b) { return (a.p.mount === 'module' && b.p.isBase) || (b.p.mount === 'module' && a.p.isBase); }
  // 貼齊並排（某一軸間距 0、另一軸有重疊）
  function touching(a, b) { const g = PL.gapXY(PL.rect(a), PL.rect(b)); return (Math.abs(g[0]) < 0.06 && g[1] < 0) || (Math.abs(g[1]) < 0.06 && g[0] < 0); }
  const MODULAR = { din: 1, module: 1 };
  PL.canOverlap = canOverlap; PL.touching = touching;
  PL.runChecks = function (proj) {
    const C = proj.settings.checks, out = [];
    const add = (o) => out.push(o);
    proj.surfaces.forEach(s => {
      const parts = s.items.filter(i => i.kind === 'part');
      const ducts = s.items.filter(i => i.kind === 'duct');
      const board = { x: 0, y: 0, w: s.W, h: s.H };
      // 貼齊並排的零件算同一組（例如 PLC＋擴充模組、一排斷路器）
      const grp = {}; parts.forEach(p => grp[p.id] = p.id);
      const find = id => grp[id] === id ? id : (grp[id] = find(grp[id]));
      for (let i = 0; i < parts.length; i++) for (let j = i + 1; j < parts.length; j++) if (touching(parts[i], parts[j]) || canOverlap(parts[i], parts[j])) grp[find(parts[i].id)] = find(parts[j].id);
      const same = (a, b) => find(a.id) === find(b.id);
      // 超出安裝面
      if (C.outside.on) s.items.forEach(it => {
        if (it.kind === 'dim' || it.kind === 'note') return;
        const r = PL.rect(it);
        if (r.x < -0.05 || r.y < -0.05 || r.x + r.w > s.W + 0.05 || r.y + r.h > s.H + 0.05)
          add({ s: s.id, sev: 'err', type: '超出', ids: [it.id], x: r.x + r.w / 2, y: r.y + r.h / 2, msg: label(it) + ' 超出' + s.name + '範圍' });
      });
      // 零件重疊、零件間距
      for (let i = 0; i < parts.length; i++) for (let j = i + 1; j < parts.length; j++) {
        const a = parts[i], b = parts[j], ra = PL.rect(a), rb = PL.rect(b);
        if (canOverlap(a, b)) continue;
        const ov = PL.inter(ra, rb);
        if (ov) {
          if (C.overlap.on) add({ s: s.id, sev: 'err', type: '重疊', ids: [a.id, b.id], x: ov.x + ov.w / 2, y: ov.y + ov.h / 2,
            msg: label(a) + ' 和 ' + label(b) + ' 重疊 ' + r1(Math.min(ov.w, ov.h)) + ' mm' });
          continue;
        }
        if (C.partGap.on) {
          const g = PL.gapXY(ra, rb);
          // DIN 軌模組（斷路器、繼電器、端子台、PLC 模組）本來就是貼齊並排，間距 0 不算問題
          if (MODULAR[a.p.mount] && MODULAR[b.p.mount] && touching(a, b)) continue;
          // 只看同一排（另一軸有重疊）的鄰居
          if (g[1] < 0 && g[0] >= 0 && g[0] < C.partGap.v - 0.05)
            add({ s: s.id, sev: 'warn', type: '間距', ids: [a.id, b.id], x: Math.min(ra.x + ra.w, rb.x + rb.w) + g[0] / 2, y: Math.max(ra.y, rb.y) + 5,
              msg: label(a) + ' 和 ' + label(b) + ' 左右只隔 ' + r1(g[0]) + ' mm，最少 ' + C.partGap.v + ' mm' });
          if (g[0] < 0 && g[1] >= 0 && g[1] < C.partGap.v - 0.05)
            add({ s: s.id, sev: 'warn', type: '間距', ids: [a.id, b.id], x: Math.max(ra.x, rb.x) + 5, y: Math.min(ra.y + ra.h, rb.y + rb.h) + g[1] / 2,
              msg: label(a) + ' 和 ' + label(b) + ' 上下只隔 ' + r1(g[1]) + ' mm，最少 ' + C.partGap.v + ' mm' });
        }
      }
      // 零件與線槽
      parts.forEach(p => {
        const rp = PL.rect(p);
        ducts.forEach(d => {
          const rd = PL.rect(d), ov = PL.inter(rp, rd);
          if (ov) { if (C.overlap.on) add({ s: s.id, sev: 'err', type: '重疊', ids: [p.id, d.id], x: ov.x + ov.w / 2, y: ov.y + ov.h / 2, msg: label(p) + ' 壓到線槽 ' + d.size }); return; }
          if (!C.ductGap.on) return;
          const g = PL.gapXY(rp, rd);
          if (g[0] < 0 && g[1] >= 0 && g[1] < C.ductGap.v - 0.05) add({ s: s.id, sev: 'warn', type: '離線槽', ids: [p.id, d.id], x: rp.x + rp.w / 2, y: (rp.y < rd.y ? rp.y + rp.h : rp.y) , msg: label(p) + ' 離線槽只有 ' + r1(g[1]) + ' mm，最少 ' + C.ductGap.v + ' mm' });
          if (g[1] < 0 && g[0] >= 0 && g[0] < C.ductGap.v - 0.05) add({ s: s.id, sev: 'warn', type: '離線槽', ids: [p.id, d.id], x: (rp.x < rd.x ? rp.x + rp.w : rp.x), y: rp.y + rp.h / 2, msg: label(p) + ' 離線槽只有 ' + r1(g[0]) + ' mm，最少 ' + C.ductGap.v + ' mm' });
        });
      });
      // 散熱區
      if (C.clear.on) parts.forEach(p => {
        PL.clearStrips(p).forEach(st => {
          const zone = { x: st.x, y: st.y, w: st.w, h: st.h };
          const allowDuct = !!(p.clear && p.clearDuct) || !C.clearDuct.on;
          const obst = [];
          if (!allowDuct) ducts.forEach(d => { if (PL.hit(zone, PL.rect(d), 0.05)) obst.push([d, '線槽 ' + d.size]); });
          // 貼齊並排的同一組（例如 PLC 與擴充模組）、裝在基板上的模組不算擋住
          if (C.clearPart.on) parts.forEach(q => { if (q !== p && !same(p, q) && PL.hit(zone, PL.rect(q), 0.05)) obst.push([q, label(q)]); });
          if (st.side === 't' || st.side === 'b' || st.side === 'l' || st.side === 'r') {
            const rp = PL.rect(p);
            // 出了安裝面也算不足
            const out = !PL.hit(zone, { x: 0, y: 0, w: s.W, h: s.H }) || zone.x < -0.05 || zone.y < -0.05 || zone.x + zone.w > s.W + 0.05 || zone.y + zone.h > s.H + 0.05;
            if (!obst.length && !out) return;
            let actual = st.need;
            obst.forEach(([o]) => { const ro = PL.rect(o), g = PL.gapXY(rp, ro); const d = (st.side === 't' || st.side === 'b') ? g[1] : g[0]; actual = Math.min(actual, Math.max(0, d)); });
            if (out) { const d = st.side === 't' ? rp.y : st.side === 'b' ? s.H - rp.y - rp.h : st.side === 'l' ? rp.x : s.W - rp.x - rp.w; actual = Math.min(actual, Math.max(0, d)); }
            const sideZh = { t: '上方', b: '下方', l: '左側', r: '右側' }[st.side];
            add({ s: s.id, sev: 'err', type: '散熱', ids: [p.id].concat(obst.map(o => o[0].id)), x: zone.x + zone.w / 2, y: zone.y + zone.h / 2,
              msg: label(p) + ' ' + sideZh + '散熱需 ' + st.need + ' mm，實際 ' + r1(actual) + ' mm（' + (obst.length ? '壓到' + obst.map(o => o[1]).join('、') : '超出安裝面') + '）' });
          }
        });
      });
      // 上下線槽間距
      if (C.ductSpace.on) {
        const hd = ducts.filter(d => d.orient === 'h');
        for (let i = 0; i < hd.length; i++) for (let j = i + 1; j < hd.length; j++) {
          const a = PL.rect(hd[i]), b = PL.rect(hd[j]), g = PL.gapXY(a, b);
          if (g[0] < 0 && g[1] >= 0 && g[1] < C.ductSpace.v - 0.05)
            add({ s: s.id, sev: 'warn', type: '線槽間距', ids: [hd[i].id, hd[j].id], x: Math.max(a.x, b.x) + 20, y: Math.min(a.y + a.h, b.y + b.h) + g[1] / 2,
              msg: '上下線槽只隔 ' + r1(g[1]) + ' mm，最少 ' + C.ductSpace.v + ' mm' });
        }
      }
      // 門板零件最小中心距、銘牌重疊
      if (C.doorPitch.on && s.kind !== 'plate') {
        for (let i = 0; i < parts.length; i++) for (let j = i + 1; j < parts.length; j++) {
          const a = parts[i], b = parts[j];
          const pa = a.p.pitch, pb = b.p.pitch;
          if (pa && pb) {
            const ca = PL.center(a), cb = PL.center(b), dx = Math.abs(ca[0] - cb[0]), dy = Math.abs(ca[1] - cb[1]);
            const nh = Math.max(pa.h, pb.h), nv = Math.max(pa.v, pb.v);
            if (dx < nh - 0.05 && dy < nv - 0.05) add({ s: s.id, sev: 'warn', type: '中心距', ids: [a.id, b.id], x: (ca[0] + cb[0]) / 2, y: (ca[1] + cb[1]) / 2,
              msg: label(a) + ' 和 ' + label(b) + ' 中心距 橫 ' + r1(dx) + '、直 ' + r1(dy) + ' mm，型錄最少 橫 ' + nh + ' 或 直 ' + nv });
          }
          const na = PL.nameplate(a), nb = PL.nameplate(b);
          [[na, b, a], [nb, a, b]].forEach(([n, other, own]) => {
            if (!n) return;
            const ro = PL.rect(other), no = PL.nameplate(other);
            if (n.shape === 'rect' && (PL.hit(n, ro, 0.05) || (no && no.shape === 'rect' && PL.hit(n, no, 0.05))))
              add({ s: s.id, sev: 'warn', type: '銘牌', ids: [own.id, other.id], x: n.x + n.w / 2, y: n.y + n.h / 2, msg: label(own) + ' 的銘牌碰到 ' + label(other) });
          });
          const ba = PL.baseRect(a), bb = PL.baseRect(b);
          if (ba && bb && PL.hit(ba, bb, 0.05)) add({ s: s.id, sev: 'err', type: '底座', ids: [a.id, b.id], x: (ba.x + bb.x + ba.w) / 2, y: (ba.y + bb.y + ba.h) / 2, msg: label(a) + ' 和 ' + label(b) + ' 的門後底座互相撞到' });
        }
      }
      // 預留空間
      if (C.reserve.on && s.kind === 'plate' && parts.length) {
        const u = PL.usage(s);
        if (u.pct > 100 - C.reserve.v) add({ s: s.id, sev: 'info', type: '空間', ids: [], x: s.W / 2, y: 20, msg: s.name + ' 已用 ' + u.pct + '%，預留空間少於 ' + C.reserve.v + '%' });
      }
    });
    // 深度：背板零件太深、門後底座撞到背板零件
    const enc = proj.enclosure, room = enc.D - (enc.setback || 30);
    const plates = proj.surfaces.filter(s => s.kind === 'plate');
    if (C.depth.on) plates.forEach(s => s.items.forEach(it => {
      if (it.kind !== 'part') return;
      const d = PL.depth(it);
      if (d + C.depth.v > room) { const c = PL.center(it); add({ s: s.id, sev: 'err', type: '深度', ids: [it.id], x: c[0], y: c[1], msg: label(it) + ' 深 ' + d + ' mm，背板到門只有 ' + room + ' mm（要留 ' + C.depth.v + '）' }); }
    }));
    if (C.baseHit.on) proj.surfaces.filter(s => s.kind === 'door' && s.mapX != null).forEach(door => {
      const main = plates[0]; if (!main) return;
      door.items.forEach(it => {
        if (it.kind !== 'part') return;
        const br = PL.baseRect(it) || Object.assign(PL.rect(it), { D: Math.max(0, PL.depth(it) - 10) });
        const m = { x: br.x + door.mapX, y: br.y + door.mapY, w: br.w, h: br.h };
        main.items.forEach(q => {
          if (q.kind !== 'part' && q.kind !== 'duct') return;
          if (!PL.hit(m, PL.rect(q))) return;
          const tot = (br.D || 0) + PL.depth(q) + C.baseHit.v;
          if (tot > room) add({ s: door.id, sev: 'err', type: '底座', ids: [it.id], x: br.x + br.w / 2, y: br.y + br.h / 2,
            msg: label(it) + ' 的門後底座（深 ' + (br.D || 0) + '）會撞到' + main.name + '的 ' + label(q) + '（深 ' + PL.depth(q) + '），背板到門 ' + room + ' mm' });
        });
      });
    });
    return out;
  };
  function label(it) { return it.kind === 'part' ? (it.tag || it.p.model) : it.kind === 'duct' ? '線槽 ' + it.size : it.kind === 'rail' ? 'DIN 軌' : '物件'; }
  PL.itemLabel = label;
  if (typeof module !== 'undefined') module.exports = PL;
})(typeof window !== 'undefined' ? window : globalThis);
