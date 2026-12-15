document.addEventListener('DOMContentLoaded', () => {
  const page = document.querySelector('.cocktail-page');
  if (!page) return;
  const recipes = JSON.parse(document.getElementById('cocktail-data').textContent);
  const $ = id => document.getElementById(`cocktail-${id}`);
  const select = $('select'), result = $('result'), error = $('error'), form = $('form');
  let generation = 0, controller;
  let searchGeneration = 0, searchController, searchTimer, downloading = false;
  const searchCache = new Map();
  let photoGeneration = 0, photoController;
  const photoCache = new Map();
  const safePhoto = value => typeof value === 'string' && /^https:\/\/www\.thecocktaildb\.com\/images\/media\/drink\/[A-Za-z0-9_-]+\.(?:jpg|jpeg|png)(?:\/(?:small|medium|large))?$/.test(value);
  function clearPhoto() {
    photoGeneration++; photoController?.abort();
    $('photo').onload = $('photo').onerror = null;
    $('photo').removeAttribute('src'); $('photo').alt = '';
    $('photo-figure').hidden = true; $('photo-status').textContent = '';
  }
  async function loadPhoto(recipe) {
    clearPhoto();
    const ticket = photoGeneration;
    function display(url) {
      if (ticket !== photoGeneration) return;
      if (!safePhoto(url)) { $('photo-status').textContent = 'Foto non disponibile.'; return; }
      const img = $('photo');
      img.alt = `Foto indicativa del cocktail ${recipe.name}`;
      img.onload = () => {
        if (ticket !== photoGeneration) return;
        $('photo-figure').hidden = false; $('photo-status').textContent = '';
      };
      img.onerror = () => {
        if (ticket !== photoGeneration) return;
        $('photo-figure').hidden = true; $('photo-status').textContent = 'Foto non disponibile.';
      };
      img.src = url;
    }
    if (safePhoto(recipe.image_url)) { display(recipe.image_url); return; }
    if (photoCache.has(recipe.id)) { display(photoCache.get(recipe.id)); return; }
    if (!page.dataset.photoUrl) return;
    $('photo-status').textContent = 'Caricamento foto…';
    photoController = new AbortController();
    try {
      const data = await jsonResponse(await fetch(`${page.dataset.photoUrl}?${new URLSearchParams({recipe_id:recipe.id})}`, {cache:'no-store', credentials:'same-origin', signal:photoController.signal}));
      if (ticket !== photoGeneration) return;
      photoCache.set(recipe.id, data.image_url); display(data.image_url);
    } catch (failure) {
      if (ticket === photoGeneration && failure.name !== 'AbortError') $('photo-status').textContent = 'Foto temporaneamente non disponibile. La ricetta e i calcoli restano utilizzabili.';
    }
  }
  const escape = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const format = value => Number(value).toLocaleString('it-IT', {maximumFractionDigits: 6});
  const quantity = (value, unit) => value === null ? 'Da quantificare' : `${format(value)} ${unit}${unit === 'ml' && Number(value) >= 1000 ? ` (${format(Number(value) / 1000)} l)` : ''}`;
  const current = () => recipes.find(r => r.id === select.value);
  function invalidate() {
    generation++;
    controller?.abort();
    result.hidden = true;
    error.hidden = true;
    form.querySelector('[type=submit]').disabled = false;
  }
  function renderRecipe() {
    invalidate();
    const recipe = current();
    loadPhoto(recipe);
    $('name').textContent = recipe.name;
    $('method').textContent = recipe.method;
    $('notes').textContent = recipe.notes || '';
    $('source').href = recipe.source;
    $('source').textContent = `Fonte della ricetta: ${recipe.source_label || 'IBA'}`;
    $('ingredients').innerHTML = recipe.ingredients.map(item => {
      const units = item.unit === 'ml' ? ['ml', 'cl', 'l'] : item.unit === 'g' ? ['g', 'kg'] : ['pz'];
      const id = escape(item.id);
      return `<div class="cocktail-ingredient" data-ingredient="${id}"><strong>${escape(item.name)}${item.source_measure ? `<small>Dose originale: ${escape(item.source_measure)}</small>` : ''}</strong>
        <label>Dose per cocktail${item.amount === null ? `<input class="form-control" data-dose type="text" inputmode="decimal" placeholder="Dose da indicare" aria-label="Dose per cocktail: ${escape(item.name)}"><select class="form-select" data-dose-unit aria-label="Unità dose manuale: ${escape(item.name)}">${['ml','g','pz'].map(u => `<option ${u === item.unit ? 'selected' : ''}>${u}</option>`).join('')}</select>` : `<span>${quantity(item.amount, item.unit)}</span>`}</label>
        <label>Disponibile<input class="form-control" data-stock type="text" inputmode="decimal" placeholder="Non indicata" aria-label="Disponibilità: ${escape(item.name)}" ${item.amount === null ? 'disabled' : ''}></label>
        <label>Unità<select class="form-select" data-unit aria-label="Unità: ${escape(item.name)}">${units.map(unit => `<option>${unit}</option>`).join('')}</select></label></div>`;
    }).join('');
  }
  function cancelOnline() {
    searchGeneration++; clearTimeout(searchTimer); searchController?.abort();
    $('online-results').replaceChildren(); $('online-status').textContent = '';
  }
  async function jsonResponse(response) {
    if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sessione scaduta o risposta non valida. Ricarica la pagina.');
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Operazione non riuscita. Riprova.');
    return data;
  }
  function showOnline(results) {
    $('online-status').textContent = results.length ? 'Scegli una ricetta per scaricarla e aggiungerla all’archivio.' : 'Nessun cocktail trovato online. Prova un altro nome, anche in inglese.';
    $('online-results').innerHTML = results.map(r => `<button type="button" class="btn cocktail-primary" data-download="${escape(r.provider_id)}">Scarica ${escape(r.name)}</button>`).join('');
  }
  async function searchOnline() {
    const query = $('search').value.trim();
    cancelOnline();
    if (query.length < 2) { $('online-status').textContent = 'Scrivi almeno 2 caratteri per cercare online.'; return; }
    const ticket = searchGeneration;
    if (searchCache.has(query.toLowerCase())) { showOnline(searchCache.get(query.toLowerCase())); return; }
    searchController = new AbortController();
    $('online-status').textContent = 'Ricerca su TheCocktailDB in corso…';
    try {
      const data = await jsonResponse(await fetch(`${page.dataset.onlineUrl}?${new URLSearchParams({q:query})}`, {cache:'no-store', credentials:'same-origin', signal:searchController.signal}));
      if (ticket !== searchGeneration) return;
      if (searchCache.size >= 20) searchCache.clear();
      searchCache.set(query.toLowerCase(), data.results);
      showOnline(data.results);
    } catch (failure) {
      if (ticket === searchGeneration && failure.name !== 'AbortError') $('online-status').textContent = `${failure.message} Usa “Cerca anche online” per riprovare.`;
    }
  }
  $('online-button').addEventListener('click', searchOnline);
  $('online-results').addEventListener('click', async event => {
    const button = event.target.closest('[data-download]');
    if (!button || downloading) return;
    downloading = true;
    $('search').disabled = select.disabled = $('online-button').disabled = true;
    $('online-results').querySelectorAll('button').forEach(b => { b.disabled = true; });
    $('online-status').textContent = 'Scaricamento e salvataggio della ricetta…';
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
      const data = await jsonResponse(await fetch(page.dataset.downloadUrl, {method:'POST', credentials:'same-origin', cache:'no-store',
        headers:{'Content-Type':'application/json','X-CSRFToken':csrf || '', 'X-Requested-With':'XMLHttpRequest'}, body:JSON.stringify({provider_id:button.dataset.download})}));
      if (!recipes.some(r => r.id === data.recipe.id)) recipes.push(data.recipe);
      $('search').value = '';
      select.innerHTML = recipes.map(r => `<option value="${escape(r.id)}">${escape(r.name)}</option>`).join('');
      select.value = data.recipe.id;
      cancelOnline(); renderRecipe();
      $('online-status').textContent = 'Ricetta disponibile nell’archivio. Puoi usarla anche alle prossime aperture.';
    } catch (failure) {
      $('online-status').textContent = `${failure.message} Puoi riprovare a scaricare la ricetta.`;
    } finally {
      downloading = false;
      $('search').disabled = select.disabled = $('online-button').disabled = false;
      $('online-results').querySelectorAll('button').forEach(b => { b.disabled = false; });
    }
  });
  $('search').addEventListener('input', () => {
    cancelOnline();
    const query = $('search').value.trim().toLocaleLowerCase('it');
    const matched = recipes.filter(r => r.name.toLocaleLowerCase('it').includes(query));
    select.innerHTML = matched.map(r => `<option value="${escape(r.id)}">${escape(r.name)}</option>`).join('');
    if (matched.length) renderRecipe();
    else {
      invalidate(); select.innerHTML = '<option value="">Nessun cocktail trovato</option>';
      clearPhoto();
      $('name').textContent = 'Nessun cocktail trovato'; $('method').textContent = '';
      $('notes').textContent = '';
      $('ingredients').replaceChildren(); $('source').removeAttribute('href');
      $('source').textContent = '';
      if (query.length >= 2) searchTimer = setTimeout(searchOnline, 500);
    }
  });
  select.addEventListener('change', () => { cancelOnline(); renderRecipe(); });
  form.addEventListener('input', event => {
    invalidate();
    if (event.target.matches('[data-dose]')) {
      const stock = event.target.closest('[data-ingredient]').querySelector('[data-stock]');
      stock.disabled = !event.target.value.trim();
      if (stock.disabled) stock.value = '';
    }
    if (event.target.matches('[data-dose-unit]')) {
      const row = event.target.closest('[data-ingredient]'), unit = event.target.value;
      row.querySelector('[data-unit]').innerHTML = (unit === 'ml' ? ['ml','cl','l'] : unit === 'g' ? ['g','kg'] : ['pz']).map(u => `<option>${u}</option>`).join('');
      row.querySelector('[data-stock]').value = '';
    }
  });
  $('mode').addEventListener('change', () => {
    invalidate(); $('count-label').hidden = $('mode').value === 'stock';
  });
  form.addEventListener('submit', async event => {
    event.preventDefault(); invalidate();
    if (!current()) { error.textContent = 'Seleziona un cocktail.'; error.hidden = false; return; }
    const ticket = generation;
    controller = new AbortController();
    const ingredients = {};
    page.querySelectorAll('[data-ingredient]').forEach(row => {
      ingredients[row.dataset.ingredient] = {stock: row.querySelector('[data-stock]').value.trim(),
        unit: row.querySelector('[data-unit]').value, dose: row.querySelector('[data-dose]')?.value.trim() || null,
        dose_unit: row.querySelector('[data-dose-unit]')?.value};
    });
    const button = form.querySelector('[type=submit]'); button.disabled = true;
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
      const response = await fetch(page.dataset.calculateUrl, {method:'POST', credentials:'same-origin', cache:'no-store',
        signal:controller.signal, headers:{'Content-Type':'application/json', 'X-CSRFToken':csrf || '', 'X-Requested-With':'XMLHttpRequest'},
        body: JSON.stringify({recipe_id:select.value, mode:$('mode').value, count:$('count').value, ingredients})});
      if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sessione scaduta o risposta non valida. Ricarica la pagina.');
      const data = await response.json();
      if (ticket !== generation) return;
      if (!response.ok) throw new Error(data.error || 'Calcolo non riuscito.');
      const unquantified = data.unquantified.length ? `Da verificare manualmente: ${data.unquantified.join(', ')}.` : 'Tutti gli ingredienti sono dosati.';
      result.innerHTML = `<h2>${escape(data.name)} — ${format(data.count)} cocktail</h2>
        <p>${data.mode === 'stock' ? 'Quantità coperta dagli ingredienti indicati.' : 'Lista della spesa per la quantità richiesta.'} ${data.limiting.length ? `Ingrediente limitante: ${escape(data.limiting.join(', '))}.` : ''}</p>
        <p><strong>${format(data.complete_dosed)} cocktail coperti da tutti gli ingredienti dosati disponibili.</strong> Gli ingredienti con disponibilità vuota sono considerati da acquistare. ${escape(unquantified)}</p>
        <div class="cocktail-table"><table><thead><tr><th>Ingrediente</th><th>Necessario</th><th>Ho</th><th>Da acquistare</th><th>Avanza dopo la preparazione</th></tr></thead><tbody>${data.rows.map(r => `<tr><th scope="row">${escape(r.name)}${r.manual_dose ? ' (dose manuale)' : ''}</th><td>${quantity(r.needed,r.unit)}</td><td>${r.available === null ? 'Non indicato' : quantity(r.available,r.unit)}</td><td>${quantity(r.missing,r.unit)}</td><td>${r.remaining === null ? '—' : quantity(r.remaining,r.unit)}</td></tr>`).join('')}</tbody></table></div>
        <p>Quantità teoriche senza scarti. Verifica gli ingredienti q.b. prima di preparare o acquistare.</p><button class="btn cocktail-primary" type="button" data-print>Stampa / Salva PDF</button>`;
      result.hidden = false;
      result.querySelector('[data-print]').addEventListener('click', () => window.print());
      result.scrollIntoView({block:'nearest', behavior:'smooth'});
    } catch (failure) {
      if (ticket === generation && failure.name !== 'AbortError') { error.textContent = failure.message; error.hidden = false; }
    } finally { if (ticket === generation) button.disabled = false; }
  });
  window.addEventListener('pagehide', () => { controller?.abort(); cancelOnline(); clearPhoto(); });
  renderRecipe();
});
