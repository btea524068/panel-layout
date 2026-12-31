/* 盤面配置軟體：呼叫本機功能（WebView2 視窗用 pywebview，瀏覽器模式用 HTTP） */
(function (G) {
  const PL = G.PL = G.PL || {};
  let ready = null;
  // 判斷用哪一種方式呼叫本機功能：
  // EXE 視窗：pywebview 會用自己的本機網址載入畫面，api 晚一點才注入，所以要等 pywebviewready，不能看網址是 http 就當成瀏覽器模式
  // 瀏覽器模式（--serve）：網址帶 ?mode=http
  function waitPy() {
    if (ready) return ready;
    ready = new Promise(res => {
      if (G.pywebview && G.pywebview.api) return res('py');
      if (/[?&]mode=http\b/.test(location.search)) return res('http');
      let done = false;
      const fin = m => { if (!done) { done = true; res(m); } };
      G.addEventListener('pywebviewready', () => fin('py'));
      setTimeout(async () => {
        if (done) return;
        if (G.pywebview && G.pywebview.api) return fin('py');
        if (location.protocol.indexOf('http') === 0) {
          try { const r = await fetch('/api/ping', { method: 'POST', body: '[]' }); const j = await r.json(); if (j && j.ok) return fin('http'); } catch (e) { /* 不是本程式的伺服器 */ }
        }
        fin('none');
      }, 15000);
    });
    return ready;
  }
  PL.api = async function (name) {
    const args = Array.prototype.slice.call(arguments, 1);
    const mode = await waitPy();
    // 本機功能出錯時會傳回 {__error__: 訊息}，在這裡轉成錯誤，呼叫的地方照樣用 try/catch 接
    const chk = r => { if (r && typeof r === 'object' && r.__error__) throw new Error(r.__error__); return r; };
    if (mode === 'py') return chk(await G.pywebview.api[name].apply(G.pywebview.api, args));
    if (mode === 'http') {
      const r = await fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(args) });
      const j = await r.json();
      if (!j.ok) throw new Error(j.error || '失敗');
      return chk(j.result);
    }
    throw new Error('找不到本機程式，請從 EXE 開啟');
  };
})(window);
