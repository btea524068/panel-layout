/* 盤面配置軟體：左側零件庫、右側屬性、下方面板、分頁、狀態列、選單 */
(function (G) {
  const PL = G.PL, S = PL.S, esc = PL.esc;
  const $ = id => document.getElementById(id);
  const openGroups = {};
  function fits(p, s) {
    const anywhere = ['tower', 'buzzer', 'light', 'socket'].indexOf(p.dev) >= 0;
    if (s.kind === 'plate') return p.mount !== 'door' || anywhere;
    if (s.kind === 'side') return p.mount === 'door' || p.mount === 'screw' || anywhere;
    return p.mount === 'door' || anywhere;
  }
  PL.renderLib = function () {
    const q = ($('libSearch').value || '').trim().toLowerCase(), fit = $('libFit').checked, s = PL.curSurface();
    const list = S.lib.filter(p => (!fit || fits(p, s)) && (!q || (p.model + ' ' + (p.name || '') + ' ' + p.brand + ' ' + p.cat).toLowerCase().indexOf(q) >= 0));
    const groups = {};
    list.forEach(p => { (groups[p.brand] = groups[p.brand] || {}); (groups[p.brand][p.cat] = groups[p.brand][p.cat] || []).push(p); });
    const order = ['三菱', '施耐德', 'EATON', '富士', 'OMRON', 'IDEC', 'PILZ', 'Acro', 'Schaffner', 'Phoenix', '町洋', '天得', '賀電', 'KAKU', 'PATLITE', 'TOCOS', 'Rittal', '台灣旋流', '舞光', '—', '通用'];
    const brands = Object.keys(groups).sort((a, b) => (order.indexOf(a) < 0 ? 99 : order.indexOf(a)) - (order.indexOf(b) < 0 ? 99 : order.indexOf(b)));
    const o = [];
    o.push('<div class="tg" data-g="__el">' + (openGroups.__el === false ? '▸' : '▾') + ' 盤面元素</div>');
    if (openGroups.__el !== false) {
      Object.keys(PL.DUCTS).forEach(k => o.push('<div class="li" data-el="duct:' + k + '"><span class="nm">線槽 ' + k + '（橫）</span><span class="sz">寬 ' + PL.DUCTS[k][0] + '</span></div>'));
      o.push('<div class="li" data-el="ductv:' + S.proj.settings.duct + '"><span class="nm">線槽 ' + S.proj.settings.duct + '（直）</span><span class="sz">拖曳放置</span></div>');
      o.push('<div class="li" data-el="rail:h"><span class="nm">DIN 軌 35×7.5（橫）</span><span class="sz">長度自訂</span></div>');
      o.push('<div class="li" data-el="rail:v"><span class="nm">DIN 軌 35×7.5（直）</span><span class="sz">長度自訂</span></div>');
    }
    brands.forEach(b => {
      const key = 'b:' + b, open = q ? true : !!openGroups[key];
      const n = Object.keys(groups[b]).reduce((s2, c) => s2 + groups[b][c].length, 0);
      o.push('<div class="tg" data-g="' + esc(key) + '">' + (open ? '▾ ' : '▸ ') + esc(b) + ' <span class="muted small">' + n + '</span></div>');
      if (!open) return;
      Object.keys(groups[b]).sort().forEach(c => {
        const k2 = key + '|' + c, open2 = q ? true : !!openGroups[k2];
        o.push('<div class="tg2" data-g="' + esc(k2) + '">' + (open2 ? '▾ ' : '▸ ') + esc(c) + ' <span class="muted small">' + groups[b][c].length + '</span></div>');
        if (!open2) return;
        groups[b][c].forEach(p => o.push('<div class="li" data-pid="' + esc(p.id) + '" title="' + esc((p.name || '') + ' ' + (p.note || '')) + '"><span class="nm"><span class="dot d-' + p.status + '"></span>' + esc(p.model) + '</span><span class="sz">' + (p.W ? PL.r1(p.W) + '×' + PL.r1(p.H) : '缺尺寸') + '</span></div>'));
      });
    });
    $('libTree').innerHTML = o.join('') || '<div class="pad muted">找不到符合的零件</div>';
  };
  PL.bindLib = function () {
    $('libSearch').addEventListener('input', PL.renderLib); $('libFit').addEventListener('change', PL.renderLib);
    $('libTree').addEventListener('click', ev => { const g = ev.target.closest('[data-g]'); if (!g) return; const k = g.dataset.g; openGroups[k] = k === '__el' ? openGroups[k] === false : !openGroups[k]; PL.renderLib(); });
    $('libTree').addEventListener('mousedown', ev => {
      const li = ev.target.closest('.li'); if (!li || ev.button !== 0) return;
      if (li.dataset.pid) { const p = S.lib.find(x => x.id === li.dataset.pid); PL.startLibDrag(ev, { part: p }, p.model); }
      if (li.dataset.el) {
        const [k, v] = li.dataset.el.split(':');
        PL.startLibDrag(ev, { element: li.dataset.el }, li.textContent);
        const upOnce = e => {
          document.removeEventListener('mouseup', upOnce);
          const r = $('svg').getBoundingClientRect(); if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) return;
          const p = PL.toMM(e), s = PL.curSurface(); PL.commit();
          let it;
          if (k === 'duct') it = PL.makeDuct(v, 'h', p[0] - 250, p[1], Math.min(500, s.W));
          else if (k === 'ductv') it = PL.makeDuct(v, 'v', p[0], p[1] - 250, Math.min(500, s.H));
          else it = PL.makeRail(v, v === 'h' ? p[0] - 250 : p[0], v === 'h' ? p[1] : p[1] - 250, 500);
          s.items.push(it); PL.snapItem(S.proj, s, it, s.items, 14 / PL.curView().z); S.sel = new Set([it.id]); PL.refresh();
        };
        document.addEventListener('mouseup', upOnce);
      }
    });
    $('libTree').addEventListener('dblclick', ev => { const li = ev.target.closest('.li[data-pid]'); if (li) PL.openPartEditor(S.lib.find(x => x.id === li.dataset.pid)); });
    $('leftTabs').addEventListener('click', ev => { const t = ev.target.closest('[data-lt]'); if (!t) return; document.querySelectorAll('#leftTabs span').forEach(x => x.classList.toggle('on', x === t)); ['lib', 'todo', 'macro'].forEach(k => $('lt-' + k).classList.toggle('hidden', k !== t.dataset.lt)); });
    $('botTabs').addEventListener('click', ev => { const t = ev.target.closest('[data-bt]'); if (!t) return; document.querySelectorAll('#botTabs span').forEach(x => x.classList.toggle('on', x === t)); ['issues', 'parts', 'cuts', 'space'].forEach(k => $('bt-' + k).classList.toggle('hidden', k !== t.dataset.bt)); });
    $('todoList').addEventListener('mousedown', ev => {
      const li = ev.target.closest('.li[data-model]'); if (!li || ev.button !== 0) return;
      const p = PL.findPart(S.lib, li.dataset.model);
      if (!p) { PL.toast('零件庫找不到 ' + li.dataset.model + '，請先新建這個零件'); return; }
      PL.startLibDrag(ev, { part: p, extra: li.dataset.desc ? { desc: li.dataset.desc } : null }, p.model);
    });
    $('macroList').addEventListener('mousedown', ev => {
      const del = ev.target.closest('[data-mdel]'); if (del) { ev.preventDefault(); const i = +del.dataset.mdel; PL.confirm('刪除組合「' + S.macros[i].name + '」？', () => { S.macros.splice(i, 1); PL.saveLibrary(); PL.renderMacros(); }); return; }
      const li = ev.target.closest('.li[data-mi]'); if (!li || ev.button !== 0) return;
      const m = S.macros[+li.dataset.mi]; PL.startLibDrag(ev, { macro: m }, m.name);
    });
    $('bt-issues').addEventListener('click', ev => { const r = ev.target.closest('[data-i]'); if (r) PL.gotoIssue(S.issues[+r.dataset.i]); });
  };
  function confirmBox(msg) { return G.confirm(msg); }
  PL.renderTodo = function () {
    const rows = PL.unplaced(S.proj);
    if (!rows.length) { $('todoList').innerHTML = '<div class="pad muted">還沒匯入料單。按「匯入料單 Excel」，表裡有「型號」和「數量」欄就行。</div>'; return; }
    $('todoList').innerHTML = rows.map(r => { const p = PL.findPart(S.lib, r.model); return '<div class="li" data-model="' + esc(r.model) + '" data-desc="' + esc(r.desc || '') + '" style="padding-left:10px"><span class="nm">' + (r.left ? '' : '✓ ') + esc(r.model) + (p ? '' : ' <span class="sev-err small">零件庫沒有</span>') + '</span><span class="sz">' + (r.left ? '還剩 ' + r.left + '／' + r.qty : '已放完') + '</span></div>'; }).join('');
  };
  PL.renderMacros = function () {
    $('macroList').innerHTML = S.macros.length ? S.macros.map((m, i) => '<div class="li" data-mi="' + i + '" style="padding-left:10px"><span class="nm">' + esc(m.name) + '</span><span class="sz">' + m.items.length + ' 個 <a href="#" data-mdel="' + i + '">刪除</a></span></div>').join('') : '<div class="pad muted">還沒有組合</div>';
  };
  // ---------- 安裝面分頁 ----------
  PL.renderTabs = function () {
    $('surfTabs').innerHTML = S.proj.surfaces.map(s => '<span data-sf="' + s.id + '" class="' + (s.id === S.surf ? 'on' : '') + '">' + esc(s.name) + '</span>').join('') + '<span class="add" data-sf="__add">＋ 新增安裝面</span>';
  };
  PL.bindTabs = function () {
    // 雙擊分頁改安裝面：第一下切換分頁時分頁列會重畫，瀏覽器的 dblclick 會失效，所以自己算兩下的間隔
    let lastSf = null, lastT = 0;
    $('surfTabs').addEventListener('click', ev => {
      const t = ev.target.closest('[data-sf]'); if (!t) return;
      if (t.dataset.sf === '__add') { PL.openSurfaceDialog(null); return; }
      const now = Date.now(), sf = t.dataset.sf;
      if (sf === lastSf && now - lastT < 450) { lastSf = null; PL.openSurfaceDialog(S.proj.surfaces.find(s => s.id === sf)); return; }
      lastSf = sf; lastT = now;
      if (S.surf !== sf) { S.surf = sf; S.sel.clear(); S.measure = null; PL.refresh(); }
    });
  };
  // ---------- 屬性 ----------
  function f(label, html) { return '<label class="f"><span>' + label + '</span>' + html + '</label>'; }
  function num(key, v, step) { return '<input type="number" data-k="' + key + '" value="' + (v == null ? '' : PL.r1(v)) + '" step="' + (step || 1) + '">'; }
  PL.renderProps = function () {
    const s = PL.curSurface(), items = PL.selItems(), o = [];
    if (!items.length) {
      const u = PL.usage(s);
      o.push('<div class="sec">安裝面</div>', f('名稱', '<input type="text" data-sk="name" value="' + esc(s.name) + '">'), f('種類', esc(PL.SURFACE_KINDS[s.kind] || s.kind)),
        f('寬', '<input type="number" data-sk="W" value="' + s.W + '">'), f('高', '<input type="number" data-sk="H" value="' + s.H + '">'));
      if (s.mapX != null && s.kind !== 'plate') o.push('<div class="small muted">對到主盤的位置（檢查門後底座用）</div>', f('X 位移', '<input type="number" data-sk="mapX" value="' + PL.r1(s.mapX) + '">'), f('Y 位移', '<input type="number" data-sk="mapY" value="' + PL.r1(s.mapY) + '">'));
      o.push('<div class="sec">使用狀況</div><div class="small">零件（含散熱區）佔可用面積 <b>' + u.pct + '%</b></div>');
      o.push('<div class="sec">箱體</div><div class="small">' + S.proj.enclosure.W + ' × ' + S.proj.enclosure.H + ' × ' + S.proj.enclosure.D + '（' + (S.proj.enclosure.doors === 'double' ? '雙門' : '單門') + '）</div>', f('背板到門', '<input type="number" data-ek="room" value="' + (S.proj.enclosure.D - (S.proj.enclosure.setback || 30)) + '"> mm'));
      o.push('<div class="row" style="margin-top:8px"><button data-act="surfaceEdit">改這個面</button><button data-act="enclosure">箱體設定…</button></div>');
    } else if (items.length > 1) {
      o.push('<div class="sec">選取 ' + items.length + ' 個</div><div class="row"><button data-al="left">靠左</button><button data-al="right">靠右</button><button data-al="top">靠上</button><button data-al="bottom">靠下</button><button data-al="hcenter">水平置中</button><button data-al="vcenter">垂直置中</button></div>',
        '<div class="row" style="margin-top:6px"><button data-al="dh">水平均分</button><button data-al="dv">垂直均分</button><button data-act="pack">排緊</button><button data-act="array">陣列複製</button></div>',
        '<div class="row" style="margin-top:6px"><button data-act="macroSave">存成組合</button><button data-act="lockSel">鎖定／解鎖</button><button data-act="del" class="danger">刪除</button></div>');
    } else {
      const it = items[0];
      if (it.kind === 'part') {
        const p = it.p, c = PL.clearOf(it), own = !!it.clear, isDoor = s.kind !== 'plate', ctr = PL.center(it);
        o.push('<div class="sec">零件 <span class="muted small">' + esc(p.brand) + '</span></div>', f('位號', '<input type="text" data-k="tag" value="' + esc(it.tag) + '">'), f('型號', '<b>' + esc(p.model) + '</b>'), f('說明', '<input type="text" data-k="desc" value="' + esc(it.desc || '') + '" placeholder="' + esc(p.name || p.cat) + '">'));
        o.push('<div class="sec">' + (isDoor ? '中心位置（mm）' : '位置（mm，左上角）') + '</div>');
        if (isDoor) o.push('<div class="grid2">' + f('X', num('cx', ctr[0], 0.5)) + f('Y', num('cy', ctr[1], 0.5)) + '</div>');
        else o.push('<div class="grid2">' + f('X', num('x', it.x, 0.5)) + f('Y', num('y', it.y, 0.5)) + '</div>');
        o.push('<div class="small muted">寬 ' + PL.r1(PL.rect(it).w) + ' × 高 ' + PL.r1(PL.rect(it).h) + ' × 深 ' + (p.D || '—') + '</div>');
        o.push(f('旋轉', '<select data-k="rot">' + [0, 90, 180, 270].map(r => '<option value="' + r + '"' + ((it.rot || 0) === r ? ' selected' : '') + '>' + r + '°</option>').join('') + '</select>'));
        if (p.per) o.push(f('數量（極數）', num('count', it.count || 1)));
        o.push(f('安裝', esc({ din: 'DIN 軌', screw: '螺絲固定', door: '門板開孔', module: '裝在基板上' }[p.mount] || p.mount)));
        if (p.holes && p.holes.px) o.push('<div class="small muted">孔距 ' + p.holes.px + (p.holes.py ? ' × ' + p.holes.py : '') + '，孔徑 Ø' + p.holes.d + '</div>');
        o.push('<div class="sec">散熱／間距（mm）</div>');
        o.push('<div class="grid2">' + ['t', 'b', 'l', 'r'].map(k => f({ t: '上', b: '下', l: '左', r: '右' }[k], '<input type="number" data-ck="' + k + '" value="' + c[k] + '"' + (own ? '' : ' disabled') + '>')).join('') + '</div>');
        o.push('<label class="ck"><input type="checkbox" data-k="ownClear"' + (own ? ' checked' : '') + '>這顆用自訂的散熱區</label>');
        o.push('<label class="ck"><input type="checkbox" data-k="clearDuct"' + (it.clearDuct ? ' checked' : '') + (own ? '' : ' disabled') + '>這顆的散熱區可以壓到線槽</label>');
        o.push('<div class="small muted">預設不能壓到線槽；改這裡只影響這一顆' + (p.source ? '。來源：' + esc(p.source) : '') + '</div>');
        if (isDoor) {
          if (p.base) o.push('<div class="sec">門後底座</div><div class="small">' + p.base.W + ' × ' + p.base.H + '，門後深 ' + p.base.D + '</div>');
          if (p.cutout) o.push('<div class="sec">開孔</div><div class="small">' + (p.cutout.shape === 'circle' ? '圓孔 Ø' + p.cutout.d + (p.cutout.notch ? '（防轉缺口 ' + p.cutout.notch + '）' : '') : '方孔 ' + p.cutout.w + ' × ' + p.cutout.h) + '</div>');
          if (p.nameplate) o.push('<div class="sec">銘牌</div><label class="ck"><input type="checkbox" data-k="npOn"' + (it.np && it.np.on ? ' checked' : '') + '>要銘牌（自動帶入 ' + esc(p.nameplate.model) + '）</label>' + (p.nameplate.shape !== 'circle' ? f('銘牌文字', '<input type="text" data-k="npText" value="' + esc((it.np && it.np.text) || '') + '" placeholder="' + esc(it.desc || '') + '">') : ''));
          if (p.pitch) o.push('<div class="small muted">型錄最小中心距 橫 ' + p.pitch.h + ' × 直 ' + p.pitch.v + '</div>');
        }
        o.push('<div class="sec">其他</div>', f('發熱量 W', '<input type="number" data-k="heatW" value="' + (it.heatW != null ? it.heatW : (p.heatW != null ? p.heatW : '')) + '" placeholder="未知" step="0.1">'));
        o.push('<label class="ck"><input type="checkbox" data-k="locked"' + (it.locked ? ' checked' : '') + '>鎖定位置</label>');
        o.push('<div class="row" style="margin-top:8px"><button data-act="rotate">旋轉 90°</button><button data-act="editPart">編輯零件資料</button><button data-act="del" class="danger">刪除</button></div>');
      } else if (it.kind === 'duct' || it.kind === 'rail') {
        o.push('<div class="sec">' + (it.kind === 'duct' ? '線槽' : 'DIN 軌') + '</div>');
        if (it.kind === 'duct') o.push(f('規格', '<select data-k="size">' + Object.keys(PL.DUCTS).map(k => '<option' + (k === it.size ? ' selected' : '') + '>' + k + '</option>').join('') + '</select>'));
        else o.push(f('規格', '<select data-k="type">' + Object.keys(PL.RAILS).map(k => '<option' + (k === (it.type || '35x7.5') ? ' selected' : '') + '>' + k + '</option>').join('') + '</select>'));
        o.push(f('方向', '<select data-k="orient"><option value="h"' + (it.orient === 'h' ? ' selected' : '') + '>橫</option><option value="v"' + (it.orient === 'v' ? ' selected' : '') + '>直</option></select>'));
        o.push('<div class="grid2">' + f('X', num('x', it.x, 0.5)) + f('Y', num('y', it.y, 0.5)) + '</div>', f('長度', num('len', it.len)));
        o.push('<div class="row"><button data-act="fullLen">拉滿到兩邊線槽</button><button data-act="del" class="danger">刪除</button></div>');
      } else if (it.kind === 'dim') {
        o.push('<div class="sec">尺寸標註</div>', f('方向', '<select data-k="orient"><option value="h"' + (it.orient === 'h' ? ' selected' : '') + '>水平</option><option value="v"' + (it.orient === 'v' ? ' selected' : '') + '>垂直</option><option value="a"' + (it.orient === 'a' ? ' selected' : '') + '>斜向</option></select>'), f('偏移', num('off', it.off || 0)), '<div class="row"><button data-act="del" class="danger">刪除</button></div>');
      } else if (it.kind === 'note') {
        o.push('<div class="sec">文字</div>', f('內容', '<input type="text" data-k="text" value="' + esc(it.text) + '">'), f('字高', num('h', it.h || 8)), '<div class="row"><button data-act="del" class="danger">刪除</button></div>');
      }
    }
    $('props').innerHTML = o.join('');
  };
  PL.bindProps = function () {
    const box = $('props');
    box.addEventListener('change', ev => {
      const t = ev.target, s = PL.curSurface();
      if (t.dataset.sk) { PL.commit(); s[t.dataset.sk] = t.type === 'number' ? +t.value : t.value; PL.later(PL.refresh); return; }
      if (t.dataset.ek) { PL.commit(); S.proj.enclosure.setback = S.proj.enclosure.D - (+t.value); PL.later(PL.refresh); return; }
      const it = PL.selItems()[0]; if (!it) return;
      PL.commit();
      const k = t.dataset.k, v = t.type === 'checkbox' ? t.checked : (t.type === 'number' ? (t.value === '' ? null : +t.value) : t.value);
      if (t.dataset.ck) { it.clear = Object.assign({}, PL.clearOf(it), { [t.dataset.ck]: +t.value }); }
      else if (k === 'ownClear') { it.clear = v ? Object.assign({}, it.p.clear || { t: 0, b: 0, l: 0, r: 0 }) : null; if (!v) it.clearDuct = false; }
      else if (k === 'cx' || k === 'cy') { const r = PL.rect(it); if (k === 'cx') it.x = PL.r1(v - r.w / 2); else it.y = PL.r1(v - r.h / 2); }
      else if (k === 'rot') { const c = PL.center(it); it.rot = +v; const r = PL.rect(it); it.x = PL.r1(c[0] - r.w / 2); it.y = PL.r1(c[1] - r.h / 2); }
      else if (k === 'npOn') { it.np = Object.assign({}, it.np, { on: v }); }
      else if (k === 'npText') { it.np = Object.assign({}, it.np, { text: v }); }
      else if (k === 'count') it.count = Math.max(1, Math.round(v || 1));
      else if (k === 'orient' && (it.kind === 'duct' || it.kind === 'rail')) it.orient = v;
      else it[k] = v;
      PL.later(PL.refresh);
    });
    box.addEventListener('click', ev => {
      const b = ev.target.closest('button'); if (!b) return;
      if (b.dataset.al) { const items = PL.selItems(); PL.commit(); if (b.dataset.al === 'dh') PL.distribute(items, 'h'); else if (b.dataset.al === 'dv') PL.distribute(items, 'v'); else PL.align(items, b.dataset.al); PL.refresh(); }
      if (b.dataset.act) PL.action(b.dataset.act);
    });
  };
  // ---------- 下方面板 ----------
  PL.renderBottom = function () {
    const iss = S.issues;
    const cnt = { err: 0, warn: 0, info: 0 }; iss.forEach(i => cnt[i.sev]++);
    document.querySelector('[data-bt=issues]').textContent = '檢查結果（' + iss.length + '）';
    const sname = id => (S.proj.surfaces.find(s => s.id === id) || {}).name || '';
    $('bt-issues').innerHTML = iss.length ? iss.map((i, k) => '<div class="iss" data-i="' + k + '"><b class="sev-' + i.sev + '">' + (i.sev === 'info' ? 'ⓘ ' : '⚠ ') + esc(i.type) + '</b><span class="muted">' + esc(sname(i.s)) + '</span>　' + esc(i.msg) + '</div>').join('') + '<div class="small muted">點一筆會跳到那個位置；檢查項目和預設值在「檢查 ▸ 檢查設定」</div>' : '<div class="sev-info">✓ 沒有發現問題</div>';
    const bom = PL.bomRows(S.proj);
    document.querySelector('[data-bt=parts]').textContent = '零件清單（' + bom.reduce((a, b) => a + b.qty, 0) + '）';
    $('bt-parts').innerHTML = '<div class="row" style="margin:4px 0"><button data-act="exportBom">匯出 Excel</button><button data-act="exportTags">位號標籤 CSV</button></div><table class="t"><thead><tr><th>位號</th><th>品名</th><th>廠牌</th><th>型號</th><th>數量</th><th>安裝面</th></tr></thead><tbody>' +
      bom.map(b => '<tr><td>' + esc(b.tags) + '</td><td>' + esc(b.name || b.cat) + '</td><td>' + esc(b.brand) + '</td><td>' + esc(b.model) + '</td><td>' + b.qty + '</td><td>' + esc(b.surfaces) + '</td></tr>').join('') + '</tbody></table>';
    const cl = PL.cutList(S.proj);
    $('bt-cuts').innerHTML = '<table class="t"><thead><tr><th>項目</th><th>總長 mm</th><th>約幾支 2 m</th></tr></thead><tbody>' + cl.sum.map(x => '<tr><td>' + esc(x.name) + '</td><td>' + x.len + '</td><td>' + x.bars2m + '</td></tr>').join('') + '</tbody></table>' +
      '<div class="small muted" style="margin-top:6px">明細</div><table class="t"><tbody>' + cl.rows.map(r => '<tr><td>' + esc(r.surface) + '</td><td>' + esc(r.name) + '</td><td>' + r.len + '</td></tr>').join('') + '</tbody></table>';
    const h = PL.heat(S.proj), hs = S.proj.settings.heat;
    $('bt-space').innerHTML = '<div style="display:flex;gap:24px;flex-wrap:wrap"><div><b>空間</b><table class="t" style="width:auto"><tbody>' + S.proj.surfaces.filter(s => s.kind === 'plate').map(s => { const u = PL.usage(s); return '<tr><td>' + esc(s.name) + '</td><td>已用 ' + u.pct + '%</td><td>剩 ' + PL.r1(100 - u.pct) + '%</td></tr>'; }).join('') + '</tbody></table></div>' +
      '<div><b>發熱量估算</b>（IEC TR 60890 有效面積，k = 5.5 W/m²K）<div class="row" style="margin:4px 0">' +
      '<select data-hk="install">' + Object.keys(PL.AREA).map(k => '<option value="' + k + '"' + (hs.install === k ? ' selected' : '') + '>' + PL.AREA[k].zh + '</option>').join('') + '</select>' +
      '<label class="f">外氣 <input type="number" data-hk="ambient" value="' + hs.ambient + '" style="width:56px">°C</label><label class="f">盤內允許 <input type="number" data-hk="inside" value="' + hs.inside + '" style="width:56px">°C</label><label class="f">海拔 <input type="number" data-hk="altitude" value="' + (hs.altitude || 0) + '" style="width:64px">m</label></div>' +
      '<div>零件發熱合計 <b>' + h.P + ' W</b>，箱體有效散熱面積 ' + h.A + ' m²，自然散熱 ' + h.Qs + ' W。<br><b>' + esc(h.msg) + '</b></div>' +
      (h.unknown.length ? '<div class="small sev-warn">這些沒有發熱資料，沒算進去：' + esc(h.unknown.slice(0, 12).join('、')) + (h.unknown.length > 12 ? ' 等 ' + h.unknown.length + ' 個' : '') + '（在屬性填「發熱量 W」）</div>' : '') + '</div></div>';
  };
  PL.bindBottom = function () {
    $('bottom').addEventListener('change', ev => { const t = ev.target; if (!t.dataset.hk) return; PL.commit(); S.proj.settings.heat[t.dataset.hk] = t.type === 'number' ? +t.value : t.value; PL.later(PL.renderBottom); });
    $('bottom').addEventListener('click', ev => { const b = ev.target.closest('button[data-act]'); if (b) PL.action(b.dataset.act); });
  };
  PL.updateStatus = function () {
    const v = PL.curView(), sc = PL.SCHEMES.find(x => x.id === S.proj.settings.scheme);
    $('stZoom').textContent = '縮放 ' + Math.round(v.z * 100) + '%';
    $('stSel').textContent = S.sel.size ? '選取 ' + S.sel.size + ' 個' : '';
    $('stScheme').textContent = '位號：' + (sc ? sc.name.replace('（預設）', '') : '');
    const s = PL.curSurface(); $('stUse').textContent = s.kind === 'plate' ? '已用 ' + PL.usage(s).pct + '%' : '';
    $('stSave').textContent = S.dirty ? '尚未儲存' : (S.path ? '已儲存' : '');
    $('projTitle').textContent = '— ' + S.proj.name + (S.dirty ? ' *' : '');
    document.querySelectorAll('[data-snap]').forEach(b => b.classList.toggle('on', !!S.proj.settings.snap[b.dataset.snap]));
    document.querySelectorAll('[data-show]').forEach(b => b.classList.toggle('on', !!S.proj.settings.show[b.dataset.show]));
    const isDoor = s.kind !== 'plate'; document.querySelectorAll('.door-only').forEach(b => b.classList.toggle('hidden', !isDoor));
  };
  PL.updatePanels = function () { PL.renderTabs(); PL.renderProps(); PL.renderBottom(); PL.renderLib(); PL.renderTodo(); PL.renderMacros(); PL.updateStatus(); };
  // ---------- 選單 ----------
  PL.MENUS = {
    file: [['新建專案…', 'new'], ['開啟…', 'open'], ['從舊案建立新案…', 'fromOld'], ['儲存', 'save'], ['另存新檔…', 'saveAs'], ['-'], ['自動備份還原…', 'backups'], ['-'], ['專案設定…', 'projectSettings']],
    edit: [['復原', 'undo'], ['重做', 'redo'], ['-'], ['複製', 'copy'], ['貼上', 'paste'], ['刪除', 'del'], ['全選', 'selectAll'], ['-'], ['旋轉 90°', 'rotate'], ['陣列複製…', 'array'], ['排緊', 'pack'], ['鎖定／解鎖', 'lockSel'], ['-'], ['重新編號全部位號', 'renumber']],
    view: [['全圖', 'fit'], ['放大', 'zoomIn'], ['縮小', 'zoomOut'], ['-'], ['3D 預覽', 'view3d']],
    insert: [['橫線槽', 'tool:duct-h'], ['直線槽', 'tool:duct-v'], ['橫 DIN 軌', 'tool:rail-h'], ['直 DIN 軌', 'tool:rail-v'], ['文字', 'tool:note'], ['尺寸標註', 'tool:dim'], ['-'], ['新增安裝面…', 'addSurface']],
    lib: [['新建零件…', 'partNew'], ['零件庫管理…', 'libManage'], ['匯入料單（待放零件）…', 'bomImport'], ['把選取的存成組合…', 'macroSave']],
    check: [['立即檢查', 'check'], ['檢查設定…', 'checkSettings'], ['量測工具', 'tool:measure']],
    out: [['輸出 PDF…', 'exportPdf'], ['輸出 DXF…', 'exportDxf'], ['零件清單 Excel…', 'exportBom'], ['位號標籤 CSV…', 'exportTags'], ['-'], ['開啟匯出資料夾', 'openExport']],
    help: [['檢查更新', 'update'], ['快捷鍵', 'keys'], ['關於', 'about']]
  };
  PL.bindMenus = function () {
    const pop = $('menuPop');
    document.querySelectorAll('.menu').forEach(m => m.addEventListener('click', ev => {
      const r = m.getBoundingClientRect(); const items = PL.MENUS[m.dataset.menu];
      pop.innerHTML = items.map(i => i[0] === '-' ? '<hr>' : '<div data-act="' + i[1] + '">' + i[0] + '</div>').join('');
      pop.style.left = r.left + 'px'; pop.style.top = r.bottom + 'px'; pop.classList.remove('hidden'); ev.stopPropagation();
    }));
    pop.addEventListener('click', ev => { const d = ev.target.closest('[data-act]'); if (!d) return; pop.classList.add('hidden'); PL.action(d.dataset.act); });
    document.addEventListener('click', ev => { if (!ev.target.closest('#menuPop') && !ev.target.closest('.menu') && !ev.target.closest('[data-dd]')) pop.classList.add('hidden'); });
    document.querySelectorAll('[data-dd]').forEach(b => b.addEventListener('click', ev => {
      const r = b.getBoundingClientRect();
      const items = b.dataset.dd === 'align' ? [['靠左', 'al:left'], ['靠右', 'al:right'], ['靠上', 'al:top'], ['靠下', 'al:bottom'], ['水平置中', 'al:hcenter'], ['垂直置中', 'al:vcenter']] : [['水平均分', 'al:dh'], ['垂直均分', 'al:dv']];
      pop.innerHTML = items.map(i => '<div data-act="' + i[1] + '">' + i[0] + '</div>').join(''); pop.style.left = r.left + 'px'; pop.style.top = r.bottom + 'px'; pop.classList.remove('hidden'); ev.stopPropagation();
    }));
  };
})(window);
