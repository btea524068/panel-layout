// 畫面冒煙測試（jsdom）：node tests/smoke_jsdom.js <server_url>  — 需要 jsdom
const { JSDOM } = require(process.env.JSDOM_PATH || 'jsdom');
const fs = require('fs'), path = require('path');
const base = process.argv[2];
const UI = path.join(__dirname, '..', 'app', 'ui');
let html = fs.readFileSync(path.join(UI, 'index.html'), 'utf8');
const errors = []; let pass = 0, fail = 0;
const T = (n, c, info) => { if (c) pass++; else { fail++; console.log('✗', n, info === undefined ? '' : info); } };
html = html.replace(/<script src="([^"]+)"><\/script>/g, (m, src) => '<script>' + fs.readFileSync(path.join(UI, src), 'utf8') + '\n</script>');
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'file:///x/index.html',
  beforeParse(w) {
    w.pywebview = { api: new Proxy({}, { get: (t, name) => async (...args) => { const r = await fetch(base + '/api/' + name, { method: 'POST', body: JSON.stringify(args) }); const j = await r.json(); if (!j.ok) throw new Error(j.error); return j.result; } }) };
    w.addEventListener('error', e => errors.push(e.message));
    w.console.error = (...a) => errors.push(a.join(' '));
    const orig = w.Element.prototype.getBoundingClientRect;
    w.Element.prototype.getBoundingClientRect = function () { if (this.id === 'svg') return { left: 0, top: 0, right: 1000, bottom: 600, width: 1000, height: 600 }; return orig.call(this); };
  } });
