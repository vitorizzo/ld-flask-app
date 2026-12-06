(() => {
  const root = document.querySelector('[data-labels]');
  if (!root) return;
  const base = root.dataset.url;
  const el = key => root.querySelector(`[data-label-${key}]`);
  const editor = el('editor'), status = el('status'), save = el('save');
  const fields = ['riga_1', 'riga_2', 'riga_3', 'riga_4', 'prezzo'];
  let selected = null, revision = 0, dirty = false, busy = false, loading = false;
  let productGeneration = 0, queueGeneration = 0, classificationGeneration = 0;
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
  async function api(path, method = 'GET', body) {
    const response = await fetch(base + path, { method, credentials: 'same-origin', cache: 'no-store',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
    if (response.redirected || response.status === 401 || response.status === 403) throw Error('Accedi nuovamente con un profilo Developer.');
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
    el('classification').dataset.layout = '';
    classificationGeneration++; el('classification').textContent = 'Verifica il layout dopo aver completato i testi.';
    preview();
  }
  editor.addEventListener('input', () => {
    dirty = true; classificationGeneration++; el('classification').dataset.layout = ''; preview();
    el('classification').textContent = 'Testi modificati: verifica nuovamente il layout.';
  });
  editor.elements.namedItem('layout').addEventListener('change', preview);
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
      const run = async () => {
        controller = new AbortController(); container.textContent = 'Ricerca…';
        container.hidden = false;
        try {
          const response = await fetch(endpoint + encodeURIComponent(query), { cache: 'no-store', credentials: 'same-origin', signal: controller.signal, headers: { 'Content-Type': 'application/json', Accept: 'application/json' } });
          if (!response.ok || response.redirected) throw Error('Ricerca non disponibile. Verifica l’accesso.');
          const data = await response.json(); if (own !== generation) return;
          container.replaceChildren(); render(data);
          if (!container.childNodes.length) container.textContent = 'Nessun risultato.';
        } catch (error) { if (own === generation && error.name !== 'AbortError') container.textContent = error.message; }
      };
      if (immediate) run(); else timer = setTimeout(run, 220);
    };
    input.addEventListener('input', () => search());
    input.addEventListener('keydown', event => {
      if (event.key === 'Enter') { event.preventDefault(); search(true); }
    });
    return cancel;
  }
  const cancelProductSearch = activeSearch(searchInput, el('results'), root.dataset.search + '?q=', data => {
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
        fill(row); dirty = true; setStatus('Etichetta dell’archivio proposta: verifica i campi prima di salvare.');
      })); el('archive-results').append(result);
    });
  });
  el('current-price').addEventListener('click', () => {
    if (selected && !busy && !loading) { editor.elements.namedItem('prezzo').value = selected.current_price; dirty = true; preview(); }
  });
  el('classify').addEventListener('click', async () => {
    const own = ++classificationGeneration;
    try { const data = await api('/api/classify', 'POST', values());
      if (own === classificationGeneration) { el('classification').dataset.layout = data.layout; preview(); el('classification').textContent = `Automatico: ${data.layout === 'catalogo' ? 'Catalogo LD' : 'Standard'}${data.matches.length ? ' · ' + data.matches.join(', ') : ' · nessuna parola chiave trovata'}`; }
    } catch (error) { if (own === classificationGeneration) el('classification').textContent = error.message; }
  });
  async function refreshQueue() {
    const own = ++queueGeneration;
    const data = await api('/api/queue'); if (own !== queueGeneration) return;
    el('queue').replaceChildren(); let total = 0;
    data.rows.forEach(row => {
      total += row.copies;
      const item = node('div', '', 'label-queue-row');
      item.append(node('strong', `${row.article_code} · ${row.layout === 'catalogo' ? 'Catalogo LD' : 'Standard'}`), node('p', fields.slice(0, 4).map(key => row[key]).filter(Boolean).join(' · ') + ` · € ${row.prezzo}`));
      const controls = node('div', '', 'labels-actions');
      const copies = document.createElement('input'); copies.type = 'number'; copies.min = '1'; copies.max = '999'; copies.step = '1'; copies.value = row.copies; copies.className = 'form-control'; copies.setAttribute('aria-label', `Copie ${row.article_code}`);
      controls.append(copies, button('Aggiorna copie', () => action(async () => {
        await api('/api/queue/' + row.id, 'PATCH', { copies: copies.value, revision: row.revision }); await refreshQueue(); setStatus('Copie aggiornate.');
      })), button('Rimuovi dalla lista', () => action(async () => {
        await api('/api/queue/' + row.id, 'DELETE', { revision: row.revision }); await refreshQueue(); setStatus('Voce rimossa dalla lista.');
      })), button('Stampa', () => action(async () => {
        setStatus('Invio alla stampante…');
        let data;
        try { data = await api('/api/queue/' + row.id + '/print', 'POST', { revision: row.revision }); }
        catch (error) {
          await refreshQueue().catch(() => {});
          throw Error(`${error.message}. Controlla la stampante prima di un nuovo invio.`);
        }
        setStatus(`Etichetta inviata alla stampante · ${data.job}. Verifica la stampa prima di rimuovere la voce.`);
        await refreshQueue().catch(() => {});
      })));
      item.append(controls); el('queue').append(item);
    });
    el('count').textContent = `${data.rows.length} voci · ${total} copie`;
  }
  editor.addEventListener('submit', event => {
    event.preventDefault(); if (!selected) return;
    action(async () => {
      const data = await api('/api/queue', 'POST', { ...values(), article_code: selected.code, revision,
        copies: editor.elements.namedItem('copies').value, layout: editor.elements.namedItem('layout').value });
      revision = data.revision; dirty = false; setStatus(`Etichetta salvata e aggiunta alla lista · ${data.layout}.`);
      await refreshQueue();
    });
  });
  el('refresh').addEventListener('click', () => action(refreshQueue));
  el('clear').addEventListener('click', () => {
    searchInput.value = ''; cancelProductSearch(); searchInput.focus();
  });
  const scan = document.getElementById('labelScan');
  if (typeof window.initScanner === 'function' && typeof window.ZXing !== 'undefined') {
    window.initScanner('labelScan', 'labelSearch');
  } else {
    scan.disabled = true;
    scan.title = 'Scanner non disponibile: digita il barcode o usa il lettore.';
  }
  const cleanup = () => {
    cancelProductSearch(); cancelArchiveSearch();
    if (typeof window.stopScanner === 'function') window.stopScanner();
    const scanner = document.getElementById('scanner-modal');
    if (scanner) scanner.style.display = 'none';
  };
  window.addEventListener('pagehide', cleanup);
  document.addEventListener('visibilitychange', () => { if (document.hidden) cleanup(); });
  async function refreshCatalog() {
    const data = await api('/api/catalog');
    const select = document.getElementById('labelCompany'); select.replaceChildren();
    const empty = node('option', 'Senza azienda associata'); empty.value = ''; select.append(empty);
    data.companies.filter(company => company.active).forEach(company => { const option = node('option', company.name); option.value = company.id; select.append(option); });
    el('companies').replaceChildren(); el('keywords').replaceChildren();
    for (const [kind, rows, target] of [['company', data.companies, el('companies')], ['keyword', data.keywords, el('keywords')]]) {
      rows.forEach(row => {
        const item = node('div', '', 'label-catalog-row');
        const company = data.companies.find(c => c.id === row.company_id);
        item.append(node('span', `${row.name || row.keyword}${company ? ' · ' + company.name : ''}${row.active ? '' : ' · disattiva'}`));
        if (kind === 'keyword') item.append(button('Modifica', () => { document.getElementById('labelKeyword').value = row.keyword; select.value = row.company_id || ''; document.getElementById('labelKeyword').focus(); }));
        item.append(button(row.active ? 'Disattiva' : 'Riattiva', () => action(async () => {
          await api(`/api/catalog/${kind}/${row.id}`, 'PATCH', { active: !row.active }); await refreshCatalog();
        }))); target.append(item);
      });
    }
  }
  for (const kind of ['company', 'keyword']) {
    el(kind + '-form').addEventListener('submit', event => {
      event.preventDefault(); const form = event.target;
      action(async () => {
        const data = { kind, value: form.elements.namedItem('value').value };
        if (kind === 'keyword') data.company_id = form.elements.namedItem('company_id').value ? Number(form.elements.namedItem('company_id').value) : null;
        await api('/api/catalog', 'POST', data); form.reset(); await refreshCatalog(); setStatus('Catalogo aggiornato. Le voci già in lista mantengono il layout salvato.');
      });
    });
  }
  window.addEventListener('beforeunload', event => { if (dirty || busy) { event.preventDefault(); event.returnValue = ''; } });
  Promise.all([refreshQueue(), refreshCatalog()]).catch(error => { setStatus(error.message + ' Verifica che la migrazione etichette sia applicata.', true); });
})();
