(() => {
  const root = document.querySelector('[data-quick-prices]');
  if (!root) return;
  const find = name => root.querySelector(`[data-price-${name}]`);
  const input = document.getElementById('quick-price-query');
  const results = find('results'), status = find('status');
  const previous = find('prev'), next = find('next'), retry = find('retry');
  const listToggle = root.querySelector('[data-list-toggle]'), listOptions = root.querySelector('[data-list-options]');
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
  if (listToggle && listOptions) {
    listToggle.addEventListener('click', () => {
      const open = listOptions.hidden;
      listOptions.hidden = !open;
      listToggle.setAttribute('aria-expanded', String(open));
    });
    listOptions.addEventListener('click', async event => {
      const option = event.target.closest('[data-list-value]');
      if (!option) return;
      listOptions.hidden = true;
      listToggle.setAttribute('aria-expanded', 'false');
      listOptions.querySelectorAll('button').forEach(button => { button.disabled = true; });
      try {
        const response = await fetch(root.dataset.listUrl, {
          method: 'POST', credentials: 'same-origin', cache: 'no-store',
          headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
          body: JSON.stringify({ price_list: option.dataset.listValue }),
        });
        const data = await response.json();
        if (!response.ok || data.ok === false) throw new Error(data.error || 'Non è stato possibile cambiare listino.');
        find('list').textContent = data.price_list_label;
        find('label').textContent = '';
        if (input.value.trim()) await search(1);
      } catch (error) {
        status.textContent = error.message || 'Non è stato possibile cambiare listino.';
      } finally { listOptions.querySelectorAll('button').forEach(button => { button.disabled = false; }); }
    });
    document.addEventListener('click', event => {
      if (!event.target.closest('[data-list-indicator]')) {
        listOptions.hidden = true;
        listToggle.setAttribute('aria-expanded', 'false');
      }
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
      find('list').textContent = data.price_list_label || find('list').textContent;
      data.products.forEach(product => {
        const row = text('article', '', 'quick-prices__row');
        const info = text('div', '', 'quick-prices__info');
        info.append(text('div', product.name, 'quick-prices__name'), text('div', product.detail, 'quick-prices__detail'), text('div', `Cod. ${product.code}`, 'quick-prices__code'));
        const price = text('div', '', 'quick-prices__price');
        price.append(text('strong', product.price ?? 'Non disponibile'));
        price.append(text('small', data.price_label));
        if (product.vat_price !== null) price.append(text('small', `${product.vat_price} IVA compresa`));
        row.append(info, price);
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