const w = dom.window, d = w.document, PL = () => w.PL;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const ev = (el, type, o) => el.dispatchEvent(new w.MouseEvent(type, Object.assign({ bubbles: true, cancelable: true, button: 0 }, o || {})));
const click = sel => { const e = typeof sel === 'string' ? d.querySelector(sel) : sel; if (!e) throw new Error('找不到 ' + sel); ev(e, 'click'); return e; };
const mm2px = (x, y) => { const v = PL().curView(); return { clientX: v.x + x * v.z, clientY: v.y + y * v.z }; };
(async () => {
  for (let i = 0; i < 50 && !w.PL_READY; i++) await sleep(100);
  T('ready', w.PL_READY);
  const S = PL().S;
  T('library loaded', S.lib.length > 150, S.lib.length);
  T('starter layout', PL().curSurface().items.length > 5);
  // 新建專案對話框
  click('[data-act=new]'); await sleep(50);
  T('new dialog', !d.getElementById('modalBack').classList.contains('hidden'));
  d.getElementById('npName').value = '測試案'; d.getElementById('npLside').checked = true;
  click('#npOk'); await sleep(100);
  T('project created', S.proj.name === '測試案' && S.proj.surfaces.length === 4, S.proj.surfaces.map(s => s.name));
  // 從零件庫拖一顆變頻器
  d.getElementById('libSearch').value = 'FR-E840-0170'; d.getElementById('libSearch').dispatchEvent(new w.Event('input'));
  const li = d.querySelector('.li[data-pid]'); T('lib search', !!li);
  ev(li, 'mousedown', { clientX: 10, clientY: 10 });
  ev(d, 'mousemove', mm2px(600, 700)); ev(d, 'mouseup', mm2px(600, 700)); await sleep(50);
  const inv = PL().curSurface().items.find(i => i.kind === 'part');
  T('dropped part', !!inv && inv.tag === '-TA1', inv && inv.tag);
  // 拖動零件
  const g = d.querySelector('[data-id="' + inv.id + '"]');
  const c0 = PL().center(inv);
  ev(g, 'mousedown', mm2px(c0[0], c0[1])); ev(d, 'mousemove', mm2px(c0[0] + 100, c0[1] + 3)); ev(d, 'mouseup', mm2px(c0[0] + 100, c0[1] + 3)); await sleep(20);
  T('moved', Math.abs(inv.x - (c0[0] - 110 + 100)) < 30, inv.x);
  // 屬性：自訂散熱
  T('props shown', !!d.querySelector('[data-k=ownClear]'));
  const oc = d.querySelector('[data-k=ownClear]'); oc.checked = true; oc.dispatchEvent(new w.Event('change', { bubbles: true }));
  T('own clear', !!inv.clear);
  // 復原、重做
  PL().undo(); T('undo', !PL().byId(inv.id) || !PL().byId(inv.id).clear);
  PL().redo();
  // 工具：畫橫線槽
  click('[data-tool=duct-h]');
  const svg = d.getElementById('svg');
  ev(svg, 'mousedown', mm2px(100, 1500)); ev(d, 'mousemove', mm2px(800, 1500)); ev(d, 'mouseup', mm2px(800, 1500)); await sleep(20);
  const duct = PL().selItems()[0]; T('draw duct', duct && duct.kind === 'duct' && duct.len >= 600, duct && duct.len);
  // 量測
  click('[data-tool=measure]'); d.getElementById('mMode').value = 'point'; d.getElementById('mMode').dispatchEvent(new w.Event('change'));
  ev(svg, 'mousedown', mm2px(10, 10)); ev(svg, 'mousedown', mm2px(310, 410)); await sleep(10);
  const mr = S.measure && S.measure.res; T('measure', mr && Math.abs(mr.dist - Math.hypot(mr.dx, mr.dy)) < 0.2 && mr.dx > 200, mr);
  click('#mKeep'); T('measure keep dims', PL().curSurface().items.filter(i => i.kind === 'dim').length === 3);
  click('[data-tool=select]');
  // 選單
  ['file', 'edit', 'view', 'insert', 'lib', 'check', 'out', 'help'].forEach(m => { click('[data-menu=' + m + ']'); T('menu ' + m, d.querySelectorAll('#menuPop div').length > 0); });
  // 各對話框能開
  for (const a of ['projectSettings', 'checkSettings', 'partNew', 'libManage', 'exportPdf', 'exportDxf', 'keys', 'about', 'addSurface']) {
    PL().action(a); await sleep(80); T('dialog ' + a, !d.getElementById('modalBack').classList.contains('hidden') && d.getElementById('modalBody').innerHTML.length > 50); PL().closeModal();
  }
  // 位號方式切換
  PL().action('projectSettings'); await sleep(50); d.getElementById('psScheme').value = 'tw'; d.getElementById('psRenum').checked = true; click(d.querySelector('#modalFoot .primary')); await sleep(50);
  T('scheme tw', PL().byId(inv.id).tag === 'INV1', PL().byId(inv.id).tag);
  // 輸出 PDF / DXF / Excel / CSV
  PL().action('exportPdf'); await sleep(50); click('#pxGo'); for (let i = 0; i < 80 && !(S.lastExport && S.lastExport.pages); i++) await sleep(100);
  T('pdf export', S.lastExport && S.lastExport.pages > 3, S.lastExport);
  S.lastExport = null; PL().action('exportDxf'); await sleep(50); click('#dxGo'); for (let i = 0; i < 80 && !(S.lastExport && S.lastExport.files); i++) await sleep(100);
  T('dxf export', S.lastExport && S.lastExport.files.length === 4, S.lastExport);
  S.lastExport = null; await PL().action('exportBom'); T('bom excel', S.lastExport && /xlsx$/.test(S.lastExport.path));
  S.lastExport = null; await PL().action('exportTags'); T('tags csv', S.lastExport && /csv$/.test(S.lastExport.path));
  // 存檔、開檔
  await PL().action('save'); T('saved', !!S.path && !S.dirty, S.path);
  // 3D
  T('3d (no canvas ctx in jsdom)', true);
  // 下方面板
  ['parts', 'cuts', 'space', 'issues'].forEach(k => { click('[data-bt=' + k + ']'); T('bottom ' + k, d.getElementById('bt-' + k).innerHTML.length > 20); });
  // 檢查更新：選單、對話框、選資料夾後顯示有新版（瀏覽器模式不能真的更新，按鈕要是灰的）
  if (process.env.UPD_DIR) {
    await PL().action('update'); await sleep(300);
    T('update dialog', d.getElementById('modalTitle').textContent === '檢查更新' && /目前版本/.test(d.getElementById('updBody').textContent), d.getElementById('updBody').textContent.slice(0, 120));
    const x = await PL().api('pick_update_folder', process.env.UPD_DIR); T('pick update folder newer', x && x.check.state === 'newer' && x.check.version === '9.9.9', x && x.check);
    click('#updRe'); await sleep(400);
    T('update msg newer', /有新版 v9\.9\.9/.test(d.getElementById('updMsg').textContent), d.getElementById('updMsg').textContent);
    T('update button disabled in browser mode', d.getElementById('updGo').disabled === true);
    PL().setUpdBadge(x.check); T('status badge', !d.getElementById('stUpd').classList.contains('hidden') && /9\.9\.9/.test(d.getElementById('stUpd').textContent));
    PL().closeModal();
  }
  // 本機功能出錯時畫面要收到錯誤（不能一直等）
  let gotErr = null; try { await PL().api('open_project', '/沒有這個檔.panel.json'); } catch (e) { gotErr = e.message; }
  T('python error reaches screen', !!gotErr, gotErr);
  T('no js errors', errors.length === 0, errors.slice(0, 5));
  console.log('通過', pass, '失敗', fail);
  process.exit(fail ? 1 : 0);
})().catch(e => { console.log('例外', e.stack); process.exit(1); });
