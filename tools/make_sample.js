// 產生範例專案（也給測試用）：node tools/make_sample.js > app/data/範例專案.panel.json
const path = require('path'), fs = require('fs');
global.PL = {};
['data.js', 'model.js', 'checks.js', 'snap.js', 'exporter.js'].forEach(f => require(path.join(__dirname, '..', 'app', 'ui', 'js', f)));
const lib = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'app', 'data', 'parts.json'), 'utf8')).parts;
const P = m => lib.find(p => p.model === m) || (() => { throw new Error(m); })();
const proj = PL.newProject({ name: '範例：包裝機控制盤', customer: '範例客戶', drafter: '阿量' });
const s = proj.surfaces[0], W = s.W;
const D = (o, x, y, l) => s.items.push(PL.makeDuct('4565', o, x, y, l));
D('v', 20, 20, s.H - 40); D('v', W - 65, 20, s.H - 40);
const rowsY = [20, 290, 590, 880, 1260, 1600, 1880];
rowsY.forEach(y => D('h', 65, y, W - 130));
const rail = (y) => s.items.push(PL.makeRail('h', 80, y, W - 160));
const put = (m, x, y, extra) => { const it = PL.makePart(proj, s, P(m), x, y); Object.assign(it, extra || {}); s.items.push(it); return it; };
// 第 1 排：主斷路器、MCB、相序、安全、電源、交換器
put('EZC100F3100', 85, 85, { desc: '主電源' });
rail(160);
let x = 175; ['A9F74363', 'A9F74340', 'A9F74332', 'A9F74325'].forEach(m => { put(m, x, 135); x += 54; });
['A9F74216', 'A9F74216', 'A9F74206' in {} ? 'A9F74206' : 'A9F74203', 'A9F74202'].forEach(m => { put(m, x, 135); x += 36; });
x += 10; put('K8AK-PH1', x, 132.5); x += 28; put('777301 PNOZ X2.8P', x, 130.5); x += 28;
put('AD1240-24S', x, 122.5); x += 106; put('AD1048-12FS', x, 129.5); x += 51; put('0401-0553 5 埠', x, 122.2); x += 31; put('0401-0584 8 埠', x, 122.2);
// 第 2 排：PLC
rail(425);
put('FX5-4AD-ADP', 120, 389.5); put('FX5-4DA-ADP', 137.6, 389.5); put('FX5U-80MT/ES', 155.2, 397.5); put('FX5-16EX/ES', 440.2, 397.5);
put('R35B', 600, 392); put('R61P', 603, 390); put('R04ENCPU', 657.6, 390);
// 第 3 排：接觸器、繼電器、端子台
rail(700);
x = 90; for (let i = 0; i < 6; i++) { put('LC1D09M7+LR3D', x, 700 + 17.5 - 38.5); x += 50; }
put('LC1D32M7+LR3D', x, 700 + 17.5 - 42.5); x += 55;
for (let i = 0; i < 10; i++) { put('G2R-2-SN DC24(S)＋P2RFZ-08-E', x, 678.25); x += 16; }
x += 10; const tb = put('DK2.5N', x, 697.15, { count: 40 });
// 第 4 排：變頻器
let vx = 90; ['FR-E840-0026-5-60', 'FR-E840-0040-5-60', 'FR-E840-0060-5-60', 'FR-E840-0095-5-60', 'FR-E840-0170-5-60'].forEach(m => { const it = put(m, vx, 1030); vx += it.p.W + 20; });
put('MR-J4-200A', vx, 1000);
// 門
const door = proj.surfaces[1];
const dput = (m, cx, cy, desc) => { const it = PL.makePart(proj, door, P(m), 0, 0); const r = PL.rect(it); it.x = cx - r.w / 2; it.y = cy - r.h / 2; it.desc = desc; it.np.text = desc; door.items.push(it); return it; };
dput('GS2110-WTBD-N', 320, 520, '人機');
[['YW1L-MF2E20Q4G', '運轉'], ['YW1B-M1E20B', '停止'], ['YW1B-M1E20Y', '復歸'], ['YW1S-3E20', '手／自動']].forEach((a, i) => dput(a[0], 170 + i * 70, 760, a[1]));
dput('YW1B-V4E02R', 500, 760, '急停');
dput('KA1725HA2（6 吋）', 320, 1700, '散熱');
PL.renumber(proj);
console.log(JSON.stringify(proj));
const iss = PL.runChecks(proj); console.error('issues', iss.length, iss.map(i => i.type + ':' + i.msg).slice(0, 20).join('\n'));
