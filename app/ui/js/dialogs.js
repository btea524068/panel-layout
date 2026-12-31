/* 盤面配置軟體：對話框 */
(function (G) {
  const PL = G.PL, S = PL.S, esc = PL.esc;
  const $ = id => document.getElementById(id);
  let modalStack = null;
  let modalGen = 0;
  PL.modal = function (title, body, buttons, width) {
    // 每次換新的內容區，前一個對話框掛的事件不會留下來
    const my = ++modalGen;
    $('modalX').onclick = () => PL.closeModal();
    const old = $('modalBody'), nb = old.cloneNode(false); old.parentNode.replaceChild(nb, old);
    $('modalTitle').textContent = title; nb.innerHTML = body;
    $('modal').style.width = width ? width + 'px' : '';
    const foot = $('modalFoot'); foot.innerHTML = '';
    (buttons || [{ label: '關閉' }]).forEach(b => {
      const el = document.createElement('button'); el.textContent = b.label; if (b.primary) el.className = 'primary'; if (b.danger) el.className = 'danger';
      if (b.id) el.id = b.id;
      // 按鈕做的事如果又開了別的對話框（例如「不儲存」接著開新建專案），就不要把新的那個關掉
      el.onclick = async () => { let keep = false; if (b.act) { try { keep = (await b.act()) === false; } catch (e) { console.error('對話框「' + title + '」執行失敗：', e && e.message || e); PL.toast('失敗：' + (e.message || e), 5000); keep = true; } } if (!keep && modalGen === my) PL.closeModal(); };
      foot.appendChild(el);
    });
    $('modalBack').classList.remove('hidden');
    return $('modalBody');
  };
  // 新零件的編號：廠牌-型號，去掉符號，跟現有的重複就加 -2、-3
  PL.newPartId = function (brand, model) {
    const base = (String(brand || '') + '-' + String(model || '')).replace(/[^A-Za-z0-9\u4e00-\u9fff]+/g, '-').replace(/^-+|-+$/g, '').toLowerCase() || 'part';
    let id = base, i = 2; while (S.lib.some(x => x.id === id)) id = base + '-' + i++;
    return id;
  };
  PL.closeModal = function () { $('modalBack').classList.add('hidden'); $('modalBody').innerHTML = ''; };
  PL.askText = function (title, value, cb) {
    PL.modal(title, '<input type="text" id="askTxt" style="width:100%;height:28px" value="' + esc(value || '') + '">', [{ label: '取消' }, { label: '確定', primary: true, act: () => cb($('askTxt').value) }], 420);
    setTimeout(() => { const t = $('askTxt'); if (t) { t.focus(); t.select(); t.onkeydown = e => { if (e.key === 'Enter') { cb(t.value); PL.closeModal(); } }; } }, 30);
  };
  PL.confirm = function (msg, cb) { PL.modal('確認', '<div>' + esc(msg) + '</div>', [{ label: '取消' }, { label: '確定', primary: true, act: cb }], 420); };
  const v = id => { const e = $(id); return e ? ((e.type === 'checkbox' || e.type === 'radio') ? e.checked : e.value) : null; };
  const nv = id => +v(id);
  function fld(label, html) { return '<label class="f"><span>' + label + '</span>' + html + '</label>'; }
  function inp(id, val, w, type) { return '<input type="' + (type || 'text') + '" id="' + id + '" value="' + esc(val == null ? '' : val) + '" style="width:' + (w || 160) + 'px">'; }
  function ck(id, label, on) { return '<label class="ck"><input type="checkbox" id="' + id + '"' + (on ? ' checked' : '') + '>' + label + '</label>'; }

  // ---------- 新建專案 ----------
  PL.openNewProject = function () {
    const boxes = (S.app.boxes && S.app.boxes.length ? S.app.boxes : PL.DEFAULT_BOXES);
    const b0 = boxes[0];
    const body = '<div class="cols" style="grid-template-columns:repeat(2,minmax(0,1fr))"><div>' +
      '<div class="sec">專案</div>' + fld('專案名稱', inp('npName', '新專案', 220)) + fld('客戶', inp('npCust', '', 220)) + fld('繪製者', inp('npDraft', S.app.drafter || '', 220)) +
      '<div class="sec">箱體</div><label class="ck"><input type="radio" name="npBox" id="npStd" checked>常用規格</label>' +
      fld('規格', '<select id="npBoxSel" style="width:260px">' + boxes.map((b, i) => '<option value="' + i + '">' + esc(b.name) + '</option>').join('') + '</select>') +
      '<label class="ck"><input type="radio" name="npBox" id="npCustom">自己輸入</label>' +
      '<div class="grid2">' + fld('外箱 寬', inp('npW', b0.W, 70, 'number')) + fld('外箱 高', inp('npH', b0.H, 70, 'number')) + fld('外箱 深', inp('npD', b0.D, 70, 'number')) + fld('門', '<select id="npDoors"><option value="double">雙門</option><option value="single">單門</option></select>') + '</div>' +
      '<button id="npAddBox">把這個尺寸加到常用規格</button></div><div>' +
      '<div class="sec">背板</div>' + ck('npAuto', '依外箱自動算（寬 −101、高 −104，可改）', true) + '<div class="grid2">' + fld('背板 寬', inp('npPW', b0.W - 101, 70, 'number')) + fld('背板 高', inp('npPH', b0.H - 104, 70, 'number')) + '</div>' +
      '<div class="sec">要排的安裝面（每個面一個分頁，之後也能加）</div><div class="grid2">' + ck('npMain', '主盤', true) + ck('npLdoor', '左門', true) + ck('npLside', '左側盤', false) + ck('npRdoor', '右門', true) + ck('npRside', '右側盤', false) + ck('npLpanel', '左側板（裝風扇、冷氣）', false) + ck('npBoxOn', '獨立操作箱', false) + ck('npRpanel', '右側板（裝風扇、冷氣）', false) + '</div>' +
      '<div class="sec">預設元素</div>' + fld('線槽', '<select id="npDuct">' + Object.keys(PL.DUCTS).map(k => '<option' + (k === '4565' ? ' selected' : '') + '>' + k + '</option>').join('') + '</select>') + ck('npStarter', '先自動放上下左右線槽和 DIN 軌（之後可改）', true) + '</div></div>';
    PL.modal('新建專案 — 箱體與安裝面', body, [{ label: '取消' }, { label: '建立', primary: true, id: 'npOk', act: createProject }], 900);
    const sync = () => { const b = boxes[+v('npBoxSel')]; if (v('npStd') && b) { $('npW').value = b.W; $('npH').value = b.H; $('npD').value = b.D; } if (v('npAuto')) { $('npPW').value = nv('npW') - 101; $('npPH').value = nv('npH') - 104; } };
    $('npBoxSel').onchange = sync; ['npW', 'npH'].forEach(id => $(id).oninput = () => { $('npCustom').checked = true; if (v('npAuto')) sync(); });
    $('npAuto').onchange = sync;
    $('npDoors').onchange = () => { const d = v('npDoors') === 'double'; $('npRdoor').checked = d; $('npLdoor').nextSibling.textContent = d ? '左門' : '門'; };
    $('npAddBox').onclick = () => { const b = { name: '自訂 ' + nv('npW') + '×' + nv('npH') + '×' + nv('npD'), W: nv('npW'), H: nv('npH'), D: nv('npD') }; S.app.boxes = (S.app.boxes && S.app.boxes.length ? S.app.boxes : PL.DEFAULT_BOXES.slice()).concat([b]); PL.saveApp(); PL.toast('已加到常用規格'); };
  };
  function createProject() {
    const doors = v('npDoors');
    const p = PL.newProject({ name: v('npName') || '新專案', customer: v('npCust'), drafter: v('npDraft'), W: nv('npW'), H: nv('npH'), D: nv('npD'), doors: doors,
      plateW: nv('npPW'), plateH: nv('npPH'), duct: v('npDuct'), checks: S.app.checks, snap: S.app.snap, show: S.app.show,
      surfaces: { main: v('npMain'), ldoor: doors === 'double' && v('npLdoor'), rdoor: doors === 'double' && v('npRdoor'), door: doors !== 'double' && v('npLdoor'), lside: v('npLside'), rside: v('npRside'), lpanel: v('npLpanel'), rpanel: v('npRpanel'), box: v('npBoxOn') } });
    if (!p.surfaces.length) { PL.toast('至少要選一個安裝面'); return false; }
    if (S.app.drafter !== v('npDraft')) { S.app.drafter = v('npDraft'); PL.saveApp(); }
    if (v('npStarter')) PL.starterLayout(p);
    PL.loadProject(p, null);
  }
  PL.starterLayout = function (p) {
    p.surfaces.filter(s => s.kind === 'plate').forEach(s => {
      const d = PL.DUCTS[p.settings.duct] || [45, 65], w = d[0], m = 20;
      s.items.push(PL.makeDuct(p.settings.duct, 'v', m, m, s.H - 2 * m), PL.makeDuct(p.settings.duct, 'v', s.W - m - w, m, s.H - 2 * m));
      const inner = s.W - 2 * m - 2 * w, rows = Math.max(2, Math.floor((s.H - 2 * m) / 250));
      const pitch = (s.H - 2 * m - w) / rows;
      for (let i = 0; i <= rows; i++) {
        const y = PL.r1(m + i * pitch);
        s.items.push(PL.makeDuct(p.settings.duct, 'h', m + w, y, inner));
        if (i < rows) s.items.push(PL.makeRail('h', m + w + 10, PL.r1(y + w + (pitch - w) / 2 - 17.5), inner - 20));
      }
    });
  };
  // ---------- 安裝面 ----------
  PL.openSurfaceDialog = function (sf) {
    const isNew = !sf; sf = sf || { name: '操作箱 ' + (S.proj.surfaces.length + 1), kind: 'box', W: 300, H: 200, mapX: null, mapY: null };
    const body = fld('名稱', inp('sfName', sf.name, 200)) + fld('種類', '<select id="sfKind">' + Object.keys(PL.SURFACE_KINDS).map(k => '<option value="' + k + '"' + (k === sf.kind ? ' selected' : '') + '>' + PL.SURFACE_KINDS[k] + '</option>').join('') + '</select>') +
      '<div class="grid2">' + fld('寬', inp('sfW', sf.W, 80, 'number')) + fld('高', inp('sfH', sf.H, 80, 'number')) + '</div>' +
      '<div class="small muted">門板要對到主盤時，填它的位移（主盤座標 = 門座標 + 位移）；不用就留空</div><div class="grid2">' + fld('X 位移', inp('sfMX', sf.mapX == null ? '' : sf.mapX, 80, 'number')) + fld('Y 位移', inp('sfMY', sf.mapY == null ? '' : sf.mapY, 80, 'number')) + '</div>';
    const btns = [{ label: '取消' }];
    if (!isNew) btns.unshift({ label: '刪除這個面', danger: true, act: () => { if (S.proj.surfaces.length < 2) { PL.toast('至少要留一個安裝面'); return false; } PL.confirm('刪除「' + sf.name + '」和上面的零件？', () => { PL.commit(); S.proj.surfaces = S.proj.surfaces.filter(x => x !== sf); S.surf = S.proj.surfaces[0].id; PL.refresh(); }); return false; } });
    btns.push({ label: isNew ? '新增' : '確定', primary: true, act: () => {
      PL.commit(); const o = isNew ? { id: 's_' + PL.uid(), items: [] } : sf;
      o.name = v('sfName') || '安裝面'; o.kind = v('sfKind'); o.W = nv('sfW'); o.H = nv('sfH'); o.mapX = v('sfMX') === '' ? null : nv('sfMX'); o.mapY = v('sfMY') === '' ? null : nv('sfMY');
      if (isNew) { S.proj.surfaces.push(o); S.surf = o.id; } delete S.views[o.id]; PL.refresh();
    } });
    PL.modal(isNew ? '新增安裝面' : '安裝面設定', body, btns, 460);
  };
  // ---------- 箱體（改目前專案，不會清掉零件） ----------
  PL.openEnclosure = function () {
    const e = S.proj.enclosure;
    const body = '<div class="grid2">' + fld('外箱 寬', inp('enW', e.W, 70, 'number')) + fld('外箱 高', inp('enH', e.H, 70, 'number')) + fld('外箱 深', inp('enD', e.D, 70, 'number')) + fld('門', '<select id="enDoors"><option value="double"' + (e.doors === 'double' ? ' selected' : '') + '>雙門</option><option value="single"' + (e.doors !== 'double' ? ' selected' : '') + '>單門</option></select>') + '</div>' +
      fld('背板到門 mm', inp('enRoom', PL.r1(e.D - (e.setback || 0)), 70, 'number')) +
      '<div class="small muted" style="margin-top:6px">這裡只改箱體尺寸（發熱估算、深度檢查用）。要加減安裝面用分頁上的「＋ 新增安裝面」，或雙擊分頁修改。</div>';
    PL.modal('箱體設定', body, [{ label: '取消' }, { label: '確定', primary: true, id: 'enOk', act: () => {
      PL.commit(); e.W = nv('enW'); e.H = nv('enH'); e.D = nv('enD'); e.doors = v('enDoors'); e.setback = PL.r1(e.D - nv('enRoom')); PL.refresh(); PL.toast('箱體已更新'); } }], 460);
  };
  // ---------- 專案設定 ----------
  PL.openProjectSettings = function () {
    const st = S.proj.settings;
    const rows = Object.keys(PL.DEVICES).map(k => { const d = PL.DEVICES[k]; return '<tr><td>' + esc(d.zh) + '</td>' + ['iec2019', 'iec2009', 'old', 'tw'].map(s => '<td' + (st.scheme === s ? ' style="background:#eef4fd;font-weight:700"' : '') + '>' + d[s] + '</td>').join('') + '<td><input type="text" data-code="' + k + '" value="' + esc((st.customCodes || {})[k] || '') + '" placeholder="' + d.iec2019 + '" style="width:60px"></td></tr>'; }).join('');
    const body = '<div class="cols" style="grid-template-columns:repeat(2,minmax(0,1fr))"><div><div class="sec">專案</div>' + fld('專案名稱', inp('psName', S.proj.name, 220)) + fld('客戶', inp('psCust', S.proj.customer, 220)) + fld('繪製', inp('psDraft', S.proj.drafter, 220)) + fld('審核', inp('psCheck', S.proj.checker || '', 220)) + fld('版次', inp('psRev', S.proj.rev || 'A', 60)) + fld('日期', inp('psDate', S.proj.date || '', 120)) +
      '<div class="sec">位號（元件編號）</div>' + fld('編號方式', '<select id="psScheme">' + PL.SCHEMES.map(s => '<option value="' + s.id + '"' + (s.id === st.scheme ? ' selected' : '') + '>' + s.name + '</option>').join('') + '</select>') +
      ck('psDash', '前面加 -（台灣慣用不加）', st.dash !== false) + fld('起始號', inp('psStart', st.startNo || 1, 60, 'number')) + ck('psPer', '每個安裝面分開編號', st.perSurface) + ck('psRenum', '確定後重新編號全部零件（由上而下、由左而右）', false) +
      '</div><div><div class="sec">公司資料（標題欄用，所有專案共用）</div>' + fld('公司名稱', inp('psCompany', S.app.company || '', 220)) +
      '<div class="sec">零件庫</div><div class="small">' + esc(S.libPath || '') + '</div><div class="row" style="margin-top:4px"><button id="psLibDir">改零件庫位置（公司共用碟）…</button></div>' +
      '<div class="small muted" style="margin-top:4px">改完馬上生效；新位置沒有零件庫時會把目前的複製一份過去</div></div></div>' +
      '<div class="sec">代碼對照表（藍色是目前選的；選「自訂」時用最右欄，空白就用國際標準）</div><div class="lib-table-wrap" style="max-height:34vh"><table class="t"><thead><tr><th>中文名稱</th><th>IEC 81346 2019</th><th>2009</th><th>舊式單字母</th><th>台灣慣用</th><th>自訂</th></tr></thead><tbody>' + rows + '</tbody></table></div>' +
      '<div class="small muted">代碼依 IEC 81346-2:2019 表；安全繼電器、人機、急停各家用法不同，可以用自訂改。</div>';
    PL.modal('專案設定', body, [{ label: '取消' }, { label: '確定', primary: true, act: () => {
      PL.commit(); const p = S.proj;
      p.name = v('psName'); p.customer = v('psCust'); p.drafter = v('psDraft'); p.checker = v('psCheck'); p.rev = v('psRev'); p.date = v('psDate');
      st.scheme = v('psScheme'); st.dash = v('psDash'); st.startNo = Math.max(0, nv('psStart') || 1); st.perSurface = v('psPer');
      st.customCodes = {}; document.querySelectorAll('[data-code]').forEach(i => { if (i.value.trim()) st.customCodes[i.dataset.code] = i.value.trim(); });
      if (v('psRenum')) PL.renumber(p);
      if (S.app.company !== v('psCompany')) { S.app.company = v('psCompany'); PL.saveApp(); }
      PL.refresh();
    } }], 860);
    $('psLibDir').onclick = async () => { const r = await PL.api('pick_library_folder'); if (!r) { PL.toast('沒有改'); return; } S.app.libDir = r.dir; S.libPath = r.libPath; S.lib = r.library.parts; S.macros = r.library.macros || S.macros; PL.renderLib(); PL.renderMacros(); PL.toast('零件庫改用 ' + r.libPath + '（共 ' + S.lib.length + ' 筆）', 6000); };
  };
  // ---------- 檢查設定 ----------
  const CHECK_ROWS = [['overlap', '零件重疊'], ['outside', '零件超出安裝面'], ['partGap', '零件和零件的最小間距', 'mm'], ['ductGap', '零件與線槽的最小距離', 'mm'], ['clear', '散熱間距（用零件庫的值，單顆可改）'], ['clearDuct', '散熱區不可以壓到線槽'], ['clearPart', '散熱區不可以壓到別的零件'],
    ['ductSpace', '上下線槽最小間距', 'mm'], ['doorPitch', '門板零件最小中心距、銘牌、底座互撞'], ['baseHit', '門後底座撞到背板零件（深度餘裕）', 'mm'], ['depth', '背板零件深度超過背板到門距離（餘裕）', 'mm'], ['reserve', '預留空間少於', '%']];
  PL.openCheckSettings = function () {
    const C = S.proj.settings.checks;
    const body = '<table class="t"><thead><tr><th>檢查項目</th><th>開關</th><th>數值</th></tr></thead><tbody>' + CHECK_ROWS.map(r => '<tr><td>' + r[1] + '</td><td><input type="checkbox" data-cn="' + r[0] + '"' + (C[r[0]] && C[r[0]].on ? ' checked' : '') + '></td><td>' + (r[2] ? '<input type="number" data-cv="' + r[0] + '" value="' + C[r[0]].v + '" style="width:70px"> ' + r[2] : '—') + '</td></tr>').join('') + '</tbody></table>' +
      '<div class="small muted" style="margin-top:6px">這些是這個專案的設定；按「存成公司預設」後，新專案就用這組數值。</div>';
    const read = () => { const o = JSON.parse(JSON.stringify(C)); document.querySelectorAll('[data-cn]').forEach(i => o[i.dataset.cn].on = i.checked); document.querySelectorAll('[data-cv]').forEach(i => o[i.dataset.cv].v = +i.value); return o; };
    PL.modal('檢查設定', body, [{ label: '還原預設', act: () => { PL.commit(); S.proj.settings.checks = JSON.parse(JSON.stringify(S.app.checks || PL.DEFAULT_CHECKS)); PL.refresh(); PL.openCheckSettings(); return false; } },
      { label: '存成公司預設', act: () => { S.app.checks = read(); PL.saveApp(); PL.toast('已存成公司預設'); return false; } },
      { label: '取消' }, { label: '確定', primary: true, act: () => { PL.commit(); S.proj.settings.checks = read(); PL.refresh(); } }], 640);
  };
  // ---------- 零件編輯器 ----------
  PL.openPartEditor = function (part, fromCanvas, onSaved) {
    const isNew = !part || part.__new; const p = JSON.parse(JSON.stringify(part || { brand: '', cat: '', dev: 'misc', model: '', name: '', W: 50, H: 50, D: 50, mount: 'din', status: 'ok', clear: { t: 0, b: 0, l: 0, r: 0 } }));
    const c = p.clear || { t: 0, b: 0, l: 0, r: 0 }, ho = p.holes || {}, cu = p.cutout || {}, ba = p.base || {}, npl = p.nameplate || {};
    const devOpts = Object.keys(PL.DEVICES).map(k => '<option value="' + k + '"' + (k === p.dev ? ' selected' : '') + '>' + PL.DEVICES[k].zh + '（' + PL.DEVICES[k].iec2019 + '）</option>').join('');
    const body = '<div class="cols" style="grid-template-columns:repeat(3,minmax(0,1fr))"><div>' +
      '<div class="sec">基本資料</div>' + fld('廠牌', inp('peBrand', p.brand, 150)) + fld('型號', inp('peModel', p.model, 150)) + fld('名稱', inp('peName', p.name, 150)) + fld('分類', inp('peCat', p.cat, 150)) +
      fld('種類（位號）', '<select id="peDev" style="width:150px">' + devOpts + '</select>') + fld('資料來源', inp('peSrc', p.source || '', 150)) + fld('備註', inp('peNote', p.note || '', 150)) +
      '<div class="sec">外形（mm）</div><div class="grid2">' + fld('寬 W', inp('peW', p.W, 64, 'number')) + fld('高 H', inp('peH', p.H, 64, 'number')) + fld('深 D', inp('peD', p.D, 64, 'number')) + fld('發熱 W', inp('peHeat', p.heatW == null ? '' : p.heatW, 64, 'number')) + '</div>' +
      ck('pePer', '端子台這類：寬是每極，放置時填數量', p.per) + fld('DIN 軌中心離上緣', inp('peRailY', p.railY == null ? '' : p.railY, 64, 'number')) +
      '</div><div><div class="sec">安裝方式</div>' + ['din:DIN35 軌', 'screw:螺絲固定', 'door:門板／側板開孔', 'module:裝在基板上'].map(x => { const [k, t] = x.split(':'); return '<label class="ck"><input type="radio" name="peMount" value="' + k + '"' + (p.mount === k ? ' checked' : '') + '>' + t + '</label>'; }).join('') +
      '<div class="grid2">' + fld('孔距 X', inp('peHx', ho.px || '', 60, 'number')) + fld('孔距 Y', inp('peHy', ho.py || '', 60, 'number')) + fld('孔徑 Ø', inp('peHd', ho.d || '', 60, 'number')) + '</div>' +
      '<div class="sec">開孔（門板、側板零件）</div>' + fld('形狀', '<select id="peCs"><option value="">不開孔</option><option value="circle"' + (cu.shape === 'circle' ? ' selected' : '') + '>圓孔</option><option value="rect"' + (cu.shape === 'rect' ? ' selected' : '') + '>方孔</option></select>') +
      '<div class="grid2">' + fld('圓孔 Ø', inp('peCd', cu.d || '', 60, 'number')) + fld('防轉缺口', inp('peCn', cu.notch || '', 60, 'number')) + fld('方孔 寬', inp('peCw', cu.w || '', 60, 'number')) + fld('方孔 高', inp('peCh', cu.h || '', 60, 'number')) + '</div>' +
      '<div class="sec">門後底座</div><div class="grid2">' + fld('寬', inp('peBw', ba.W || '', 60, 'number')) + fld('高', inp('peBh', ba.H || '', 60, 'number')) + fld('門後深', inp('peBd', ba.D || '', 60, 'number')) + '</div>' +
      '<div class="sec">銘牌</div>' + fld('型號', inp('peNm', npl.model || '', 100)) + '<div class="grid2">' + fld('寬（圓：直徑）', inp('peNw', npl.shape === 'circle' ? npl.d : (npl.W || ''), 60, 'number')) + fld('高', inp('peNh', npl.H || '', 60, 'number')) + '</div>' + ck('peNc', '圓形（急停黃圈）', npl.shape === 'circle') +
      '<div class="sec">散熱／安裝間距（mm）</div><div class="grid2">' + fld('上', inp('peCt', c.t, 56, 'number')) + fld('下', inp('peCb', c.b, 56, 'number')) + fld('左', inp('peCl', c.l, 56, 'number')) + fld('右', inp('peCr', c.r, 56, 'number')) + '</div>' +
      '<div class="grid2">' + fld('最小中心距 橫', inp('pePh', (p.pitch || {}).h || '', 56, 'number')) + fld('直', inp('pePv', (p.pitch || {}).v || '', 56, 'number')) + '</div>' +
      '</div><div><div class="sec">正面外形預覽</div><div class="prev" style="height:300px"><svg id="pePrev" width="100%" height="300"></svg></div>' +
      '<div class="sec">外形畫法</div><div class="small">' + (p.outline ? '已匯入 DXF 外形（' + p.outline.paths.length + ' 條線）' : p.img ? '已匯入圖片' : '方框＋文字（只要填尺寸）') + '</div>' +
      '<div class="row" style="margin-top:6px"><button id="peDxf">匯入 DXF 正視圖</button><button id="peImg">匯入圖片</button><button id="peClrG">清除外形</button></div>' +
      '<div class="small muted" style="margin-top:6px">原廠 CAD 檔（DXF）匯入後，外形尺寸會自動帶入，可再修改。</div></div></div>';
    const btns = [{ label: '取消' }];
    if (!isNew) btns.unshift({ label: '複製成新零件', act: () => { const q = collect(); q.id = ''; q.model = q.model + '（複製）'; PL.openPartEditor(Object.assign(q, { __new: true })); return false; } });
    btns.push({ label: '儲存到零件庫', primary: true, act: () => savePart(collect(), isNew, part, onSaved) });
    PL.modal('零件編輯器 — ' + (isNew ? '新建零件' : '修改 ' + p.model), body, btns, 1120);
    function collect() {
      const q = Object.assign({}, p);
      q.brand = v('peBrand').trim() || '—'; q.model = v('peModel').trim(); q.name = v('peName'); q.cat = v('peCat').trim() || PL.DEVICES[v('peDev')].zh; q.dev = v('peDev'); q.source = v('peSrc'); q.note = v('peNote');
      const num = id => v(id) === '' ? null : nv(id);
      q.W = num('peW'); q.H = num('peH'); q.D = num('peD'); q.heatW = num('peHeat'); q.per = v('pePer'); q.railY = num('peRailY');
      q.mount = (document.querySelector('input[name=peMount]:checked') || {}).value || 'din';
      q.holes = num('peHx') ? { px: num('peHx'), py: num('peHy'), d: num('peHd') || 5 } : null;
      const cs = v('peCs'); q.cutout = cs === 'circle' ? { shape: 'circle', d: num('peCd') || 22.3, notch: num('peCn') || 0 } : cs === 'rect' ? { shape: 'rect', w: num('peCw') || 10, h: num('peCh') || 10 } : null;
      q.base = num('peBw') ? { W: num('peBw'), H: num('peBh') || num('peBw'), D: num('peBd') || 0 } : null;
      q.nameplate = v('peNm') ? (v('peNc') ? { model: v('peNm'), shape: 'circle', d: num('peNw') || 60, gap: 0 } : { model: v('peNm'), W: num('peNw') || 27, H: num('peNh') || 12, gap: 3 }) : null;
      q.clear = { t: nv('peCt') || 0, b: nv('peCb') || 0, l: nv('peCl') || 0, r: nv('peCr') || 0 };
      q.pitch = num('pePh') ? { h: num('pePh'), v: num('pePv') || num('pePh') } : null;
      q.group = { plc: 'plc', plcio: 'plc', hmi: 'plc', switch: 'plc', servo: 'drv', vfd: 'drv', mccb: 'brk', mcb: 'brk', fuse: 'brk', contactor: 'ctr', overload: 'ctr', relay: 'rly', safety: 'rly', phase: 'rly', psu: 'psu', trafo: 'psu', filter: 'psu', resistor: 'psu', terminal: 'term' }[q.dev] || 'misc';
      q.status = (!q.W || !q.H) ? 'missing' : (q.status === 'missing' ? 'ok' : q.status);
      return q;
    }
    function preview() {
      const q = collect(), svg = $('pePrev'); if (!svg) return;
      const W = q.W || 50, H = q.H || 50, cl = q.clear, tot = [W + cl.l + cl.r, H + cl.t + cl.b];
      const z = Math.min(250 / tot[0], 240 / tot[1]), ox = (300 - tot[0] * z) / 2 + cl.l * z, oy = 20 + cl.t * z;
      const col = PL.GROUP_COLOR[q.group] || PL.GROUP_COLOR.misc; let o = '';
      o += '<rect x="' + (ox - cl.l * z) + '" y="' + (oy - cl.t * z) + '" width="' + tot[0] * z + '" height="' + tot[1] * z + '" fill="rgba(31,95,191,0.04)" stroke="#7fa6de" stroke-dasharray="4 3"/>';
      o += '<rect x="' + ox + '" y="' + oy + '" width="' + W * z + '" height="' + H * z + '" fill="' + col[0] + '" stroke="' + col[1] + '"/>';
      if (q.outline) q.outline.paths.slice(0, 400).forEach(pth => o += '<polyline points="' + pth.map(pt => (ox + pt[0] * W / q.outline.W * z).toFixed(1) + ',' + (oy + pt[1] * H / q.outline.H * z).toFixed(1)).join(' ') + '" fill="none" stroke="' + col[1] + '" stroke-width="0.8"/>');
      if (q.img) o += '<image href="' + q.img + '" x="' + ox + '" y="' + oy + '" width="' + W * z + '" height="' + H * z + '" preserveAspectRatio="none"/>';
      if (q.holes) { const px2 = q.holes.px, py2 = q.holes.py || 0; [[-1, -1], [1, -1], [-1, 1], [1, 1]].slice(0, py2 ? 4 : 2).forEach(sg => o += '<circle cx="' + (ox + (W / 2 + sg[0] * px2 / 2) * z) + '" cy="' + (oy + (H / 2 + (py2 ? sg[1] * py2 / 2 : 0)) * z) + '" r="' + Math.max(2, q.holes.d / 2 * z) + '" fill="#fff" stroke="#1d2633"/>'); }
      if (q.cutout && q.cutout.shape === 'circle') o += '<circle cx="' + (ox + W / 2 * z) + '" cy="' + (oy + H / 2 * z) + '" r="' + q.cutout.d / 2 * z + '" fill="none" stroke="#d4572a" stroke-dasharray="4 2"/>';
      if (q.cutout && q.cutout.shape === 'rect') o += '<rect x="' + (ox + (W - q.cutout.w) / 2 * z) + '" y="' + (oy + (H - q.cutout.h) / 2 * z) + '" width="' + q.cutout.w * z + '" height="' + q.cutout.h * z + '" fill="none" stroke="#d4572a" stroke-dasharray="4 2"/>';
      o += '<text x="' + (ox + 4) + '" y="' + (oy + 14) + '" font-size="12" font-weight="700" fill="' + col[1] + '">' + esc(q.model) + '</text>';
      o += '<text x="' + (ox + W * z / 2) + '" y="' + (oy + H * z + 14 + cl.b * z) + '" font-size="11" text-anchor="middle">' + W + ' × ' + H + '</text>';
      svg.innerHTML = o;
    }
    $('modalBody').addEventListener('input', preview); $('modalBody').addEventListener('change', preview); preview();
    $('peDxf').onclick = async () => { try { const r = await PL.api('import_dxf_outline'); if (!r) return; p.outline = r; p.img = null; $('peW').value = r.W; $('peH').value = r.H; preview(); PL.toast('已匯入 DXF 外形 ' + r.W + ' × ' + r.H); } catch (e) { PL.toast('DXF 讀取失敗：' + e.message, 5000); } };
    $('peImg').onclick = async () => { try { const r = await PL.api('import_image'); if (!r) return; p.img = r; p.outline = null; preview(); } catch (e) { PL.toast('圖片讀取失敗：' + e.message, 5000); } };
    $('peClrG').onclick = () => { p.img = null; p.outline = null; preview(); };
  };
  async function savePart(q, isNew, orig, onSaved) {
    if (!q.model) { PL.toast('請填型號'); return false; }
    if (isNew || !q.id) {
      q.id = PL.newPartId(q.brand, q.model); delete q.__new; S.lib.push(q);
    } else {
      const k = S.lib.findIndex(x => x.id === q.id); if (k >= 0) S.lib[k] = q; else S.lib.push(q);
      // 圖上已放的同一個零件一起更新外形
      let n = 0; S.proj.surfaces.forEach(s => s.items.forEach(it => { if (it.kind === 'part' && it.pid === q.id) { it.p = JSON.parse(JSON.stringify(q)); n++; } }));
      if (n) PL.toast('圖上 ' + n + ' 個同型號零件也一起更新了');
    }
    await PL.saveLibrary(); PL.refresh();
    if (onSaved) onSaved(q);
  }
  PL.saveLibrary = async function () { try { await PL.api('save_library', S.lib, S.macros, S.deleted || []); } catch (e) { PL.toast('零件庫存檔失敗：' + e.message, 5000); } };
  PL.saveApp = async function () { try { await PL.api('save_settings', S.app); } catch (e) { PL.toast('設定存檔失敗：' + e.message, 5000); } };
  // ---------- 零件庫管理 ----------
  PL.openLibManager = function () {
    let q = '';
    const draw = () => {
      const list = S.lib.filter(p => !q || (p.brand + p.model + (p.name || '') + p.cat).toLowerCase().indexOf(q) >= 0);
      $('lmTable').innerHTML = '<table class="t"><thead><tr><th>狀態</th><th>廠牌</th><th>分類</th><th>型號</th><th>寬×高×深</th><th>安裝</th><th>發熱 W</th><th></th></tr></thead><tbody>' +
        list.map(p => '<tr><td><span class="dot d-' + p.status + '"></span>' + ({ ok: '已確認', partial: '部分未確認', missing: '缺尺寸' }[p.status] || '') + '</td><td>' + esc(p.brand) + '</td><td>' + esc(p.cat) + '</td><td><b>' + esc(p.model) + '</b></td><td>' + (p.W ? PL.r1(p.W) + ' × ' + PL.r1(p.H) + ' × ' + (p.D || '—') : '—') + '</td><td>' + esc({ din: 'DIN 軌', screw: '螺絲', door: '開孔', module: '基板上' }[p.mount] || p.mount) + '</td><td>' + (p.heatW == null ? '' : p.heatW) + '</td><td style="white-space:nowrap"><a href="#" data-lme="' + esc(p.id) + '">編輯</a> <a href="#" data-lmd="' + esc(p.id) + '" style="color:#b42318">刪除</a></td></tr>').join('') + '</tbody></table>';
      $('lmCount').textContent = '共 ' + S.lib.length + ' 筆，顯示 ' + list.length + ' 筆；缺尺寸 ' + S.lib.filter(p => p.status === 'missing').length + ' 筆';
    };
    const body = '<div class="row" style="margin-bottom:8px"><input type="search" id="lmQ" placeholder="搜尋" style="width:220px;height:26px"><button id="lmNew" class="primary">新建零件</button><button id="lmImp">從 Excel 匯入</button><button id="lmExp">匯出 Excel</button><button id="lmDir">開啟零件庫資料夾</button><span id="lmCount" class="small muted"></span></div>' +
      '<div class="lib-table-wrap" id="lmTable"></div><div class="small muted" style="margin-top:6px">零件庫檔案：' + esc(S.libPath || '') + '</div>';
    PL.modal('零件庫管理', body, [{ label: '關閉' }], 1100);
    draw();
    $('lmQ').oninput = () => { q = $('lmQ').value.trim().toLowerCase(); draw(); };
    $('lmNew').onclick = () => PL.openPartEditor(null);
    $('lmTable').onclick = ev => {
      const e = ev.target.closest('[data-lme]'), d = ev.target.closest('[data-lmd]'); if (!e && !d) return; ev.preventDefault();
      if (e) PL.openPartEditor(S.lib.find(x => x.id === e.dataset.lme));
      if (d) { const p = S.lib.find(x => x.id === d.dataset.lmd); PL.confirm('從零件庫刪除 ' + p.model + '？（圖上已放的不受影響）', async () => { S.lib = S.lib.filter(x => x !== p); S.deleted = (S.deleted || []).concat([p.id]); await PL.saveLibrary(); PL.renderLib(); setTimeout(PL.openLibManager, 10); }); }
    };
    $('lmImp').onclick = async () => { try { const r = await PL.api('import_library_excel'); if (!r) return; let add = 0, upd = 0, same = 0; r.parts.forEach(n => { const k = S.lib.findIndex(x => PL.normModel(x.model) === PL.normModel(n.model) && x.brand === n.brand); n.status = n.W && n.H ? (n.status || 'ok') : 'missing'; if (k >= 0) { const merged = Object.assign({}, S.lib[k], n); const nz = x => (x == null || x === '') ? null : x; if (Object.keys(n).some(f => JSON.stringify(nz(S.lib[k][f])) !== JSON.stringify(nz(merged[f])))) { S.lib[k] = merged; upd++; } else same++; } else { n.group = n.group || 'misc'; n.id = PL.newPartId(n.brand, n.model); n.clear = n.clear || { t: 0, b: 0, l: 0, r: 0 }; S.lib.push(n); add++; } }); await PL.saveLibrary(); draw(); PL.renderLib(); PL.toast('匯入完成：新增 ' + add + '、更新 ' + upd + '、沒變 ' + same); } catch (e) { PL.toast('匯入失敗：' + e.message, 5000); } };
    $('lmExp').onclick = async () => { try { const r = await PL.api('export_library_excel', S.lib); if (r) { PL.toast('已匯出 ' + r.path); PL.api('open_file', r.path); } } catch (e) { PL.toast('匯出失敗：' + e.message, 5000); } };
    $('lmDir').onclick = () => PL.api('open_folder', 'lib');
  };
  // ---------- 輸出 ----------
  PL.openExportPdf = function () {
    const st = S.app.pdf || { paper: 'A3', landscape: 'auto', scaleMode: 'margin', margins: { t: 10, b: 10, l: 10, r: 10 }, ratio: 10, paging: 'segments', pages: { layout: true, cutout: true, bom: true, cuts: true, title: true }, autoDims: true, clear: false };
    const surf = S.proj.surfaces.map(s => ck('pxS_' + s.id, esc(s.name), true)).join('');
    const body = '<div class="cols" style="grid-template-columns:repeat(2,minmax(0,1fr))"><div><div class="sec">紙張與比例</div>' +
      fld('紙張', '<select id="pxPaper">' + PL.PAPERS.map(p => '<option' + (p[0] === st.paper ? ' selected' : '') + ' value="' + p[0] + '">' + p[0] + '（' + p[1] + '×' + p[2] + '）</option>').join('') + '<option value="custom"' + (st.paper === 'custom' ? ' selected' : '') + '>自訂尺寸</option></select>') +
      '<div class="grid2">' + fld('自訂 寬', inp('pxPW', st.pw || 297, 60, 'number')) + fld('自訂 高', inp('pxPH', st.ph || 420, 60, 'number')) + '</div>' +
      fld('方向', '<select id="pxLand"><option value="auto"' + (st.landscape === 'auto' ? ' selected' : '') + '>自動（每頁依圖形）</option><option value="1"' + (st.landscape === true ? ' selected' : '') + '>橫式</option><option value="0"' + (st.landscape === false ? ' selected' : '') + '>直式</option></select>') +
      '<div class="small muted">縮放方式</div>' + ['fill:填滿頁面', 'margin:留邊（上下左右可改）', 'fixed:固定比例（大盤面會切成多頁）'].map(x => { const [k, t] = x.split(':'); return '<label class="ck"><input type="radio" name="pxScale" value="' + k + '"' + (st.scaleMode === k ? ' checked' : '') + '>' + t + '</label>'; }).join('') +
      '<div class="grid2">' + fld('上', inp('pxMt', st.margins.t, 50, 'number')) + fld('下', inp('pxMb', st.margins.b, 50, 'number')) + fld('左', inp('pxMl', st.margins.l, 50, 'number')) + fld('右', inp('pxMr', st.margins.r, 50, 'number')) + '</div>' + fld('固定比例 1:', inp('pxRatio', st.ratio, 60, 'number')) +
      '</div><div><div class="sec">分頁方式</div>' + ['surface:每個安裝面一頁', 'segments:每個面一頁全圖＋依線槽分段放大', 'tile:依固定比例切成多頁'].map(x => { const [k, t] = x.split(':'); return '<label class="ck"><input type="radio" name="pxPaging" value="' + k + '"' + (st.paging === k ? ' checked' : '') + '>' + t + '</label>'; }).join('') +
      '<div class="sec">要輸出的頁</div>' + ck('pxLayout', '配置圖', st.pages.layout) + ck('pxCut', '開孔圖＋開孔表（門板、側板）', st.pages.cutout) + ck('pxBom', '零件清單表', st.pages.bom) + ck('pxCuts', '線槽、DIN 軌裁切長度表', st.pages.cuts) + ck('pxTitle', '標題欄', st.pages.title) + ck('pxDims', '自動標尺寸', st.autoDims) + ck('pxClear', '畫散熱／間距區', st.clear) + ck('pxHoles', '畫安裝孔（背板鑽孔位置）', st.holes !== false) +
      '<div class="sec">安裝面</div>' + surf + '</div></div>';
    PL.modal('輸出 PDF', body, [{ label: '取消' }, { label: '輸出 PDF', primary: true, id: 'pxGo', act: async () => {
      const paper = v('pxPaper'), pp = PL.PAPERS.find(p => p[0] === paper);
      const o = { paper: paper, pw: nv('pxPW'), ph: nv('pxPH'), landscape: v('pxLand') === 'auto' ? 'auto' : v('pxLand') === '1', scaleMode: (document.querySelector('input[name=pxScale]:checked') || {}).value || 'margin',
        margins: { t: nv('pxMt'), b: nv('pxMb'), l: nv('pxMl'), r: nv('pxMr') }, ratio: Math.max(1, nv('pxRatio') || 10), paging: (document.querySelector('input[name=pxPaging]:checked') || {}).value || 'segments',
        pages: { layout: v('pxLayout'), cutout: v('pxCut'), bom: v('pxBom'), cuts: v('pxCuts'), title: v('pxTitle') }, autoDims: v('pxDims'), clear: v('pxClear'), holes: v('pxHoles') };
      S.app.pdf = o; PL.saveApp();
      const ids = S.proj.surfaces.filter(s => v('pxS_' + s.id)).map(s => s.id);
      const dw = PL.buildDrawing(S.proj, { surfaces: ids, autoDims: o.autoDims, clear: o.clear, holes: o.holes });
      const opt = Object.assign({}, o, { paperW: pp ? pp[1] : o.pw, paperH: pp ? pp[2] : o.ph, company: S.app.company || '' });
      PL.toast('輸出中…');
      const r = await PL.api('export_pdf', dw, opt, S.proj.name);
      if (!r) return;
      S.lastExport = r; PL.toast('PDF 完成：共 ' + r.pages + ' 頁　' + r.path, 6000); PL.api('open_file', r.path);
    } }], 860);
  };
  PL.openExportDxf = function () {
    const st = S.app.dxf || { version: 'R2000', split: true, clear: true, base: true, nameplate: true, autoDims: true };
    const body = fld('版本', '<select id="dxVer"><option value="R2000"' + (st.version === 'R2000' ? ' selected' : '') + '>R2000（AutoCAD 2000 以後都能開）</option><option value="R12"' + (st.version === 'R12' ? ' selected' : '') + '>R12（最舊的 AutoCAD 也能開）</option></select>') +
      ck('dxSplit', '每個安裝面存一個檔', st.split) + ck('dxDims', '自動標尺寸', st.autoDims) + ck('dxClear', '畫散熱／間距區', st.clear) + ck('dxBase', '畫門後底座', st.base) + ck('dxNp', '畫銘牌', st.nameplate) + ck('dxHoles', '畫安裝孔（背板鑽孔位置）', st.holes !== false) +
      '<div class="small muted" style="margin:6px 0">單位 mm、1:1；分圖層：外框、零件、線槽、DIN軌、散熱區、開孔、安裝孔、尺寸、文字、底座、銘牌。中文字型用 txt.shx＋chineset.shx。</div><div class="sec">安裝面</div>' + S.proj.surfaces.map(s => ck('dxS_' + s.id, esc(s.name), true)).join('');
    PL.modal('輸出 DXF', body, [{ label: '取消' }, { label: '輸出 DXF', primary: true, id: 'dxGo', act: async () => {
      const o = { version: v('dxVer'), split: v('dxSplit'), autoDims: v('dxDims'), clear: v('dxClear'), base: v('dxBase'), nameplate: v('dxNp'), holes: v('dxHoles') }; S.app.dxf = o; PL.saveApp();
      const ids = S.proj.surfaces.filter(s => v('dxS_' + s.id)).map(s => s.id);
      const dw = PL.buildDrawing(S.proj, { surfaces: ids, autoDims: o.autoDims, clear: o.clear, base: o.base, nameplate: o.nameplate, holes: o.holes });
      const r = await PL.api('export_dxf', dw, o, S.proj.name); if (!r) return;
      S.lastExport = r; PL.toast('DXF 完成：' + r.files.length + ' 個檔　' + r.files[0], 6000);
    } }], 520);
  };
  // ---------- 其他小對話框 ----------
  PL.openArray = function () {
    const items = PL.selItems(); if (!items.length) { PL.toast('先選要複製的零件'); return; }
    const r = PL.rect(items[0]);
    PL.modal('陣列複製', fld('總數量（含原本）', inp('arN', 4, 70, 'number')) + fld('每個往右 mm', inp('arDx', PL.r1(r.w + 5), 70, 'number')) + fld('每個往下 mm', inp('arDy', 0, 70, 'number')), [{ label: '取消' }, { label: '複製', primary: true, act: () => {
      PL.commit(); const out = PL.arrayCopy(S.proj, PL.curSurface(), items, Math.max(2, nv('arN')), nv('arDx'), nv('arDy')); out.forEach(i => S.sel.add(i.id)); PL.refresh(); } }], 360);
  };
  PL.openMacroSave = function () {
    const items = PL.selItems(); if (!items.length) { PL.toast('先選要存成組合的零件'); return; }
    PL.askText('組合名稱', '馬達迴路', name => {
      if (!name) return; const rs = items.map(PL.rect), x0 = Math.min.apply(null, rs.map(r => r.x)), y0 = Math.min.apply(null, rs.map(r => r.y));
      S.macros.push({ name: name, items: items.filter(i => i.kind !== 'dim').map(i => { const c = JSON.parse(JSON.stringify(i)); c.dx = PL.r1(i.x - x0); c.dy = PL.r1(i.y - y0); delete c.id; return c; }) });
      PL.saveLibrary(); PL.renderMacros(); PL.toast('已存成組合「' + name + '」，在左邊「組合」分頁');
    });
  };
  PL.openBackups = async function () {
    const list = await PL.api('list_backups');
    PL.modal('自動備份還原', list.length ? '<div class="small muted">每 5 分鐘自動備份一次，保留最近 10 份</div><table class="t"><tbody>' + list.map((b, i) => '<tr><td>' + esc(b.time) + '</td><td>' + esc(b.name) + '</td><td><a href="#" data-bk="' + i + '">開啟</a></td></tr>').join('') + '</tbody></table>' : '還沒有備份', [{ label: '關閉' }], 640);
    document.querySelectorAll('[data-bk]').forEach(a => a.onclick = async e => { e.preventDefault(); const path = list[+a.dataset.bk].path; PL.closeModal(); if (!(await PL.okToDiscard())) return; const r = await PL.api('open_project', path); PL.loadProject(r.data, null); PL.toast('已開啟備份；要保留請「另存新檔」'); });
  };
  PL.openKeys = function () {
    PL.modal('快捷鍵', '<table class="t"><tbody>' + [['V', '選取'], ['H 或按住空白鍵', '平移'], ['滑鼠滾輪', '縮放'], ['F', '全圖'], ['M', '量測'], ['D', '標註尺寸'], ['R', '旋轉 90°'], ['方向鍵', '移動 1 mm（Shift 10 mm）'], ['Delete', '刪除'], ['Ctrl+C / Ctrl+V / Ctrl+D', '複製／貼上／原地複製'], ['Ctrl+Z / Ctrl+Y', '復原／重做'], ['Ctrl+S', '儲存'], ['拖曳時按住 Alt', '暫時不吸附'], ['由左往右框選', '框住才選；由右往左碰到就選']].map(r => '<tr><td><b>' + r[0] + '</b></td><td>' + r[1] + '</td></tr>').join('') + '</tbody></table>', [{ label: '關閉' }], 520);
  };
  PL.openAbout = function () { PL.modal('關於', '<div>盤面配置軟體 v' + esc(S.version) + '</div><div class="small muted">資料夾：' + esc(S.dataDir || '') + '</div><div class="small muted">PDF 字型：' + esc(S.font || '找不到中文字型') + '</div>', [{ label: '關閉' }], 460); };

  // ---------- 檢查更新（雲端 X: 槽的「更新」資料夾） ----------
  function updMsg(r) {
    if (!r) return '';
    const notes = (r.notes || []).length ? '<ul>' + r.notes.map(n => '<li>' + esc(n) + '</li>').join('') + '</ul>' : '';
    switch (r.state) {
      case 'no_folder': return '<div class="updErr">找不到更新資料夾。請按「選更新資料夾」，選雲端「盤面配置軟體\\更新」裡的 最新版.json。</div>';
      case 'no_manifest': return '<div class="updErr">這個資料夾裡沒有 最新版.json，請確認選的是雲端「盤面配置軟體\\更新」資料夾。</div>';
      case 'bad': return '<div class="updErr">' + esc(r.reason || '更新檔讀不了') + '</div>';
      case 'latest': return '<div class="updOk">已經是最新版 v' + esc(r.current) + '（雲端上是 v' + esc(r.version) + '）。</div>';
      case 'syncing': return '<div class="updWarn">雲端有新版 v' + esc(r.version) + '，但 X: 槽還在同步（' + r.ready + '／' + r.total + ' 個檔好了）。等同步完再按「重新檢查」。</div>' + notes;
      case 'newer': return '<div class="updOk"><b>有新版 v' + esc(r.version) + '</b>（' + esc(r.date || '') + '，' + (r.size / 1048576).toFixed(1) + ' MB）</div>' + notes + '<div class="small muted">按「更新並重開」會先處理還沒儲存的專案，再關掉程式換成新版、自動重開。零件庫、專案、匯出、備份、設定都不會動到。</div>';
    }
    return '';
  }
  PL.setUpdBadge = function (r) {
    const b = $('stUpd'); if (!b) return;
    if (r && r.state === 'newer') { b.textContent = '有新版 v' + r.version + '，按這裡更新'; b.classList.remove('hidden'); b.onclick = e => { e.preventDefault(); PL.openUpdate(); }; }
    else b.classList.add('hidden');
  };
  PL.checkUpdateQuiet = async function () {
    try { const r = await PL.api('check_update'); S.updCheck = r; PL.setUpdBadge(r); } catch (e) { /* 沒有 X: 槽就算了 */ }
  };
  PL.openUpdate = async function () {
    let info = {}; try { info = await PL.api('update_info'); } catch (e) { info = { current: S.version }; }
    let r = null;
    const draw = () => {
      const body = $('updBody'); if (!body) return;
      body.innerHTML = '<div>目前版本：<b>v' + esc(info.current || S.version) + '</b>' + (info.prev ? '　上一版：v' + esc(info.prev) : '') + '</div>' +
        '<div class="small" style="margin-top:4px">更新資料夾：<span id="updFolder">' + esc((r && r.folder) || info.folder || '（還沒設定）') + '</span></div>' +
        '<div class="updBox" id="updMsg">' + (r ? updMsg(r) : '檢查中…') + '</div>' +
        '<label class="ck"><input type="checkbox" id="updAuto"' + (info.auto !== false ? ' checked' : '') + '>開程式時自動檢查（有新版會在下面狀態列提示）</label>' +
        (info.canUpdate === false ? '<div class="small updWarn">現在不是用 EXE 開的，只能檢查，不能更新。</div>' : '');
      $('updAuto').onchange = e => { PL.api('set_update_auto', e.target.checked); S.app.updateAuto = e.target.checked; };
      const go = $('updGo'); if (go) go.disabled = !(r && r.state === 'newer') || info.canUpdate === false;
    };
    const recheck = async () => { r = null; draw(); try { r = await PL.api('check_update'); } catch (e) { r = { state: 'bad', reason: e.message || String(e) }; } S.updCheck = r; PL.setUpdBadge(r); draw(); return false; };
    const pick = async () => { const x = await PL.api('pick_update_folder'); if (x) { info.folder = x.folder; r = x.check; PL.setUpdBadge(r); draw(); } return false; };
    const apply = async () => {
      if (!(await PL.okToDiscard())) { PL.openUpdate(); return; }
      if (S.proj) { try { await PL.api('autosave', S.proj, S.proj.name); } catch (e) { /* 備份失敗也繼續 */ } }
      PL.modal('更新中', '<div>正在把新版接好、比對檔案…完成後程式會自己關掉，換成新版再開起來（大約 10 秒）。</div>', [], 460);
      try {
        const res = await PL.api('apply_update');
        if (!res || !res.ok) { PL.closeModal(); PL.toast('沒有更新：' + ((res && res.error) || '不明原因'), 6000); return; }
        S.dirty = false;
      } catch (e) { PL.closeModal(); PL.toast('更新失敗：' + (e.message || e), 6000); }
    };
    const back = async () => {
      if (!(await PL.okToDiscard())) { PL.openUpdate(); return; }
      PL.modal('回到上一版', '<div>要換回 v' + esc(info.prev) + ' 嗎？程式會關掉再開起來；之後還能用「檢查更新」再換回新版。</div>', [{ label: '取消' }, { label: '換回上一版', primary: true, id: 'rbOk', act: async () => {
        const res = await PL.api('rollback'); if (!res || !res.ok) { PL.toast((res && res.error) || '沒辦法回上一版', 5000); return; } S.dirty = false;
        PL.modal('回到上一版', '<div>程式會自己關掉，換回 v' + esc(info.prev) + ' 再開起來。</div>', [], 420); return false; } }], 460);
      return false;
    };
    const btns = [{ label: '選更新資料夾', id: 'updPick', act: pick }, { label: '重新檢查', id: 'updRe', act: recheck }];
    if (info.prev && info.canUpdate !== false) btns.push({ label: '回到上一版 v' + info.prev, id: 'updBack', act: back });
    btns.push({ label: '關閉' }, { label: '更新並重開', primary: true, id: 'updGo', act: () => { apply(); return false; } });
    PL.modal('檢查更新', '<div id="updBody"></div>', btns, 620);
    draw(); recheck();
  };
  PL.showUpdated = function (u) {
    if (!u.ok) { PL.modal('更新沒有完成', '<div class="updErr">' + esc(u.error || '換檔失敗') + '</div><div class="small muted">程式還是原本的 v' + esc(S.version) + '，可以再按「說明 → 檢查更新」重試。</div>', [{ label: '關閉' }], 460); return; }
    const what = u.mode === 'rollback' ? '已回到 v' + S.version : '已更新到 v' + S.version;
    PL.toast(what + '（從 v' + (u.from || '?') + '）', 5000);
    PL.modal(what, '<div>' + esc(what) + '，原本的 v' + esc(u.from || '') + ' 留成上一版，要換回去可以按「說明 → 檢查更新 → 回到上一版」。</div><div class="small muted">零件庫、專案、備份、設定都沒有動。</div>', [{ label: '好' }], 480);
  };
  PL.openView3D = function () {
    PL.modal('3D 預覽（' + PL.curSurface().name + '）', '<div class="row" style="margin-bottom:6px"><span class="small muted">拖曳轉角度、滾輪縮放；只看不改</span><label class="ck"><input type="checkbox" id="v3Duct" checked>線槽、DIN 軌</label><label class="ck"><input type="checkbox" id="v3Door">盤門（半透明）</label></div><canvas id="v3c" width="1000" height="640" style="width:1000px;height:640px;background:#e4e8ee"></canvas>', [{ label: '關閉' }], 1040);
    PL.view3d($('v3c'));
  };
})(window);
