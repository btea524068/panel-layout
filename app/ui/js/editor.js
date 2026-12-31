/* 盤面配置軟體：畫面操作（拖曳、吸附、選取、工具、快捷鍵、復原） */
(function (G) {
  const PL = G.PL = G.PL || {};
  const S = PL.S = { proj: null, lib: [], macros: [], surf: null, views: {}, sel: new Set(), issues: [], issueIds: new Set(), tool: 'select',
    hist: new PL.History(80), dirty: false, path: null, guides: [], band: null, draft: null, measure: null, clip: null, measureMode: 'edge' };
  PL.curSurface = () => S.proj.surfaces.find(s => s.id === S.surf) || S.proj.surfaces[0];
  PL.curView = () => { const s = PL.curSurface(); return S.views[s.id] || (S.views[s.id] = PL.fitView(s)); };
  PL.fitView = function (s) {
    const w = document.getElementById('canvasWrap'), W = (w && w.clientWidth) || 1000, H = (w && w.clientHeight) || 600;
    const z = Math.min((W - 80) / s.W, (H - 70) / s.H);
    return { z: z, x: (W - s.W * z) / 2 + 10, y: Math.max(40, (H - s.H * z) / 2) };
  };
  PL.toMM = function (ev) {
    const r = document.getElementById('svg').getBoundingClientRect(), v = PL.curView();
    return [(ev.clientX - r.left - v.x) / v.z, (ev.clientY - r.top - v.y) / v.z];
  };
  PL.byId = id => PL.curSurface().items.find(i => i.id === id);
  PL.selItems = () => PL.curSurface().items.filter(i => S.sel.has(i.id));
  PL.commit = function () { S.hist.push(JSON.stringify(S.proj)); S.dirty = true; };
  const keepSel = () => { const ids = new Set(PL.curSurface().items.map(i => i.id)); S.sel = new Set([...S.sel].filter(id => ids.has(id))); };
  PL.undo = function () { const p = S.hist.undo(JSON.stringify(S.proj)); if (p) { S.proj = JSON.parse(p); keepSel(); PL.refresh(); } };
  PL.redo = function () { const p = S.hist.redoOne(JSON.stringify(S.proj)); if (p) { S.proj = JSON.parse(p); keepSel(); PL.refresh(); } };
  PL.refresh = function (light) {
    if (!S.proj) return;
    if (!PL.curSurface()) S.surf = S.proj.surfaces[0] && S.proj.surfaces[0].id;
    S.issues = PL.runChecks(S.proj);
    S.issueIds = new Set(); S.issues.forEach(i => i.ids.forEach(id => S.issueIds.add(id + ':' + i.type)));
    PL.render();
    if (!light && PL.updatePanels) PL.updatePanels();
  };
  PL.toast = function (msg, ms) {
    const t = document.getElementById('toast'); t.textContent = msg; t.classList.remove('hidden');
    clearTimeout(PL._tt); PL._tt = setTimeout(() => t.classList.add('hidden'), ms || 2600);
  };

  // ---------- 加入零件 ----------
  PL.addPartAt = function (part, mx, my, extra) {
    const s = PL.curSurface();
    if (part.status === 'missing' || !part.W || !part.H) {
      // 缺尺寸：直接開零件編輯器補尺寸，存好就放到剛剛拖到的位置
      PL.toast(part.model + ' 還沒有尺寸，填好外形尺寸按「儲存到零件庫」就會放上去', 6000);
      PL.openPartEditor(part, false, q => { if (q.W && q.H) PL.addPartAt(q, mx, my, extra); });
      return null;
    }
    PL.commit();
    const it = PL.makePart(S.proj, s, part, 0, 0);
    if (extra) Object.assign(it, extra);
    const r = PL.rect(it); it.x = PL.r1(mx - r.w / 2); it.y = PL.r1(my - r.h / 2);
    const tol = 14 / PL.curView().z;
    s.items.push(it);
    PL.snapItem(S.proj, s, it, s.items, tol);
    S.sel = new Set([it.id]); PL.refresh();
    return it;
  };
  PL.addMacroAt = function (mac, mx, my) {
    const s = PL.curSurface(); PL.commit();
    const ids = [];
    mac.items.forEach(m => {
      const it = JSON.parse(JSON.stringify(m)); it.id = PL.uid(); it.x = PL.r1(mx + m.dx); it.y = PL.r1(my + m.dy); delete it.dx; delete it.dy;
      if (it.kind === 'part') it.tag = PL.nextTag(S.proj, it.p.dev, s);
      s.items.push(it); ids.push(it.id);
    });
    S.sel = new Set(ids); PL.refresh();
  };

  // ---------- 拖曳（零件庫 → 圖面） ----------
  PL.startLibDrag = function (ev, payload, label) {
    ev.preventDefault();
    const gh = document.getElementById('dragGhost'); gh.textContent = label; gh.classList.remove('hidden');
    const mv = e => { gh.style.left = (e.clientX + 12) + 'px'; gh.style.top = (e.clientY + 8) + 'px'; };
    mv(ev);
    const up = e => {
      document.removeEventListener('mousemove', mv); document.removeEventListener('mouseup', up); gh.classList.add('hidden');
      const r = document.getElementById('svg').getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
      const p = PL.toMM(e);
      // 放到圖上後讓搜尋框失去焦點，接著按 Delete、R、方向鍵才會作用在零件上
      if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
      if (payload.macro) PL.addMacroAt(payload.macro, p[0], p[1]);
      else if (payload.part) PL.addPartAt(payload.part, p[0], p[1], payload.extra);
    };
    document.addEventListener('mousemove', mv); document.addEventListener('mouseup', up);
  };

  // ---------- 畫布事件 ----------
  let drag = null, spaceDown = false;
  function snapPoint(p) {
    // 量測／標註用：靠近零件角點、邊中點、中心時吸過去
    const s = PL.curSurface(), tol = 10 / PL.curView().z; let best = null;
    s.items.forEach(it => {
      if (it.kind === 'dim' || it.kind === 'note') return;
      const r = PL.rect(it);
      [[r.x, r.y], [r.x + r.w, r.y], [r.x, r.y + r.h], [r.x + r.w, r.y + r.h], [r.x + r.w / 2, r.y], [r.x + r.w / 2, r.y + r.h], [r.x, r.y + r.h / 2], [r.x + r.w, r.y + r.h / 2], [r.x + r.w / 2, r.y + r.h / 2]]
        .forEach(q => { const d = Math.hypot(q[0] - p[0], q[1] - p[1]); if (d < tol && (!best || d < best.d)) best = { d: d, p: q }; });
    });
    return best ? best.p.slice() : [PL.r1(p[0]), PL.r1(p[1])];
  }
  PL.setTool = function (t) {
    S.tool = t; S.measure = null; S.draft = null;
    document.querySelectorAll('#toolbar .tool').forEach(b => b.classList.toggle('on', b.dataset.tool === t));
    const svg = document.getElementById('svg'); svg.classList.toggle('pan', t === 'pan'); svg.classList.toggle('cross', ['measure', 'dim', 'duct-h', 'duct-v', 'rail-h', 'rail-v', 'note'].indexOf(t) >= 0);
    document.getElementById('measureBox').classList.toggle('hidden', t !== 'measure');
    if (t === 'measure') PL.showMeasure();
    PL.renderOverlay();
  };
  PL.showMeasure = function () {
    const m = S.measure, box = document.getElementById('measureBox'), r = m && m.res;
    box.innerHTML = '<b>量測</b> <select id="mMode" aria-label="量測方式"><option value="edge">兩個零件：邊到邊最近</option><option value="center">兩個零件：中心到中心</option><option value="point">兩點距離</option></select>' +
      '<div class="small muted" style="margin:4px 0">' + (S.measureMode === 'point' ? '點兩個點（會吸到零件角點、邊、中心）' : '依序點兩個零件') + '</div>' +
      (r ? '<table><tr><td>水平 ΔX</td><td><b>' + r.dx + '</b></td></tr><tr><td>垂直 ΔY</td><td><b>' + r.dy + '</b></td></tr><tr><td>斜距</td><td><b>' + r.dist + '</b></td></tr><tr><td>角度</td><td>' + r.ang + '°</td></tr>' + (r.dz != null ? '<tr><td>前後深度差</td><td>' + r.dz + '</td></tr>' : '') + '</table>' +
        '<div class="row" style="margin-top:6px"><button id="mKeep">留成尺寸標註</button><button id="mClear">清除</button></div>' : '');
    const sel = box.querySelector('#mMode'); sel.value = S.measureMode;
    sel.onchange = () => { S.measureMode = sel.value; S.measure = null; PL.showMeasure(); PL.renderOverlay(); };
    const k = box.querySelector('#mKeep'); if (k) k.onclick = () => {
      PL.commit(); const s = PL.curSurface(), a = r.p1, b = r.p2;
      if (r.dx > 0.05) s.items.push({ id: PL.uid(), kind: 'dim', orient: 'h', x1: a[0], y1: a[1], x2: b[0], y2: a[1], off: 0 });
      if (r.dy > 0.05) s.items.push({ id: PL.uid(), kind: 'dim', orient: 'v', x1: b[0], y1: a[1], x2: b[0], y2: b[1], off: 0 });
      if (r.dx > 0.05 && r.dy > 0.05) s.items.push({ id: PL.uid(), kind: 'dim', orient: 'a', x1: a[0], y1: a[1], x2: b[0], y2: b[1], off: 0 });
      S.measure = null; PL.refresh(); PL.showMeasure(); PL.toast('已留在圖上');
    };
    const c = box.querySelector('#mClear'); if (c) c.onclick = () => { S.measure = null; PL.showMeasure(); PL.renderOverlay(); };
  };
  let lastDown = { id: null, t: 0 }, markIssue = null;
  function openItem(it) {
    if (it.kind === 'part') PL.openPartEditor(it.p, true);
    if (it.kind === 'note') PL.askText('文字', it.text, t => { PL.commit(); it.text = t; PL.refresh(); });
  }
  function down(ev) {
    const svg = document.getElementById('svg');
    if (ev.button === 1 || S.tool === 'pan' || spaceDown) { startPan(ev); return; }
    if (ev.button !== 0) return;
    const p = PL.toMM(ev), s = PL.curSurface();
    let g = ev.target.closest && ev.target.closest('[data-id]');
    const mark = ev.target.closest && ev.target.closest('[data-issue]');
    markIssue = null;
    if (mark) {
      // 問題標記蓋在零件上時，照樣可以拖這顆零件；沒拖動只是點一下，就選取並顯示這個問題
      const iss = S.issues[+mark.dataset.issue];
      // 量測、標註等工具點到標記時，也當成點到下面的零件
      const under = document.elementsFromPoint(ev.clientX, ev.clientY).map(e => e.closest && e.closest('[data-id]')).find(Boolean);
      if (!under) { PL.gotoIssue(iss); return; }
      g = under; markIssue = S.tool === 'select' ? iss : null;
    }
    const handle = ev.target.getAttribute && ev.target.getAttribute('data-handle');
    if (handle) { const it = PL.byId(ev.target.getAttribute('data-hid')); PL.commit(); drag = { mode: 'handle', it: it, end: handle, r0: PL.rect(it), p0: p }; return; }
    const it = g ? PL.byId(g.dataset.id) : null;
    if (S.tool === 'measure') {
      if (S.measureMode === 'point') {
        const q = snapPoint(p);
        if (!S.measure || S.measure.res || !S.measure.p1) S.measure = { p1: q };
        else S.measure = { p1: S.measure.p1, p2: q, res: PL.measurePoints(S.measure.p1, q) };
      } else if (it && it.kind !== 'dim') {
        if (!S.measure || S.measure.res || !S.measure.a) { S.measure = { a: it }; S.sel = new Set([it.id]); PL.render(); }
        else if (S.measure.a !== it) { S.measure = { a: S.measure.a, b: it, res: PL.measureItems(S.measure.a, it, S.measureMode) }; S.sel = new Set([S.measure.a.id, it.id]); PL.render(); }
      }
      PL.showMeasure(); PL.renderOverlay(); return;
    }
    if (S.tool === 'dim') {
      const q = snapPoint(p);
      if (!S.draft) { S.draft = { x0: q[0], y0: q[1], x1: q[0], y1: q[1], dim: true }; }
      else {
        const d = S.draft; S.draft = null; PL.commit();
        const dx = Math.abs(q[0] - d.x0), dy = Math.abs(q[1] - d.y0);
        const orient = ev.shiftKey ? 'a' : (dx >= dy ? 'h' : 'v');
        s.items.push({ id: PL.uid(), kind: 'dim', orient: orient, x1: d.x0, y1: d.y0, x2: orient === 'v' ? d.x0 : q[0], y2: orient === 'h' ? d.y0 : q[1], off: 0 });
        PL.refresh();
      }
      PL.renderOverlay(); return;
    }
    if (S.tool.indexOf('duct') === 0 || S.tool.indexOf('rail') === 0) {
      const q = [Math.round(p[0] / 5) * 5, Math.round(p[1] / 5) * 5];
      drag = { mode: 'draw', x0: q[0], y0: q[1] }; S.draft = { x0: q[0], y0: q[1], x1: q[0], y1: q[1] }; return;
    }
    // 放一段文字後回到選取工具（像其他繪圖軟體），之後雙擊文字就是改字，不會又新增一段
    if (S.tool === 'note') { PL.setTool('select'); PL.askText('文字', '', t => { if (!t) return; PL.commit(); const n = { id: PL.uid(), kind: 'note', x: PL.r1(p[0]), y: PL.r1(p[1]), text: t, h: 10 }; s.items.push(n); S.sel = new Set([n.id]); PL.refresh(); }); return; }
    // 選取工具
    if (it) {
      // 雙擊：按下時畫面會重畫，瀏覽器的 dblclick 收不到，所以自己算兩下的間隔
      const now = Date.now();
      if (!ev.shiftKey && !ev.ctrlKey && lastDown.id === it.id && now - lastDown.t < 450) { lastDown = { id: null, t: 0 }; markIssue = null; openItem(it); return; }
      lastDown = { id: it.id, t: now };
      if (ev.shiftKey || ev.ctrlKey) { if (S.sel.has(it.id)) S.sel.delete(it.id); else S.sel.add(it.id); PL.refresh(); return; }
      if (!S.sel.has(it.id)) S.sel = new Set([it.id]);
      const items = PL.selItems().filter(i => !i.locked && i.kind !== 'dim');
      drag = { mode: 'move', p0: p, prim: it, start: items.map(i => [i, i.x, i.y]), moved: false };
      PL.refresh(true); PL.updatePanels(); return;
    }
    S.sel.clear(); drag = { mode: 'band', p0: p }; S.band = { x0: p[0], y0: p[1], x1: p[0], y1: p[1] }; PL.refresh();
  }
  function startPan(ev) { const v = PL.curView(); drag = { mode: 'pan', cx: ev.clientX, cy: ev.clientY, vx: v.x, vy: v.y }; ev.preventDefault(); }
  function move(ev) {
    const p = S.proj ? PL.toMM(ev) : [0, 0];
    if (S.proj) document.getElementById('stCursor').textContent = '游標 X ' + p[0].toFixed(1) + '　Y ' + p[1].toFixed(1) + ' mm';
    if (S.draft && S.draft.dim && !drag) { const q = snapPoint(p); S.draft.x1 = q[0]; S.draft.y1 = q[1]; PL.renderOverlay(); }
    if (!drag) return;
    const s = PL.curSurface();
    if (drag.mode === 'pan') { const v = PL.curView(); v.x = drag.vx + ev.clientX - drag.cx; v.y = drag.vy + ev.clientY - drag.cy; PL.render(); return; }
    if (drag.mode === 'band') { S.band.x1 = p[0]; S.band.y1 = p[1]; PL.renderOverlay(); return; }
    if (drag.mode === 'draw') {
      const horiz = S.tool.slice(-1) === 'h';
      S.draft.x1 = horiz ? Math.round(p[0] / 5) * 5 : drag.x0; S.draft.y1 = horiz ? drag.y0 : Math.round(p[1] / 5) * 5; PL.renderOverlay(); return;
    }
    if (drag.mode === 'handle') {
      const it = drag.it, r = drag.r0, dx = p[0] - drag.p0[0], dy = p[1] - drag.p0[1];
      if (it.orient === 'h') { if (drag.end === 'b') it.len = PL.r1(Math.max(20, r.w + dx)); else { const nx = Math.min(r.x + r.w - 20, r.x + dx); it.x = PL.r1(nx); it.len = PL.r1(r.x + r.w - nx); } }
      else { if (drag.end === 'b') it.len = PL.r1(Math.max(20, r.h + dy)); else { const ny = Math.min(r.y + r.h - 20, r.y + dy); it.y = PL.r1(ny); it.len = PL.r1(r.y + r.h - ny); } }
      if (!ev.altKey) { // 端點吸到安裝面邊緣與直線槽
        const tol = 12 / PL.curView().z;
        if (it.orient === 'h') { const e = it.x + it.len; [0, s.W].concat(s.items.filter(q => q.kind === 'duct' && q.orient === 'v').map(q => q.x)).forEach(t => { if (Math.abs(e - t) < tol && drag.end === 'b') it.len = PL.r1(t - it.x); }); }
      }
      PL.render(); return;
    }
    if (drag.mode === 'move') {
      const dx = p[0] - drag.p0[0], dy = p[1] - drag.p0[1];
      if (!drag.moved && Math.hypot(dx, dy) * PL.curView().z < 3) return;
      if (!drag.moved) { drag.moved = true; PL.commit(); }
      const prim = drag.start.find(x => x[0] === drag.prim) || drag.start[0]; if (!prim) return;
      prim[0].x = PL.r1(prim[1] + dx); prim[0].y = PL.r1(prim[2] + dy);
      let res = { guides: [] };
      if (!ev.altKey) { const ids = new Set(drag.start.map(x => x[0].id)); res = PL.snapItem(S.proj, s, prim[0], s.items.filter(i => !ids.has(i.id)), 12 / PL.curView().z); }
      const ddx = prim[0].x - prim[1], ddy = prim[0].y - prim[2];
      drag.start.forEach(x => { if (x !== prim) { x[0].x = PL.r1(x[1] + ddx); x[0].y = PL.r1(x[2] + ddy); } });
      S.guides = res.guides || [];
      document.getElementById('stSnap').textContent = (res.x || res.y) ? '吸附：' + [res.x, res.y].filter(Boolean).join('、') : '';
      PL.refresh(true); return;
    }
  }
  function up(ev) {
    if (!drag) return;
    const s = PL.curSurface(), d = drag; drag = null;
    if (d.mode === 'band') {
      const b = S.band; S.band = null;
      const x = Math.min(b.x0, b.x1), y = Math.min(b.y0, b.y1), w = Math.abs(b.x1 - b.x0), h = Math.abs(b.y1 - b.y0), inside = b.x1 > b.x0;
      if (w > 1 || h > 1) s.items.forEach(it => { const r = PL.rect(it); const hit = inside ? (r.x >= x && r.y >= y && r.x + r.w <= x + w && r.y + r.h <= y + h) : PL.hit(r, { x: x, y: y, w: w, h: h }); if (hit) S.sel.add(it.id); });
      PL.refresh(); return;
    }
    if (d.mode === 'draw') {
      const dr = S.draft; S.draft = null;
      const horiz = S.tool.slice(-1) === 'h', isDuct = S.tool.indexOf('duct') === 0;
      let x = Math.min(dr.x0, dr.x1), y = Math.min(dr.y0, dr.y1), len = horiz ? Math.abs(dr.x1 - dr.x0) : Math.abs(dr.y1 - dr.y0);
      if (len < 20) { len = horiz ? Math.max(100, s.W - x - 10) : Math.max(100, s.H - y - 10); }
      PL.commit();
      const it = isDuct ? PL.makeDuct(S.proj.settings.duct, horiz ? 'h' : 'v', x, y, len) : PL.makeRail(horiz ? 'h' : 'v', x, y, len);
      s.items.push(it); PL.snapItem(S.proj, s, it, s.items, 12 / PL.curView().z);
      S.sel = new Set([it.id]); PL.refresh(); return;
    }
    if (d.mode === 'move' || d.mode === 'handle') { S.guides = []; document.getElementById('stSnap').textContent = ''; PL.refresh(); }
    if (d.mode === 'move' && !d.moved && markIssue) { const i = markIssue; markIssue = null; PL.showIssue(i); }
    if (d.mode === 'pan') PL.render();
  }
  function wheel(ev) {
    ev.preventDefault();
    const v = PL.curView(), r = document.getElementById('svg').getBoundingClientRect();
    const mx = ev.clientX - r.left, my = ev.clientY - r.top, k = ev.deltaY < 0 ? 1.15 : 1 / 1.15;
    const nz = Math.max(0.05, Math.min(20, v.z * k));
    v.x = mx - (mx - v.x) * nz / v.z; v.y = my - (my - v.y) * nz / v.z; v.z = nz;
    PL.render(); PL.updateStatus && PL.updateStatus();
  }
  PL.zoomBy = function (k) { const v = PL.curView(), w = document.getElementById('canvasWrap'); const mx = w.clientWidth / 2, my = w.clientHeight / 2, nz = Math.max(0.05, Math.min(20, v.z * k)); v.x = mx - (mx - v.x) * nz / v.z; v.y = my - (my - v.y) * nz / v.z; v.z = nz; PL.render(); PL.updateStatus(); };
  PL.fit = function () { const s = PL.curSurface(); S.views[s.id] = PL.fitView(s); PL.render(); PL.updateStatus(); };
  // 點圖上的問題標記：選取相關零件、下方切到檢查結果並標出這一筆，畫面不跳
  PL.showIssue = function (i) {
    if (!i) return; S.sel = new Set(i.ids); PL.refresh();
    const tab = document.querySelector('[data-bt=issues]'); if (tab) tab.click();
    const k = S.issues.findIndex(x => x.msg === i.msg), row = document.querySelector('#bt-issues [data-i="' + k + '"]');
    if (row) { row.classList.add('hot'); row.scrollIntoView({ block: 'nearest' }); }
    PL.toast(i.msg, 5000);
  };
  PL.gotoIssue = function (i) {
    if (!i) return; S.surf = i.s; S.sel = new Set(i.ids);
    const v = PL.curView(), w = document.getElementById('canvasWrap');
    v.z = Math.max(v.z, 0.9); v.x = w.clientWidth / 2 - i.x * v.z; v.y = w.clientHeight / 2 - i.y * v.z; PL.refresh();
  };

  // ---------- 編輯動作 ----------
  PL.deleteSel = function () { const s = PL.curSurface(); const items = PL.selItems().filter(i => !i.locked); if (!items.length) return; PL.commit(); s.items = s.items.filter(i => items.indexOf(i) < 0); S.sel.clear(); PL.refresh(); };
  PL.copySel = function () { const it = PL.selItems(); if (it.length) { S.clip = JSON.parse(JSON.stringify(it)); PL.toast('已複製 ' + it.length + ' 個'); } };
  PL.paste = function (off) {
    if (!S.clip) return; const s = PL.curSurface(); PL.commit(); const ids = [];
    S.clip.forEach(c => { const it = JSON.parse(JSON.stringify(c)); it.id = PL.uid(); off = off == null ? 20 : off; if (it.kind === 'dim') { it.x1 += off; it.x2 += off; it.y1 += off; it.y2 += off; } else { it.x = PL.r1(it.x + off); it.y = PL.r1(it.y + off); } if (it.kind === 'part') it.tag = PL.nextTag(S.proj, it.p.dev, s); s.items.push(it); ids.push(it.id); });
    S.sel = new Set(ids); PL.refresh();
  };
  PL.rotateSel = function () { const items = PL.selItems().filter(i => i.kind === 'part' && !i.locked); if (!items.length) return; PL.commit(); items.forEach(it => { const c = PL.center(it); it.rot = ((it.rot || 0) + 90) % 360; const r = PL.rect(it); it.x = PL.r1(c[0] - r.w / 2); it.y = PL.r1(c[1] - r.h / 2); }); PL.refresh(); };
  PL.nudge = function (dx, dy) { const items = PL.selItems().filter(i => !i.locked); if (!items.length) return; PL.commit(); items.forEach(it => { if (it.kind === 'dim') { it.x1 += dx; it.x2 += dx; it.y1 += dy; it.y2 += dy; } else { it.x = PL.r1(it.x + dx); it.y = PL.r1(it.y + dy); } }); PL.refresh(); };

  PL.bindCanvas = function () {
    const svg = document.getElementById('svg');
    svg.addEventListener('mousedown', down);
    document.addEventListener('mousemove', move);
    document.addEventListener('mouseup', up);
    svg.addEventListener('wheel', wheel, { passive: false });
    // 雙擊在 down() 裡判斷（見 lastDown）
    svg.addEventListener('contextmenu', ev => ev.preventDefault());
    document.addEventListener('keydown', ev => {
      const tag = (ev.target.tagName || '').toLowerCase();
      if (tag === 'input' || tag === 'textarea' || tag === 'select' || !document.getElementById('modalBack').classList.contains('hidden')) return;
      if (ev.code === 'Space') { spaceDown = true; document.getElementById('svg').classList.add('pan'); ev.preventDefault(); return; }
      const k = ev.key.toLowerCase(), c = ev.ctrlKey || ev.metaKey;
      // Ctrl+Shift+Z 是重做，要先判斷，不然會被當成 Ctrl+Z 復原
      if (c && (k === 'y' || (ev.shiftKey && k === 'z'))) { ev.preventDefault(); PL.redo(); }
      else if (c && k === 'z') { ev.preventDefault(); PL.undo(); }
      else if (c && k === 'c') { PL.copySel(); }
      else if (c && k === 'v') { PL.paste(); }
      else if (c && k === 'd') { ev.preventDefault(); PL.copySel(); PL.paste(); }
      else if (c && k === 's') { ev.preventDefault(); PL.action('save'); }
      else if (c && k === 'a') { ev.preventDefault(); S.sel = new Set(PL.curSurface().items.map(i => i.id)); PL.refresh(); }
      else if (k === 'delete' || k === 'backspace') { PL.deleteSel(); }
      else if (k === 'escape') { S.sel.clear(); S.draft = null; S.measure = null; PL.setTool('select'); PL.refresh(); }
      else if (k === 'r' && !c) { PL.rotateSel(); }
      else if (k === 'v' && !c) PL.setTool('select'); else if (k === 'h') PL.setTool('pan'); else if (k === 'm') PL.setTool('measure'); else if (k === 'd') PL.setTool('dim');
      else if (k === 'f') PL.fit();
      else if (k === 'arrowleft') { ev.preventDefault(); PL.nudge(ev.shiftKey ? -10 : -1, 0); }
      else if (k === 'arrowright') { ev.preventDefault(); PL.nudge(ev.shiftKey ? 10 : 1, 0); }
      else if (k === 'arrowup') { ev.preventDefault(); PL.nudge(0, ev.shiftKey ? -10 : -1); }
      else if (k === 'arrowdown') { ev.preventDefault(); PL.nudge(0, ev.shiftKey ? 10 : 1); }
    });
    document.addEventListener('keyup', ev => { if (ev.code === 'Space') { spaceDown = false; document.getElementById('svg').classList.toggle('pan', S.tool === 'pan'); } });
    G.addEventListener('resize', () => PL.render());
  };
})(window);
