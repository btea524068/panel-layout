/* 盤面配置軟體：啟動與動作分派 */
(function (G) {
  const PL = G.PL, S = PL.S;
  const $ = id => document.getElementById(id);
  PL.loadProject = function (p, path) {
    // 舊檔補預設值
    p.settings = p.settings || {};
    p.settings.checks = Object.assign(JSON.parse(JSON.stringify(PL.DEFAULT_CHECKS)), p.settings.checks || {});
    p.settings.snap = Object.assign({}, PL.DEFAULT_SNAP, p.settings.snap || {});
    p.settings.show = Object.assign({}, PL.DEFAULT_SHOW, p.settings.show || {});
    p.settings.heat = Object.assign({ ambient: 35, inside: 40, install: 'free_standing_single', altitude: 0 }, p.settings.heat || {});
    p.bom = p.bom || []; p.macros = p.macros || [];
    S.proj = p; S.path = path; S.surf = p.surfaces[0] && p.surfaces[0].id; S.views = {}; S.sel = new Set(); S.hist = new PL.History(80); S.dirty = false; S.measure = null;
    PL.setTool('select'); PL.refresh();
  };
  async function save(asNew) {
    try {
      const r = await PL.api('save_project', S.proj, asNew ? null : S.path, !!asNew);
      if (!r) return; S.path = r.path; S.dirty = false; PL.updateStatus(); PL.toast('已儲存 ' + r.path);
    } catch (e) { PL.toast('儲存失敗：' + e.message, 5000); }
  }
  // 有還沒存的變更時先問（新建、開啟、從舊案、還原備份）
  PL.okToDiscard = function () {
    if (!S.dirty) return Promise.resolve(true);
    return new Promise(res => {
      PL.modal('還沒儲存', '<div>「' + (S.proj.name || '') + '」有還沒儲存的變更，要怎麼處理？</div>', [
        { label: '取消', act: () => { res(false); } },
        { label: '不儲存', id: 'dsNo', act: () => { res(true); } },
        { label: '先儲存', primary: true, id: 'dsSave', act: async () => { await save(false); res(!S.dirty); } }], 460);
      document.getElementById('modalX').onclick = () => { res(false); PL.closeModal(); };
    });
  };
  PL.action = async function (a) {
    try {
      if (a.indexOf('tool:') === 0) return PL.setTool(a.slice(5));
      if (a.indexOf('al:') === 0) { const items = PL.selItems(); if (items.length < 2) { PL.toast('先選兩個以上'); return; } PL.commit(); const k = a.slice(3); if (k === 'dh') PL.distribute(items, 'h'); else if (k === 'dv') PL.distribute(items, 'v'); else PL.align(items, k); PL.refresh(); return; }
      switch (a) {
        case 'new': if (await PL.okToDiscard()) PL.openNewProject(); break;
        case 'enclosure': PL.openEnclosure(); break;
        case 'open': { if (!(await PL.okToDiscard())) break; const r = await PL.api('open_project'); if (r) PL.loadProject(r.data, r.path); break; }
        case 'fromOld': { if (!(await PL.okToDiscard())) break; const r = await PL.api('open_project'); if (r) { r.data.name = r.data.name + '（新案）'; PL.loadProject(r.data, null); S.dirty = true; PL.updateStatus(); PL.toast('已從舊案建立；改完按「儲存」會另存新檔'); } break; }
        case 'save': await save(false); break;
        case 'saveAs': await save(true); break;
        case 'backups': PL.openBackups(); break;
        case 'projectSettings': PL.openProjectSettings(); break;
        case 'undo': PL.undo(); break; case 'redo': PL.redo(); break;
        case 'copy': PL.copySel(); break; case 'paste': PL.paste(); break;
        case 'del': PL.deleteSel(); break; case 'rotate': PL.rotateSel(); break;
        case 'selectAll': S.sel = new Set(PL.curSurface().items.map(i => i.id)); PL.refresh(); break;
        case 'array': PL.openArray(); break;
        case 'pack': { const items = PL.selItems().filter(i => i.kind === 'part'); if (items.length < 2) { PL.toast('先選同一排的兩個以上零件'); break; } PL.commit(); const C = S.proj.settings.checks; PL.pack(items, C.partGap.on ? C.partGap.v : 0, S.proj.settings.snap.clearEdge); PL.refresh(); break; }
        case 'lockSel': { const items = PL.selItems(); if (!items.length) break; PL.commit(); const lock = !items.every(i => i.locked); items.forEach(i => i.locked = lock); PL.refresh(); PL.toast(lock ? '已鎖定' : '已解鎖'); break; }
        case 'renumber': PL.commit(); PL.renumber(S.proj); PL.refresh(); PL.toast('已重新編號'); break;
        case 'fit': PL.fit(); break; case 'zoomIn': PL.zoomBy(1.25); break; case 'zoomOut': PL.zoomBy(0.8); break;
        case 'view3d': PL.openView3D(); break;
        case 'addSurface': PL.openSurfaceDialog(null); break;
        case 'surfaceEdit': PL.openSurfaceDialog(PL.curSurface()); break;
        case 'partNew': PL.openPartEditor(null); break;
        case 'editPart': { const it = PL.selItems()[0]; if (it && it.kind === 'part') PL.openPartEditor(S.lib.find(p => p.id === it.pid) || it.p); break; }
        case 'libManage': PL.openLibManager(); break;
        case 'bomImport': { const r = await PL.api('import_bom_excel'); if (!r) break; PL.commit(); S.proj.bom = r.rows; PL.refresh(); document.querySelector('[data-lt=todo]').click(); const miss = r.rows.filter(x => !PL.findPart(S.lib, x.model)).length; PL.toast('匯入 ' + r.rows.length + ' 筆' + (miss ? '，其中 ' + miss + ' 筆零件庫沒有' : '')); break; }
        case 'bomClear': PL.commit(); S.proj.bom = []; PL.refresh(); break;
        case 'macroSave': PL.openMacroSave(); break;
        case 'check': PL.refresh(); document.querySelector('[data-bt=issues]').click(); PL.toast(S.issues.length ? '發現 ' + S.issues.length + ' 個問題' : '✓ 沒有發現問題'); break;
        case 'checkSettings': PL.openCheckSettings(); break;
        case 'exportPdf': PL.openExportPdf(); break;
        case 'exportDxf': PL.openExportDxf(); break;
        case 'exportBom': { const r = await PL.api('export_bom_excel', PL.bomRows(S.proj), PL.tagRows(S.proj), { name: S.proj.name, customer: S.proj.customer, drafter: S.proj.drafter }, S.proj.name + '_零件清單'); if (r) { S.lastExport = r; PL.toast('已匯出 ' + r.path, 5000); PL.api('open_file', r.path); } break; }
        case 'exportTags': { const r = await PL.api('export_tags_csv', PL.tagRows(S.proj), S.proj.name + '_位號'); if (r) { S.lastExport = r; PL.toast('已匯出 ' + r.path, 5000); } break; }
        case 'openExport': PL.api('open_folder', 'export'); break;
        case 'fullLen': { const it = PL.selItems()[0], s = PL.curSurface(); if (!it) break; PL.commit(); const vd = s.items.filter(q => q.kind === 'duct' && q !== it && q.orient !== it.orient).map(PL.rect);
          if (it.orient === 'h') { const l = vd.filter(r => r.x + r.w <= it.x + 1).reduce((m, r) => Math.max(m, r.x + r.w), 0), rr = vd.filter(r => r.x >= it.x + it.len - 1).reduce((m, r) => Math.min(m, r.x), s.W); it.x = PL.r1(l); it.len = PL.r1(rr - l); }
          else { const t = vd.filter(r => r.y + r.h <= it.y + 1).reduce((m, r) => Math.max(m, r.y + r.h), 0), b = vd.filter(r => r.y >= it.y + it.len - 1).reduce((m, r) => Math.min(m, r.y), s.H); it.y = PL.r1(t); it.len = PL.r1(b - t); }
          PL.refresh(); break; }
        case 'keys': PL.openKeys(); break; case 'about': PL.openAbout(); break; case 'update': PL.openUpdate(); break;
      }
    } catch (e) { PL.toast('失敗：' + (e.message || e), 5000); console.error(e); }
  };
  async function init() {
    PL.bindCanvas(); PL.bindLib(); PL.bindTabs(); PL.bindProps(); PL.bindBottom(); PL.bindMenus();
    document.getElementById('toolbar').addEventListener('click', ev => {
      const b = ev.target.closest('button'); if (!b) return;
      if (b.dataset.tool) PL.setTool(b.dataset.tool);
      else if (b.dataset.act) PL.action(b.dataset.act);
      // 吸附、顯示的開關也記成預設，下次開程式、新專案都照這樣
      else if (b.dataset.snap) { S.proj.settings.snap[b.dataset.snap] = !S.proj.settings.snap[b.dataset.snap]; S.app.snap = Object.assign({}, S.proj.settings.snap); PL.saveApp(); PL.updateStatus(); }
      else if (b.dataset.show) { S.proj.settings.show[b.dataset.show] = !S.proj.settings.show[b.dataset.show]; S.app.show = Object.assign({}, S.proj.settings.show); PL.saveApp(); PL.refresh(); }
    });
    $('modalX').onclick = PL.closeModal;
    // Esc：先收選單，再關對話框（等於按取消）
    document.addEventListener('keydown', ev => {
      if (ev.key !== 'Escape') return;
      const pop = $('menuPop'); if (!pop.classList.contains('hidden')) { pop.classList.add('hidden'); return; }
      if (!$('modalBack').classList.contains('hidden')) { ev.stopImmediatePropagation(); $('modalX').click(); }
    }, true);
    document.querySelectorAll('[data-act]').forEach(b => { if (!b.closest('#toolbar') && b.tagName === 'BUTTON' && !b.closest('#props') && !b.closest('#bottom')) b.addEventListener('click', () => PL.action(b.dataset.act)); });
    let info;
    try { info = await PL.api('init'); } catch (e) { info = { library: [], settings: {}, version: PL.VERSION }; PL.toast('讀不到零件庫：' + e.message, 6000); }
    S.lib = info.library || []; S.lib.forEach(q => { if (!q.W || !q.H) q.status = 'missing'; }); S.macros = info.macros || []; S.app = info.settings || {}; S.libPath = info.libPath; S.dataDir = info.dataDir; S.font = info.font; S.version = info.version || PL.VERSION;
    const p = PL.newProject({ checks: S.app.checks, drafter: S.app.drafter, snap: S.app.snap, show: S.app.show }); PL.starterLayout(p);
    PL.loadProject(p, null);
    setInterval(() => { if (S.dirty && S.proj) PL.api('autosave', S.proj, S.proj.name).catch(() => {}); }, 5 * 60 * 1000);
    G.PL_READY = true;
    // 更新完重開：說更新好了，列出這版改了什麼
    if (info.updated) PL.showUpdated(info.updated);
    // 開程式時自動看雲端有沒有新版（不跳視窗，只在下面狀態列提示）
    else if (!info.serve && S.app.updateAuto !== false) setTimeout(() => PL.checkUpdateQuiet(), 1500);
  }
  G.addEventListener('beforeunload', e => { if (S.dirty && !G.pywebview) { e.preventDefault(); e.returnValue = ''; } });
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})(window);
