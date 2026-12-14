(() => {
  const root = document.querySelector('[data-quick-prices]');
  if (!root) return;
  const find = name => root.querySelector(`[data-price-${name}]`);
  const input = document.getElementById('quick-price-query');
  const results = find('results'), status = find('status');
  const previous = find('prev'), next = find('next'), retry = find('retry');
  let generation = 0, controller, timer, page = 1;
  function invalidate() {
    clearTimeout(timer);
    generation += 1;
    if (controller) controller.abort();
    results.replaceChildren();
    results.setAttribute('aria-busy', 'false');
    previous.hidden = next.hidden = retry.hidden = true;
    find('page').textContent = '';
    find('label').textContent = '';
  }
  function text(tag, value, className) {
    const node = document.createElement(tag);
    node.textContent = value;
    if (className) node.className = className;
    return node;
  }
  const labelFields = ['riga_1', 'riga_2', 'riga_3', 'riga_4', 'prezzo'];
  const labelModal = document.getElementById('quickLabelModal');
  const labelForm = document.getElementById('quick-label-form');
  const labelSubmit = document.querySelector('[data-quick-label-submit]');
  let labelModalInstance, showLabel, labelGeneration = 0, selectedLabelArticle, labelRevision = 0, labelReady = false, labelSubmitting = false;
  let labelNeedsReload = false;
  if (labelModal && labelForm && typeof window.bootstrap !== 'undefined') {
    document.body.append(labelModal);
    labelModalInstance = window.bootstrap.Modal.getOrCreateInstance(labelModal);
    const labelStatus = labelModal.querySelector('[data-quick-label-status]');
    const setLabelStatus = (message, error = false) => {
      labelStatus.textContent = message;
      labelStatus.setAttribute('data-state', error ? 'error' : 'info');
      labelStatus.setAttribute('role', error ? 'alert' : 'status');
      if (error) labelStatus.scrollIntoView?.({ block: 'nearest' });
    };
    const renderLabelPreview = () => {
      const layout = labelForm.elements.namedItem('layout').value;
      const preview = labelModal.querySelector('[data-quick-label-preview]');
      preview.className = `label-preview label-preview--${layout === 'catalogo' ? 'catalogo' : 'normale'}`;
      preview.replaceChildren();
      const artwork = text('div', '', 'label-preview-artwork');
      labelFields.slice(0, 4).forEach((key, index) => {
        const value = labelForm.elements.namedItem(key).value || '\u00a0';
        const line = text('div', index === 3 ? '' : value, `label-preview-line label-preview-line--${index + 1}`);
        if (index === 3) line.append(text('span', value, 'label-preview-size-text'));
        artwork.append(line);
      });
      const price = labelForm.elements.namedItem('prezzo').value.trim();
      const amount = Number(price.includes(',') ? price.replaceAll('.', '').replace(',', '.') : price);
      const formatted = price && Number.isFinite(amount)
        ? `€ ${new Intl.NumberFormat('it-IT', { useGrouping: "always", minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(amount)}`
        : 'Prezzo da inserire';
      artwork.append(text('strong', formatted, 'label-preview-price'));
      preview.append(artwork);
    };
    showLabel = async product => {
      const own = ++labelGeneration;
      selectedLabelArticle = product;
      labelNeedsReload = false;
      labelReady = false;
      labelSubmit.disabled = true;
      labelSubmit.textContent = 'Caricamento…';
      labelModal.querySelector('[data-quick-label-article]').textContent = `${product.code} · ${product.name}`;
      setLabelStatus('Caricamento scheda etichetta…');
      labelModalInstance.show();
      try {
        const url = root.dataset.labelUrl.replace('__CODE__', encodeURIComponent(product.code));
        const response = await fetch(url, { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
        const data = await response.json().catch(() => ({}));
        if (response.redirected || !response.ok) throw new Error(data.error || 'Scheda etichetta non disponibile.');
        if (own !== labelGeneration) return;
        labelFields.forEach(key => { labelForm.elements.namedItem(key).value = data.label?.[key] ?? ''; });
        labelForm.elements.namedItem('copies').value = '1';
        labelForm.elements.namedItem('layout').value = data.layout === 'catalogo' ? 'catalogo' : 'normale';
        labelRevision = data.revision;
        labelReady = true;
        labelModal.querySelector('[data-quick-label-status]').textContent = data.has_saved_label
          ? 'Scheda esistente caricata: modifica i campi necessari e stampa.'
          : `Nuova scheda: compila i campi. Modello proposto: ${data.layout === 'catalogo' ? 'Catalogo' : 'Standard'}${data.matches.length ? ` · ${data.matches.join(', ')}` : ''}.`;
        renderLabelPreview();
        if (labelModal.classList.contains('show')) { labelSubmit.disabled = false; labelSubmit.textContent = 'Stampa'; }
      } catch (error) {
        if (own !== labelGeneration) return;
        setLabelStatus(error.message, true);
        labelNeedsReload = true;
        labelSubmit.disabled = false;
        labelSubmit.textContent = 'Ricarica scheda';
      }
    };
    labelForm.addEventListener('input', renderLabelPreview);
    labelForm.elements.namedItem('layout').addEventListener('change', renderLabelPreview);
    labelModal.addEventListener('shown.bs.modal', () => {
      labelForm.onsubmit = async event => {
        event.preventDefault();
        if (selectedLabelArticle && labelNeedsReload && !labelSubmit.disabled) {
          await showLabel(selectedLabelArticle);
          return;
        }
        if (!selectedLabelArticle || !labelReady || labelSubmit.disabled) return;
        const own = labelGeneration;
        labelSubmitting = true;
        labelSubmit.disabled = true;
        labelSubmit.textContent = 'Invio in corso…';
        setLabelStatus('Salvo la scheda e invio alla stampante…');
        const body = Object.fromEntries(labelFields.map(key => [key, labelForm.elements.namedItem(key).value]));
        if (body.prezzo.includes(',')) body.prezzo = body.prezzo.replaceAll('.', '').replace(',', '.');
        body.copies = labelForm.elements.namedItem('copies').value;
        body.layout = labelForm.elements.namedItem('layout').value;
        body.revision = labelRevision;
        try {
          const url = root.dataset.labelUrl.replace('__CODE__', encodeURIComponent(selectedLabelArticle.code));
          const response = await fetch(url, { method: 'POST', credentials: 'same-origin', cache: 'no-store',
            headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
          const data = await response.json().catch(() => ({}));
          if (own !== labelGeneration) return;
          if (!response.ok) {
            labelSubmitting = false;
            setLabelStatus(data.error || 'Stampa non riuscita.', true);
            if (data.saved || response.status === 409) {
              labelNeedsReload = true;
              labelSubmit.disabled = false;
              labelSubmit.textContent = 'Ricarica scheda';
              return;
            }
            labelSubmit.disabled = false; labelSubmit.textContent = 'Stampa'; return;
          }
          labelSubmitting = false;
          labelRevision = data.revision;
          setLabelStatus(`Etichetta inviata alla stampante${data.job ? ` · ${data.job}` : ''}.`);
          labelSubmit.textContent = 'Inviata';
        } catch (error) {
          labelSubmitting = false;
          if (own !== labelGeneration) return;
          setLabelStatus(`Esito della stampa non verificato: ${error.message}. Controlla la stampante prima di riprovare.`, true);
          labelNeedsReload = true;
          labelSubmit.disabled = false;
          labelSubmit.textContent = 'Ricarica scheda';
        }
      };
      labelSubmit.disabled = !labelReady && !labelNeedsReload;
      if (labelNeedsReload) labelSubmit.textContent = 'Ricarica scheda';
      else if (labelReady) labelSubmit.textContent = 'Stampa';
    });
    labelModal.addEventListener('hidden.bs.modal', () => {
      labelGeneration++;
      selectedLabelArticle = null;
      labelReady = false;
      labelNeedsReload = false;
      labelForm.onsubmit = null;
      labelForm.reset();
      labelSubmit.disabled = true;
      labelSubmit.textContent = 'Stampa';
      setLabelStatus('');
      labelModal.querySelector('[data-quick-label-preview]').replaceChildren();
    });
    labelModal.addEventListener('hide.bs.modal', event => {
      if (labelSubmitting) event.preventDefault();
    });
  }
  async function search(target = 1) {
    invalidate(); page = target;
    const query = input.value.trim();
    if (!query) { status.textContent = 'Scrivi per cercare nel catalogo.'; return; }
    const ownGeneration = generation;
    controller = new AbortController();
    status.textContent = 'Ricerca in corso…';
    results.setAttribute('aria-busy', 'true');
    try {
      const params = new URLSearchParams({ q: query, page: String(page) });
      const response = await fetch(`${root.dataset.url}?${params}`, {
        credentials: 'same-origin', cache: 'no-store', signal: controller.signal,
        headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      });
      if (response.redirected || response.status === 401 || response.status === 403) throw new Error('Sessione scaduta o accesso non consentito. Accedi nuovamente all’app.');
      if (!response.ok) throw new Error('Ricerca non disponibile. Riprova.');
      const data = await response.json();
      if (ownGeneration !== generation) return;
      find('label').textContent = data.price_label;
      data.products.forEach(product => {
        const row = text('article', '', 'quick-prices__row');
        const info = text('div', '', 'quick-prices__info');
        info.append(text('div', product.name, 'quick-prices__name'), text('div', product.detail, 'quick-prices__detail'), text('div', `Cod. ${product.code}`, 'quick-prices__code'));
        const price = text('div', '', 'quick-prices__price');
        price.append(text('strong', product.price ?? 'Non disponibile'));
        price.append(text('small', data.price_label));
        if (product.vat_price !== null) price.append(text('small', `${product.vat_price} IVA compresa`));
        row.append(info, price);
        if (labelModalInstance) {
          const actions = text('div', '', 'quick-prices__actions');
          const print = text('button', 'Stampa Etichetta', 'btn btn-outline-secondary');
          print.type = 'button';
          print.addEventListener('click', () => showLabel(product));
          actions.append(print); row.append(actions);
        }
        results.append(row);
      });
      status.textContent = data.products.length ? `${data.barcode_search ? 'Barcode riconosciuto: scegli l’annata / prodotto dai risultati. ' : ''}${data.products.length} risultati${data.has_more ? ' · altri disponibili' : ''}` : 'Nessun prodotto trovato.';
      previous.hidden = page <= 1; next.hidden = !data.has_more;
      find('page').textContent = page > 1 || data.has_more ? `Pagina ${page}` : '';
    } catch (error) {
      if (ownGeneration !== generation || error.name === 'AbortError') return;
      status.textContent = error.message || 'Connessione non disponibile. Riprova.';
      retry.hidden = false;
    } finally { if (ownGeneration === generation) results.setAttribute('aria-busy', 'false'); }
  }
  input.addEventListener('input', () => {
    invalidate(); page = 1;
    status.textContent = input.value.trim() ? 'Ricerca in corso…' : 'Scrivi per cercare nel catalogo.';
    if (input.value.trim()) timer = setTimeout(() => search(), 220);
  });
  find('form').addEventListener('submit', event => { event.preventDefault(); search(); });
  find('clear').addEventListener('click', () => { input.value = ''; search(); input.focus(); });
  previous.addEventListener('click', () => search(page - 1));
  next.addEventListener('click', () => search(page + 1));
  retry.addEventListener('click', () => search(page));
  if (typeof window.initScanner === 'function' && typeof window.ZXing !== 'undefined') {
    window.initScanner('quick-price-scan', 'quick-price-query');
  } else {
    document.getElementById('quick-price-scan').disabled = true;
    document.getElementById('quick-price-scan').title = 'Scanner non disponibile: digita il barcode o usa il lettore.';
  }
  const cleanup = () => { invalidate(); status.textContent = 'Premi Invio per ripetere la ricerca.'; if (typeof stopScanner === 'function') stopScanner(); const modal = document.getElementById('scanner-modal'); if (modal) modal.style.display = 'none'; };
  window.addEventListener('pagehide', cleanup);
  document.addEventListener('visibilitychange', () => { if (document.hidden) cleanup(); });
})();
