/* 盤面配置軟體：固定資料（位號代碼表、紙張、線槽規格、預設值） */
(function (G) {
  const PL = G.PL = G.PL || {};
  // 裝置種類：中文名稱與各編號方式的代碼
  // iec2019 依 IEC 81346-2:2019；iec2009 只改了已知變動（PLC、按鈕與開關），其餘同 2019
  PL.DEVICES = {
    mccb:      { zh: '塑殼斷路器（無熔絲）', iec2019: 'QA', iec2009: 'QA', old: 'Q', tw: 'NFB' },
    mcb:       { zh: '小型斷路器',           iec2019: 'FC', iec2009: 'FC', old: 'F', tw: 'NFB' },
    fuse:      { zh: '保險絲座',             iec2019: 'FC', iec2009: 'FC', old: 'F', tw: 'F' },
    contactor: { zh: '電磁接觸器',           iec2019: 'QA', iec2009: 'QA', old: 'K', tw: 'MC' },
    overload:  { zh: '積熱電驛',             iec2019: 'FC', iec2009: 'FC', old: 'F', tw: 'TH' },
    relay:     { zh: '輔助繼電器',           iec2019: 'KF', iec2009: 'KF', old: 'K', tw: 'CR' },
    safety:    { zh: '安全繼電器',           iec2019: 'KF', iec2009: 'KF', old: 'K', tw: 'SR' },
    phase:     { zh: '相序保護電驛',         iec2019: 'BA', iec2009: 'BA', old: 'K', tw: 'PSR' },
    plc:       { zh: 'PLC CPU／基板',        iec2019: 'KE', iec2009: 'KF', old: 'A', tw: 'PLC' },
    plcio:     { zh: 'PLC 模組',             iec2019: 'KE', iec2009: 'KF', old: 'A', tw: 'PLC' },
    hmi:       { zh: '人機介面',             iec2019: 'PH', iec2009: 'PF', old: 'P', tw: 'HMI' },
    servo:     { zh: '伺服驅動器',           iec2019: 'TA', iec2009: 'TA', old: 'U', tw: 'SV' },
    vfd:       { zh: '變頻器',               iec2019: 'TA', iec2009: 'TA', old: 'U', tw: 'INV' },
    psu:       { zh: '直流電源供應器',       iec2019: 'TB', iec2009: 'TB', old: 'G', tw: 'PS' },
    trafo:     { zh: '變壓器',               iec2019: 'TA', iec2009: 'TA', old: 'T', tw: 'TR' },
    filter:    { zh: '雜訊濾波器',           iec2019: 'RB', iec2009: 'RB', old: 'Z', tw: 'NF' },
    resistor:  { zh: '煞車電阻',             iec2019: 'RA', iec2009: 'RA', old: 'R', tw: 'DBR' },
    pb:        { zh: '按鈕開關',             iec2019: 'SJ', iec2009: 'SF', old: 'S', tw: 'PB' },
    estop:     { zh: '緊急停止開關',         iec2019: 'SG', iec2009: 'SF', old: 'S', tw: 'EMS' },
    selector:  { zh: '選擇開關',             iec2019: 'SG', iec2009: 'SF', old: 'S', tw: 'COS' },
    lamp:      { zh: '指示燈',               iec2019: 'PF', iec2009: 'PF', old: 'H', tw: 'PL' },
    buzzer:    { zh: '蜂鳴器／警報喇叭',     iec2019: 'PJ', iec2009: 'PJ', old: 'H', tw: 'BZ' },
    tower:     { zh: '三色警示燈',           iec2019: 'PF', iec2009: 'PF', old: 'H', tw: 'TL' },
    pot:       { zh: '可變電阻',             iec2019: 'SG', iec2009: 'SF', old: 'R', tw: 'VR' },
    terminal:  { zh: '端子台',               iec2019: 'XD', iec2009: 'XD', old: 'X', tw: 'TB' },
    socket:    { zh: '插座',                 iec2019: 'XD', iec2009: 'XD', old: 'X', tw: 'CON' },
    switch:    { zh: '乙太網路交換器',       iec2019: 'KF', iec2009: 'KF', old: 'A', tw: 'HUB' },
    fan:       { zh: '盤用風扇',             iec2019: 'GQ', iec2009: 'GQ', old: 'E', tw: 'FAN' },
    hex:       { zh: '熱交換器',             iec2019: 'EG', iec2009: 'EG', old: 'E', tw: 'HEX' },
    ac:        { zh: '盤用冷氣',             iec2019: 'EC', iec2009: 'EC', old: 'E', tw: 'AC' },
    light:     { zh: '盤內照明',             iec2019: 'EA', iec2009: 'EA', old: 'E', tw: 'LT' },
    misc:      { zh: '其他',                 iec2019: 'UZ', iec2009: 'UZ', old: 'Z', tw: 'X' }
  };
  PL.SCHEMES = [
    { id: 'iec2019', name: 'IEC 81346-2:2019 國際標準（預設）', dash: true },
    { id: 'iec2009', name: 'IEC 81346-2:2009（舊 EPLAN 專案）', dash: true },
    { id: 'old', name: '舊式單字母（IEC 60750）', dash: true },
    { id: 'tw', name: '台灣慣用（NFB、MC…）', dash: false },
    { id: 'custom', name: '自訂（在代碼表自己改）', dash: true }
  ];
  PL.GROUP_COLOR = {
    plc: ['#dbe8fb', '#1f5fbf'], drv: ['#dcf1e4', '#1d7a46'], brk: ['#fbefc9', '#9a6a00'], ctr: ['#eadff7', '#6b3fa0'],
    rly: ['#e6e9ee', '#4a5568'], psu: ['#fde2d3', '#b4501f'], term: ['#f4f6f8', '#4a5568'], misc: ['#eef3f3', '#3d6b6b']
  };
  // 線槽規格（寬×高 mm），名稱依阿量習慣
  PL.DUCTS = { '2265': [22, 65], '3365': [33, 65], '4565': [45, 65], '6565': [65, 65], '5050': [50, 50], '8080': [80, 80] };
  PL.RAILS = { '35x7.5': [35, 7.5], '35x15': [35, 15] };
  // 雷射印表機常見紙張（mm，直式 寬×高）
  PL.PAPERS = [
    ['A3', 297, 420], ['A4', 210, 297], ['A5', 148, 210], ['A6', 105, 148], ['B4 JIS', 257, 364], ['B5 JIS', 182, 257],
    ['Letter', 215.9, 279.4], ['Legal', 215.9, 355.6], ['Executive', 184.2, 266.7], ['Statement', 139.7, 215.9],
    ['Folio', 215.9, 330.2], ['16K', 195, 270], ['8K', 270, 390], ['明信片', 100, 148], ['信封 #10', 104.8, 241.3],
    ['信封 DL', 110, 220], ['信封 C5', 162, 229], ['信封 Monarch', 98.4, 190.5]
  ];
  // 常用箱體（阿量提供 1 種，其餘自行加入）
  PL.DEFAULT_BOXES = [{ name: '落地箱 1300×2050×400（XZ-177c）', W: 1300, H: 2050, D: 400 }];
  PL.DEFAULT_CHECKS = {
    overlap: { on: true }, outside: { on: true },
    partGap: { on: true, v: 5 },          // 零件與零件最小間距 mm
    ductGap: { on: true, v: 5 },          // 零件與線槽最小距離 mm
    clear: { on: true },                  // 散熱間距
    clearDuct: { on: true },              // 散熱區不可壓到線槽（單顆可改）
    clearPart: { on: true },              // 散熱區不可壓到其他零件
    ductSpace: { on: true, v: 80 },       // 上下線槽最小間距
    doorPitch: { on: true },              // 門板零件最小中心距
    baseHit: { on: true, v: 20 },         // 門後底座與背板零件的深度餘裕
    depth: { on: true, v: 30 },           // 背板零件深度餘裕
    reserve: { on: true, v: 20 }          // 預留空間 %
  };
  PL.DEFAULT_SNAP = { rail: true, duct: true, edge: true, clearEdge: true, grid: false, gridSize: 5 };
  PL.DEFAULT_SHOW = { clear: true, gaps: true, issues: true, base: true, nameplate: true, cutout: true, ghost: false, holes: false };
  PL.SURFACE_KINDS = { plate: '背板', door: '門板', side: '側板', box: '操作箱' };
  PL.VERSION = '1.0.2';
})(typeof window !== 'undefined' ? window : globalThis);
