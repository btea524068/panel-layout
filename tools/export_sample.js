// 把範例專案轉成繪圖指令 JSON：node tools/export_sample.js > /tmp/dw.json
const path = require('path'), fs = require('fs');
global.PL = {};
['data.js', 'model.js', 'checks.js', 'snap.js', 'exporter.js'].forEach(f => require(path.join(__dirname, '..', 'app', 'ui', 'js', f)));
const proj = JSON.parse(fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'app', 'data', '範例專案.panel.json'), 'utf8'));
console.log(JSON.stringify(PL.buildDrawing(proj, {})));
