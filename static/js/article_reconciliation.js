(() => {
  const root = document.querySelector('[data-article-reconciliation]');
  if (!root) return;
  const $ = selector => root.querySelector(selector);
  const base = root.dataset.baseUrl;
  const status = $('[data-status]');
  const summary = $('[data-summary]');
  const results = $('[data-results]');
  const list = $('[data-list]');
  const search = $('[data-search]');
  const scanButton = $('[data-action="scan"]');
  let runId = null, scanCreatedAt = null, page = 1, total = 0, pageSize = 100, busy = false, searchTimer;

  function node(tag, value = '', className = '') {
    const element = document.createElement(tag);
    element.textContent = value;
    if (className) element.className = className;
    return element;
  }
  function setStatus(message, state = 'info') {
    status.textContent = message;
    status.dataset.state = state;
  }
  function setBusy(value) {
    busy = value;
    scanButton.disabled = value;
    root.querySelectorAll('.article-reconciliation__actions button, [data-action="previous"], [data-action="next"]').forEach(button => { button.disabled = value; });
  }
  async function api(url, options = {}) {
    const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', ...options });
    let data = {};
    try { data = await response.json(); }
    catch (_) {
      if (!response.ok) {
        throw new Error(`Il server ha restituito HTTP ${response.status} senza dettagli leggibili. Controlla logs/developer.log all'ora della scansione.`);
      }
    }
    if (!response.ok || data.ok === false) throw new Error(data.error || `Richiesta non riuscita (${response.status}).`);
    return data;
  }
  function actionUrl(code, action) {
    return `${base}/scans/${runId}/articles/${encodeURIComponent(code)}/${action}`;
  }
  function post(url, body) {
    return api(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, ...(body ? { body: JSON.stringify(body) } : {}) });
  }
  const wait = milliseconds => new Promise(resolve => setTimeout(resolve, milliseconds));
  async function waitForScan(taskId) {
    const deadline = Date.now() + 25 * 60 * 1000;
    while (Date.now() < deadline) {
      await wait(2000);
      const data = await api(`${base}/scans/tasks/${encodeURIComponent(taskId)}`);
      if (data.state === 'success') {
        if (data.result?.skipped) throw new Error('Il worker ha saltato la scansione: verifica che le attività MatrixWS non siano in pausa.');
        if (data.result?.ok === false) throw new Error(data.result.error || 'Scansione MatrixWS non riuscita.');
        return data.result;
      }
      if (data.state === 'failure') throw new Error(data.error || 'Scansione MatrixWS non riuscita.');
      setStatus('MatrixWS sta leggendo il catalogo articoli. Puoi lasciare aperta questa pagina.');
    }
    throw new Error('La scansione non è terminata entro 25 minuti. Controlla logs/tasks.log prima di riprovare.');
  }

  function renderTargetResults(container, articles, input, row) {
    container.replaceChildren();
    container.hidden = articles.length === 0;
    for (const article of articles) {
      const option = node('button', `${article.code} · ${article.description}${article.additional ? ` · ${article.additional}` : ''}`, 'article-reconciliation__target-option');
      option.type = 'button';
      option.addEventListener('click', () => {
        input.value = `${article.code} · ${article.description}`;
        input.dataset.targetCode = article.code;
        row.querySelector('[data-action="merge"]').disabled = false;
        container.replaceChildren();
        container.hidden = true;
      });
      container.append(option);
    }
  }

  function renderArticle(article) {
    let targetSearchTimer;
    const row = node('article', '', 'article-reconciliation__item');
    const identity = node('div', '', 'article-reconciliation__identity');
    const code = node('div', '', 'article-reconciliation__field');
    code.append(node('span', 'Codice articolo'), node('strong', article.code));
    const description = node('div', '', 'article-reconciliation__field');
    description.append(node('span', 'Descrizione'), node('strong', article.description || '—'));
    const additional = node('div', '', 'article-reconciliation__field');
    additional.append(node('span', 'Descrizione aggiuntiva'), node('strong', article.additional || '—'));
    const provenance = node('div', '', 'article-reconciliation__provenance');
    provenance.append(
      node('span', 'Fonte del dato: anagrafica LDApp'),
      node('span', `MatrixWS 500004/1: codice non restituito nella verifica del ${scanCreatedAt ? new Date(scanCreatedAt).toLocaleString('it-IT') : 'timestamp non disponibile'}`),
    );
    identity.append(code, description, additional, provenance);

    const merge = node('div', '', 'article-reconciliation__merge');
    const targetInput = node('input', '', 'form-control');
    targetInput.type = 'search'; targetInput.placeholder = 'Cerca codice o descrizione del nuovo articolo'; targetInput.autocomplete = 'off';
    const mergeButton = node('button', 'Fondi', 'btn btn-outline-primary'); mergeButton.type = 'button'; mergeButton.disabled = true;
    const targetResults = node('div', '', 'article-reconciliation__target-results');
    merge.append(targetInput, mergeButton, targetResults);

    const actions = node('div', '', 'article-reconciliation__actions');
    const archive = node('button', 'Archivia', 'btn btn-outline-secondary'); archive.type = 'button';
    const remove = node('button', 'Cancella definitivamente', 'btn btn-outline-danger'); remove.type = 'button';
    actions.append(archive, remove);
    row.append(identity, merge, actions);

    archive.addEventListener('click', async () => {
      if (busy || !window.confirm(`Archiviare ${article.code}? L'articolo resterà nello storico e verrà nascosto dalle ricerche.`)) return;
      setBusy(true);
      try { await post(actionUrl(article.code, 'archive')); setStatus(`${article.code} archiviato.`, 'success'); await loadPage(page); }
      catch (error) { setStatus(error.message, 'error'); }
      finally { setBusy(false); }
    });

    remove.addEventListener('click', async () => {
      if (busy) return;
      setBusy(true);
      try {
        const impactData = await api(actionUrl(article.code, 'impact'));
        const impact = impactData.impact;
        if (impact.blockers.length) {
          const blocking = impact.blockers.map(item => `${item.table}${item.count ? ` (${item.count})` : ''}`).join(', ');
          throw new Error(`Cancellazione non disponibile: riferimenti storici da gestire in ${blocking}. Puoi archiviare o fondere l'articolo.`);
        }
        const confirmed = window.confirm(`Cancellare definitivamente ${article.code}? Saranno scollegati ${impact.unlink_rows} riferimenti storici, rimossi ${impact.cascade_rows} record collegati e ${impact.link_rows} collegamenti alle etichette. Questa azione non si può annullare.`);
        if (!confirmed) return;
        await post(actionUrl(article.code, 'delete'));
        setStatus(`${article.code} cancellato definitivamente.`, 'success');
        await loadPage(page);
      } catch (error) { setStatus(error.message, 'error'); }
      finally { setBusy(false); }
    });

    mergeButton.addEventListener('click', async () => {
      if (busy || !targetInput.dataset.targetCode) return;
      const target = targetInput.dataset.targetCode;
      if (!window.confirm(`Fondere ${article.code} in ${target}? I riferimenti saranno trasferiti e resteranno descrizione e prezzi del nuovo codice.`)) return;
      setBusy(true);
      try {
        await post(actionUrl(article.code, 'merge'), { target_code: target });
        setStatus(`${article.code} fuso in ${target}.`, 'success');
        await loadPage(page);
      } catch (error) { setStatus(error.message, 'error'); }
      finally { setBusy(false); }
    });

    targetInput.addEventListener('input', () => {
      targetInput.dataset.targetCode = '';
      mergeButton.disabled = true;
      clearTimeout(targetSearchTimer);
      const query = targetInput.value.trim();
      if (query.length < 2) { targetResults.replaceChildren(); targetResults.hidden = true; return; }
      targetSearchTimer = setTimeout(async () => {
        try {
          const data = await api(`${base}/scans/${runId}/targets?q=${encodeURIComponent(query)}`);
          renderTargetResults(targetResults, data.articles, targetInput, row);
        } catch (error) { setStatus(error.message, 'error'); }
      }, 250);
    });
    return row;
  }

  async function loadPage(requestedPage = 1) {
    if (!runId) return;
    page = requestedPage;
    const query = new URLSearchParams({ page: String(page), q: search.value.trim() });
    const data = await api(`${base}/scans/${runId}?${query}`);
    total = data.missing_count_current;
    pageSize = data.page_size;
    $('[data-missing-count]').textContent = total;
    $('[data-archived-count]').textContent = data.archived_count;
    list.replaceChildren();
    if (!data.articles.length) list.append(node('p', 'Nessun articolo assente trovato.', 'article-reconciliation__empty'));
    else data.articles.forEach(article => list.append(renderArticle(article)));
    const pages = Math.max(1, Math.ceil(total / pageSize));
    $('[data-page-label]').textContent = `${total} articoli · pagina ${page} di ${pages}`;
    $('[data-action="previous"]').hidden = page <= 1;
    $('[data-action="next"]').hidden = page >= pages;
  }

  scanButton.addEventListener('click', async () => {
    if (busy) return;
    setBusy(true); setStatus('Lettura e controllo completo del catalogo MatrixWS in corso…');
    summary.hidden = true; results.hidden = true; runId = null;
    try {
      const started = await post(`${base}/scans`);
      if (!started.task_id) throw new Error('Il server non ha restituito l’identificativo della scansione.');
      setStatus('Scansione MatrixWS avviata. Lettura del catalogo in corso…');
      const data = await waitForScan(started.task_id);
      runId = data.run_id;
      scanCreatedAt = data.created_at;
      page = 1; search.value = '';
      $('[data-source-count]').textContent = data.source_count;
      $('[data-app-count]').textContent = data.article_count;
      $('[data-missing-count]').textContent = data.missing_count;
      $('[data-scan-time]').textContent = `Confronto anagrafica LDApp vs MatrixWS 500004/1 · Scansione ${new Date(data.created_at).toLocaleString('it-IT')} · ${data.skipped_rows} righe MatrixWS senza codice/descrizione ignorate.`;
      summary.hidden = false; results.hidden = false;
      setStatus('Scansione completa. Nessun articolo è stato modificato.', 'success');
      await loadPage(1);
    } catch (error) { setStatus(error.message, 'error'); }
    finally { setBusy(false); }
  });
  $('[data-action="previous"]').addEventListener('click', () => { if (!busy) loadPage(page - 1).catch(error => setStatus(error.message, 'error')); });
  $('[data-action="next"]').addEventListener('click', () => { if (!busy) loadPage(page + 1).catch(error => setStatus(error.message, 'error')); });
  search.addEventListener('input', () => {
    if (!runId) return;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => loadPage(1).catch(error => setStatus(error.message, 'error')), 180);
  });
})();
