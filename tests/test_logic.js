// 純邏輯測試：node tests/test_logic.js
const path = require('path'); const fs = require('fs');
global.PL = {};
['data.js', 'model.js', 'checks.js', 'snap.js', 'exporter.js'].forEach(f => { const p = path.join(__dirname, '..', 'app', 'ui', 'js', f); if (fs.existsSync(p)) require(p); });
const lib = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'app', 'data', 'parts.json'), 'utf8')).parts;
let pass = 0, fail = 0; const T = (name, cond, info) => { if (cond) pass++; else { fail++; console.log('✗', name, info === undefined ? '' : JSON.stringify(info)); } };
const P = m => lib.find(p => p.model === m) || (() => { throw new Error('no part ' + m); })();
const proj = PL.newProject({});
T('surfaces', proj.surfaces.map(s => s.name).join(',') === '主盤,左門,右門', proj.surfaces.map(s => s.name));
T('plate size', proj.surfaces[0].W === 1199 && proj.surfaces[0].H === 1946);
const s = proj.surfaces[0];
const d1 = PL.makeDuct('4565', 'h', 65, 20, 1069); s.items.push(d1);
const d2 = PL.makeDuct('4565', 'h', 65, 270, 1069); s.items.push(d2);
const rail = PL.makeRail('h', 100, 150, 900); s.items.push(rail);
// DIN 軌吸附：接觸器+積熱 中心對軌（railY 未設 -> H/2）
const km = PL.makePart(proj, s, P('LC1D09M7'), 200, 140); s.items.push(km);
const sn = PL.snapItem(proj, s, km, s.items, 15);
T('snap rail y', Math.abs((km.y + 77 / 2) - 167.5) < 0.11, [km.y, sn]);
T('tag iec2019 contactor', km.tag === '-QA1', km.tag);
const km2 = PL.makePart(proj, s, P('LC1D09M7'), 252, 150.5); s.items.push(km2);
T('tag increments', km2.tag === '-QA2', km2.tag);
PL.snapItem(proj, s, km2, s.items, 15);
T('snap gap/clear edge', Math.abs(km2.x - 250) < 0.11, km2.x);
// 變頻器散熱壓到線槽
const inv = PL.makePart(proj, s, P('FR-E840-0170-5-60'), 600, 330); s.items.push(inv);
let iss = PL.runChecks(proj);
const heatIss = iss.filter(i => i.type === '散熱');
T('vfd clearance hits duct', heatIss.length >= 1 && /上方散熱需 100 mm，實際 15/.test(heatIss[0].msg), heatIss.map(i => i.msg));
// 單顆覆寫
inv.clear = { t: 10, b: 100, l: 10, r: 10 };
iss = PL.runChecks(proj);
T('override clears top', !iss.some(i => i.type === '散熱' && /上方/.test(i.msg)), iss.map(i => i.msg));
// 重疊
const km3 = PL.makePart(proj, s, P('LC1D09M7'), 270, 160); s.items.push(km3);
iss = PL.runChecks(proj);
T('overlap found', iss.some(i => i.type === '重疊' && i.ids.indexOf(km3.id) >= 0));
s.items.pop();
// 間距
const km4 = PL.makePart(proj, s, P('LC1D09M7'), 297, 150.5); s.items.push(km4);
iss = PL.runChecks(proj);
T('gap warn', iss.some(i => i.type === '間距' && /只隔 2 mm/.test(i.msg)), iss.filter(i => i.type === '間距').map(i => i.msg));
s.items.pop();
// 量測
const m = PL.measureItems(km, inv, 'edge');
T('measure dx dy', m.dx === 600 - 245 && m.dy > 0, m);
// 排緊
const a = PL.makePart(proj, s, P('A9F74216'), 400, 125), b = PL.makePart(proj, s, P('A9F74216'), 470, 125), c = PL.makePart(proj, s, P('A9F74216'), 540, 125);
s.items.push(a, b, c); PL.pack([c, a, b], 0, false);
T('pack', b.x === 436 && c.x === 472, [a.x, b.x, c.x]);
PL.distribute([a, b, c], 'h'); T('distribute keeps ends', a.x === 400 && c.x === 472);
// 陣列
const n0 = s.items.length; PL.arrayCopy(proj, s, [a], 3, 40, 0); T('array', s.items.length === n0 + 2 && s.items[s.items.length - 1].x === 480);
// 門板
const door = proj.surfaces[1];
const pb1 = PL.makePart(proj, door, P('YW1B-M1E20Y'), 100, 700); door.items.push(pb1);
const pb2 = PL.makePart(proj, door, P('YW1B-M1E20B'), 120, 700); door.items.push(pb2);
T('pb tag', pb1.tag === '-SJ1' && pb2.tag === '-SJ2', [pb1.tag, pb2.tag]);
T('nameplate default on', !!PL.nameplate(pb1));
iss = PL.runChecks(proj);
T('door pitch warn', iss.some(i => i.type === '中心距'), iss.filter(i => i.s === door.id).map(i => i.msg));
T('base hit', iss.some(i => i.type === '底座' && /互相撞到/.test(i.msg)));
// 編號方式切換 + 重新編號
proj.settings.scheme = 'tw'; PL.renumber(proj);
T('tw scheme', km.tag === 'MC1' && inv.tag === 'INV1', [km.tag, inv.tag]);
proj.settings.scheme = 'iec2019'; PL.renumber(proj);
// 發熱
const h = PL.heat(proj);
T('heat sum', h.P > 197 && h.A > 5, h);
// BOM / 待放
proj.bom = [{ model: 'LC1D09M7', qty: 5 }, { model: 'FR-E840-0170-5-60', qty: 1 }];
const up = PL.unplaced(proj);
T('unplaced', up[0].left === 3 && up[1].left === 0, up);
T('cut list', PL.cutList(proj).sum.find(x => x.name === '線槽 4565').len === 2138);
T('bom rows', PL.bomRows(proj).length >= 3);
T('findPart fuzzy', PL.findPart(lib, 'lc1d09 m7').model === 'LC1D09M7');
// 散熱帶旋轉
inv.clear = null; inv.rot = 90; const cs = PL.clearOf(inv); T('rot clear', cs.r === 100 && cs.l === 100 && cs.t === 10, cs);
if (PL.buildDrawing) {
  inv.rot = 0;
  const dw = PL.buildDrawing(proj, { surfaces: proj.surfaces.map(x => x.id) });
  T('drawing surfaces', dw.surfaces.length === 3 && dw.surfaces[0].prims.length > 10, dw.surfaces.map(x => x.prims.length));
  T('segments by ducts', dw.surfaces[0].segments.length >= 1, dw.surfaces[0].segments);
  T('door cutouts', dw.surfaces[1].cutouts.length === 2, dw.surfaces[1].cutouts);
}
{ const mp = require('fs').readFileSync(require('path').join(__dirname, '..', 'app', 'main.py'), 'utf8').match(/APP_VERSION = "([^"]+)"/)[1];
  T('畫面版本＝程式版本', PL.VERSION === mp, [PL.VERSION, mp]); }
