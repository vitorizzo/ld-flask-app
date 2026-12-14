(() => {
  const root = document.querySelector('[data-labels]');
  if (!root) return;
  const base = root.dataset.url;
  const el = key => root.querySelector(`[data-label-${key}]`);
  const editor = el('editor'), status = el('status'), save = el('save');
  const fields = ['riga_1', 'riga_2', 'riga_3', 'riga_4', 'prezzo'];
  let selected = null, revision = 0, dirty = false, busy = false, loading = false;
  let queueTimer, queueProcessing = false, queueStopped = false, queueNeedsPolling = false;
  let productGeneration = 0, queueGeneration = 0, classificationGeneration = 0;
  let classificationTimer, classificationKey = '', classificationController;
  const catalogEditing = { company: null, keyword: null };
  const searchInput = document.getElementById('labelSearch');
  const setStatus = (message, error = false) => {
    status.textContent = message;
    status.setAttribute('data-state', error ? 'error' : 'info');
    status.setAttribute('role', error ? 'alert' : 'status');
  };
  const node = (tag, text, cls) => {
    const result = document.createElement(tag); result.textContent = text;
    if (cls) result.className = cls;
    return result;
  };
  const button = (text, callback) => {
    const result = node('button', text, 'btn btn-outline-secondary'); result.type = 'button';
    result.addEventListener('click', callback); return result;
  };
  const iconButton = (label, icon, callback, danger = false) => {
    const result = button('', callback);
    result.title = label; result.setAttribute('aria-label', label);
    if (danger) result.className += ' label-catalog-delete';
    const glyph = node('i', '', `fa-solid fa-${icon}`);
    glyph.setAttribute('aria-hidden', 'true'); result.append(glyph);
    return result;
  };
  async function api(path, method = 'GET', body, signal) {
    const response = await fetch(base + path, { method, credentials: 'same-origin', cache: 'no-store',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }), ...(signal ? { signal } : {}) });
    if (response.redirected || response.status === 401 || response.status === 403) throw Error('Accesso non consentito o sessione scaduta. Accedi con un profilo staff abilitato.');
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw Error(data.error || `Operazione non riuscita (${response.status}).`);
    return data;
  }
  async function action(callback) {
    if (busy || loading) return;
    busy = true; save.disabled = true; el('fields').disabled = true;
    try { await callback(); } catch (error) { setStatus(error.message, true); }
    finally { busy = false; save.disabled = loading; el('fields').disabled = loading; }
  }
  const values = () => {
    const data = Object.fromEntries(fields.map(key => [key, editor.elements.namedItem(key).value]));
    if (data.prezzo.includes(',')) data.prezzo = data.prezzo.replaceAll('.', '').replace(',', '.');
    return data;
  };
  function preview() {
    const data = values(), requestedLayout = editor.elements.namedItem('layout').value;
    const layout = requestedLayout === 'auto' ? (el('classification').dataset.layout || 'normale') : requestedLayout;
    const sample = el('preview'); sample.replaceChildren();
    sample.className = `label-preview label-preview--${layout === 'catalogo' ? 'catalogo' : 'normale'}`;
    sample.setAttribute('role', 'img');
    sample.setAttribute('aria-label', `Etichetta Brother 25 mm, layout ${layout === 'catalogo' ? 'Catalogo LD' : 'Standard'}`);
    const artwork = node('div', '', 'label-preview-artwork');
    fields.slice(0, 4).forEach((key, index) => {
      const line = node('div', index === 3 ? '' : (data[key] || '\u00a0'), `label-preview-line label-preview-line--${index + 1}`);
      if (index === 3) line.append(node('span', data[key] || '\u00a0', 'label-preview-size-text'));
      artwork.append(line);
    });
    const raw = data.prezzo.trim();
    const amount = Number(raw.includes(',') ? raw.replaceAll('.', '').replace(',', '.') : raw);
    artwork.append(node('strong', raw && Number.isFinite(amount)
      ? `€ ${new Intl.NumberFormat('it-IT', { useGrouping: "always", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(amount)}`
      : 'Prezzo da inserire', 'label-preview-price'));
    sample.append(artwork);
  }
  function fill(data) {
    fields.forEach(key => { editor.elements.namedItem(key).value = data[key] ?? ''; });
    preview();
    updateClassification();
  }
  editor.addEventListener('input', () => {
    dirty = true; preview(); updateClassification();
  });
  editor.elements.namedItem('layout').addEventListener('change', () => { preview(); updateClassification(); });
  function showClassification(data) {
    el('classification').dataset.layout = data.layout;
    el('classification').textContent = `Automatico: ${data.layout === 'catalogo' ? 'Catalogo LD' : 'Standard'}${data.matches.length ? ' · ' + data.matches.join(', ') : ' · nessuna azienda o parola chiave trovata'}`;
    preview();
  }
  function updateClassification(force = false, immediate = false) {
    if (!selected) return;
    const data = Object.fromEntries(fields.slice(0, 3).map(key => [key, editor.elements.namedItem(key).value]));
    const key = JSON.stringify(data);
    if (!force && key === classificationKey) return;
    classificationKey = key;
    clearTimeout(classificationTimer);
    if (classificationController) classificationController.abort();
    const own = ++classificationGeneration;
    el('classification').textContent = 'Testi modificati: aggiornamento layout automatico…';
    const run = async () => {
      classificationController = new AbortController();
      try {
        const result = await api('/api/classify', 'POST', data, classificationController.signal);
        if (own === classificationGeneration) showClassification(result);
      } catch (error) {
        if (own !== classificationGeneration || error.name === 'AbortError') return;
        classificationKey = '';
        el('classification').textContent = `${error.message} Premi Verifica layout per riprovare.`;
      }
    };
    if (immediate) run(); else classificationTimer = setTimeout(run, 200);
  }
  async function choose(code) {
    if (busy || loading) return;
    if (dirty && !window.confirm('Scartare i dati dell’etichetta non ancora aggiunta alla lista?')) return;
    cancelProductSearch();
    const own = ++productGeneration; loading = true; save.disabled = true; el('fields').disabled = true;
    try {
      const data = await api('/api/article/' + encodeURIComponent(code));
      if (own !== productGeneration) return;
      selected = data.article; revision = data.revision; dirty = false;
      el('article').textContent = `${selected.code} · ${selected.name || ''}`;
      el('reuse').textContent = data.label ? `Etichetta esistente della famiglia ${selected.base_code}. Puoi aggiornare testi e prezzo.` : `Nuova etichetta per la famiglia ${selected.base_code}.`;
      editor.elements.namedItem('copies').value = '1'; editor.elements.namedItem('layout').value = 'auto';
      fill({ ...(data.label || { riga_1: selected.name, riga_2: selected.detail }), prezzo: selected.current_price });
      el('price-note').textContent = selected.current_price === '' ? ' Prezzo 3 assente: inserisci il prezzo da stampare.' : ` Prezzo 3 attuale: € ${selected.current_price}`;
      el('current-price').disabled = selected.current_price === '';
      el('archive-results').replaceChildren(); document.getElementById('labelArchive').value = '';
      cancelArchiveSearch();
      editor.hidden = false; setStatus('');
      searchInput.value = `${selected.code} · ${selected.name || ''}`;
      cancelProductSearch();
    } catch (error) { setStatus(error.message, true); }
    finally { if (own === productGeneration) { loading = false; save.disabled = busy; el('fields').disabled = busy; } }
  }
  function activeSearch(input, container, endpoint, render) {
    let timer, generation = 0, controller;
    const cancel = () => {
      clearTimeout(timer); generation++;
      if (controller) controller.abort();
      container.replaceChildren(); container.hidden = true;
    };
    const search = (immediate = false) => {
      cancel(); const own = generation;
      const query = input.value.trim(); if (query.length < 2) return;
      const run = async (page = 1) => {
        controller = new AbortController(); container.textContent = 'Ricerca…';
        container.hidden = false;
        try {
          const response = await fetch(endpoint + encodeURIComponent(query) + (page > 1 ? '&page=' + page : ''), { cache: 'no-store', credentials: 'same-origin', signal: controller.signal, headers: { 'Content-Type': 'application/json', Accept: 'application/json' } });
          if (!response.ok || response.redirected) throw Error('Ricerca non disponibile. Verifica l’accesso.');
          const data = await response.json(); if (own !== generation) return;
          container.replaceChildren(); render(data);
          if (!container.childNodes.length) container.textContent = 'Nessun risultato.';
          if (page > 1) container.append(button('Risultati precedenti', () => run(page - 1)));
          if (data.has_more) container.append(button('Altre annate / risultati', () => run(page + 1)));
        } catch (error) { if (own === generation && error.name !== 'AbortError') container.textContent = error.message; }
      };
      if (immediate) run(); else timer = setTimeout(() => run(), 220);
    };
    input.addEventListener('input', () => search());
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); search(true); }
    });
    return cancel;
  }
  const cancelProductSearch = activeSearch(searchInput, el('results'), root.dataset.search + '?q=', data => {
    if (data.barcode_search) el('results').append(node('p', 'Barcode riconosciuto: scegli l’annata / prodotto da usare per l’etichetta.'));
    data.products.forEach(product => {
      const row = node('div', '', 'label-result');
      row.append(button(`${product.code} · ${product.name} · ${product.detail || ''}`, () => choose(product.code))); el('results').append(row);
    });
  });
  const cancelArchiveSearch = activeSearch(document.getElementById('labelArchive'), el('archive-results'), base + '/api/archive?q=', data => {
    data.rows.forEach(row => {
      const result = node('div', '', 'label-result');
      result.append(button(`${row.riga_1} · ${row.riga_2} · ${row.riga_3} · ${row.riga_4} · ${row.prezzo || 'Prezzo assente'}`, () => {
        if (busy || loading) return;
        fill({ ...row, prezzo: selected.current_price }); dirty = true;
        document.getElementById('labelArchive').value = row.riga_1 || '';
        cancelArchiveSearch();
        setStatus('Etichetta copiata. Prezzo 3 dell’articolo mantenuto.');
      })); el('archive-results').append(result);
    });
  });
  el('current-price').addEventListener('click', () => {
    if (selected && !busy && !loading) { editor.elements.namedItem('prezzo').value = selected.current_price; dirty = true; preview(); }
  });
  el('classify').addEventListener('click', () => updateClassification(true, true));
  async function refreshQueue() {
    const own = ++queueGeneration;
    const data = await api('/api/queue'); if (own !== queueGeneration) return;
    el('queue').replaceChildren(); let total = 0;
    data.rows.forEach(row => {
      total += row.copies;
      const item = node('div', '', 'label-queue-row');
      item.append(node('strong', `${row.article_code} · ${row.layout === 'catalogo' ? 'Catalogo LD' : 'Standard'}`), node('p', fields.slice(0, 4).map(key => row[key]).filter(Boolean).join(' · ') + ` · € ${row.prezzo}`));
      const controls = node('div', '', 'labels-actions');
      const state = row.status || 'queued';
      const names = { queued: 'In coda', printing: 'In stampa', error: 'Errore' };
      controls.append(node('span', `${row.copies} copie`, 'label-queue-copies'),
        node('span', names[state] || 'Errore', `label-queue-status label-queue-status--${state}`));
      if (row.error) controls.append(node('p', row.error, 'label-queue-error'));
      if (state === 'error') {
        if (!row.job_id || [7, 8, 9].includes(row.printer_state)) {
          controls.append(button('Riprova', () => action(async () => {
            if (!window.confirm('Hai controllato la stampante? Conferma solo se occorre stampare di nuovo questa etichetta.')) return;
            try { await api('/api/queue/' + row.id + '/print', 'POST', { revision: row.revision }); }
            finally { await refreshQueue(); }
          })));
        }
        if (!row.job_id || [7, 8, 9].includes(row.printer_state)) controls.append(button('Rimuovi', () => action(async () => {
          await api('/api/queue/' + row.id, 'DELETE', { revision: row.revision }); await refreshQueue();
        })));
      }
      item.append(controls); el('queue').append(item);
    });
    el('count').textContent = `${data.rows.length} voci · ${total} copie`;
    queueNeedsPolling = data.rows.some(row => row.status !== 'error' || (row.job_id && ![7, 8, 9].includes(row.printer_state)));
    scheduleQueue();
  }
  editor.addEventListener('submit', event => {
    event.preventDefault(); if (!selected) return;
    action(async () => {
      const data = await api('/api/queue', 'POST', { ...values(), article_code: selected.code, revision,
        copies: editor.elements.namedItem('copies').value, layout: editor.elements.namedItem('layout').value });
      revision = data.revision; dirty = false; setStatus('Etichetta in coda di stampa.');
      clearTimeout(classificationTimer); classificationGeneration++;
      if (classificationController) classificationController.abort();
      if (data.matches) showClassification({ ...data, layout: data.automatic_layout || (data.matches.length ? 'catalogo' : 'normale') });
      await refreshQueue();
    });
  });
  function scheduleQueue() {
    clearTimeout(queueTimer);
    if (!queueStopped && queueNeedsPolling) queueTimer = setTimeout(processQueue, 2500);
  }
  async function processQueue() {
    if (queueStopped) return;
    if (busy || loading || queueProcessing) { scheduleQueue(); return; }
    queueProcessing = true;
    try {
      const data = await api('/api/queue/process', 'POST', {});
      if (data.completed) setStatus(`${data.completed} etichette completate dalla stampante.`);
      await refreshQueue();
    } catch (error) { setStatus(error.message, true); }
    finally { queueProcessing = false; scheduleQueue(); }
  }
  el('refresh').addEventListener('click', () => { queueNeedsPolling = true; processQueue(); });
  el('clear').addEventListener('click', () => {
    searchInput.value = ''; cancelProductSearch(); searchInput.focus();
  });
  el('archive-clear').addEventListener('click', () => {
    const input = document.getElementById('labelArchive');
    input.value = ''; cancelArchiveSearch(); input.focus();
  });
  for (const [buttonId, inputId] of [['labelScan', 'labelSearch'], ['labelArchiveScan', 'labelArchive']]) {
  const scan = document.getElementById(buttonId);
  if (typeof window.initScanner === 'function' && typeof window.ZXing !== 'undefined') {
    window.initScanner(buttonId, inputId);
  } else {
    scan.disabled = true;
    scan.title = 'Scanner non disponibile: digita il barcode o usa il lettore.';
  }
  }
  const cleanup = () => {
    clearTimeout(classificationTimer); classificationGeneration++; classificationKey = '';
    if (classificationController) classificationController.abort();
    queueStopped = true; clearTimeout(queueTimer);
    cancelProductSearch(); cancelArchiveSearch();
    if (typeof window.stopScanner === 'function') window.stopScanner();
    const scanner = document.getElementById('scanner-modal');
    if (scanner) scanner.style.display = 'none';
  };
  window.addEventListener('pagehide', cleanup);
  window.addEventListener('pageshow', () => { queueStopped = false; queueNeedsPolling = true; updateClassification(true); processQueue(); });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) cleanup();
    else { queueStopped = false; queueNeedsPolling = true; updateClassification(true); processQueue(); }
  });
  async function refreshCatalog() {
    const data = await api('/api/catalog');
    const select = document.getElementById('labelCompany'), previousCompany = select.value;
    select.replaceChildren();
    const empty = node('option', 'Senza azienda associata'); empty.value = ''; select.append(empty);
    data.companies.forEach(company => {
      const option = node('option', company.name + (company.active ? '' : ' · disattiva'));
      option.value = company.id; option.disabled = !company.active; select.append(option);
    });
    select.value = data.companies.some(company => String(company.id) === String(previousCompany)) ? previousCompany : '';
    el('companies').replaceChildren(); el('keywords').replaceChildren();
    for (const [kind, rows, target] of [['company', data.companies, el('companies')], ['keyword', data.keywords, el('keywords')]]) {
      rows.forEach(row => {
        const item = node('div', '', 'label-catalog-row');
        const company = data.companies.find(c => c.id === row.company_id);
        const name = row.name || row.keyword;
        item.append(node('span', `${name}${company ? ' · ' + company.name : ''}${row.active ? '' : ' · disattiva'}`, 'label-catalog-name'));
        const actions = node('div', '', 'label-catalog-actions');
        actions.setAttribute('role', 'group'); actions.setAttribute('aria-label', `Azioni per ${name}`);
        actions.append(iconButton(`Modifica ${name}`, 'pen-to-square', () => {
          if (busy || loading) return;
          catalogEditing[kind] = row.id;
          const input = document.getElementById(kind === 'company' ? 'labelCompanyName' : 'labelKeyword');
          input.value = name;
          if (kind === 'keyword') select.value = row.company_id ?? '';
          el(kind + '-save').textContent = 'Salva modifiche'; el(kind + '-cancel').hidden = false;
          input.focus(); input.scrollIntoView?.({ block: 'center', behavior: 'smooth' });
        }), iconButton(`${row.active ? 'Disattiva' : 'Riattiva'} ${name}`, row.active ? 'toggle-on' : 'toggle-off', () => action(async () => {
          await api(`/api/catalog/${kind}/${row.id}`, 'PATCH', { active: !row.active }); await refreshCatalog();
        })), iconButton(`Elimina ${name}`, 'trash-can', () => action(async () => {
          const associated = kind === 'company' ? data.keywords.filter(keyword => keyword.company_id === row.id) : [];
          const message = kind === 'company'
            ? `Eliminare definitivamente l’azienda “${name}” e tutte le sue ${associated.length} parole chiave associate?`
            : `Eliminare definitivamente la parola chiave “${name}”?`;
          if (!window.confirm(message)) return;
          await api(`/api/catalog/${kind}/${row.id}`, 'DELETE');
          if (catalogEditing[kind] === row.id) resetCatalogForm(kind);
          if (kind === 'company' && associated.some(keyword => keyword.id === catalogEditing.keyword)) resetCatalogForm('keyword');
          await refreshCatalog(); setStatus('Voce del catalogo eliminata.');
        }), true));
        item.append(actions); target.append(item);
      });
    }
    updateClassification(true);
  }
  function resetCatalogForm(kind) {
    catalogEditing[kind] = null;
    el(kind + '-form').reset(); el(kind + '-cancel').hidden = true;
    el(kind + '-save').textContent = kind === 'company' ? 'Salva azienda' : 'Salva parola chiave';
  }
  for (const kind of ['company', 'keyword']) {
    el(kind + '-cancel').addEventListener('click', () => { if (!busy) resetCatalogForm(kind); });
    el(kind + '-form').addEventListener('submit', event => {
      event.preventDefault(); const form = event.target;
      action(async () => {
        const data = { kind, value: form.elements.namedItem('value').value };
        if (kind === 'keyword') data.company_id = form.elements.namedItem('company_id').value ? Number(form.elements.namedItem('company_id').value) : null;
        const editingId = catalogEditing[kind];
        await api(editingId === null ? '/api/catalog' : `/api/catalog/${kind}/${editingId}`,
          editingId === null ? 'POST' : 'PATCH', data);
        resetCatalogForm(kind); await refreshCatalog(); setStatus('Catalogo aggiornato. Le voci già in lista mantengono il layout salvato.');
      });
    });
  }
  window.addEventListener('beforeunload', event => { if (dirty || busy) { event.preventDefault(); event.returnValue = ''; } });
  Promise.all([refreshQueue(), refreshCatalog()]).catch(error => { setStatus(error.message + ' Verifica che la migrazione etichette sia applicata.', true); });
})();
