/* 盤面配置軟體：呼叫本機功能（WebView2 視窗用 pywebview，瀏覽器模式用 HTTP） */
(function (G) {
  const PL = G.PL = G.PL || {};
  let ready = null;
  function waitPy() {
    if (ready) return ready;
    ready = new Promise(res => {
      if (G.pywebview && G.pywebview.api) return res('py');
      if (location.protocol.indexOf('http') === 0) return res('http');
      let done = false;
      G.addEventListener('pywebviewready', () => { if (!done) { done = true; res('py'); } });
      setTimeout(() => { if (!done) { done = true; res(G.pywebview && G.pywebview.api ? 'py' : 'none'); } }, 4000);
    });
    return ready;
  }
  PL.api = async function (name) {
    const args = Array.prototype.slice.call(arguments, 1);
    const mode = await waitPy();
    if (mode === 'py') return G.pywebview.api[name].apply(G.pywebview.api, args);
    if (mode === 'http') {
      const r = await fetch('/api/' + name, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(args) });
      const j = await r.json();
      if (!j.ok) throw new Error(j.error || '失敗');
      return j.result;
    }
    throw new Error('找不到本機程式，請從 EXE 開啟');
  };
})(window);