lib.forEach(p => { if (!p.W || !p.H) T('沒有尺寸的要標缺尺寸 ' + p.model, p.status === 'missing'); });
{ const ids = lib.map(p => p.id); T('零件編號都有值而且不重複', ids.every(i => i && /^[A-Za-z0-9]/.test(i)) && new Set(ids).size === ids.length, ids.filter((i, k) => !i || ids.indexOf(i) !== k)); }
{ // 窄零件的字不能超出零件框
  const pj = PL.newProject({}), sf = pj.surfaces[0];
  ['G2R-2-SN DC24(S)＋P2RFZ-08-E', 'K8AK-PH1', 'A9F74216', 'UT 4-HESI (5×20)', 'LC1D09M7'].forEach((m, k) => { const it = PL.makePart(pj, sf, P(m), 100 + k * 60, 300); sf.items.push(it); });
  const dw = PL.buildDrawing(pj, { surfaces: [sf.id] });
  const L = (t, h) => { let n = 0; for (const c of String(t || '')) n += c.charCodeAt(0) < 0x2E80 ? 0.7 : 1.05; return n * h; };
  const bad = [];
  sf.items.filter(i => i.kind === 'part').forEach(it => { const r = PL.rect(it); dw.surfaces[0].prims.filter(p => p.k === 'text' && p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h).forEach(p => { const len = L(p.s, p.h); if (p.rot === 90 ? len > r.h + 0.1 : len > r.w + 0.1) bad.push([it.p.model, p.s, Math.round(len), r.w, r.h]); }); });
  T('窄零件的字都在零件框內', !bad.length, bad);
}
console.log('通過', pass, '失敗', fail); process.exit(fail ? 1 : 0);
