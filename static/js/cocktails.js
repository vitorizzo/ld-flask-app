document.addEventListener('DOMContentLoaded', () => {
  const page = document.querySelector('.cocktail-page');
  if (!page) return;
  const recipes = JSON.parse(document.getElementById('cocktail-data').textContent);
  const $ = id => document.getElementById(`cocktail-${id}`);
  const select = $('select'), result = $('result'), error = $('error'), form = $('form');
  let generation = 0, controller;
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
    $('name').textContent = recipe.name;
    $('method').textContent = recipe.method;
    $('source').href = recipe.source;
    $('ingredients').innerHTML = recipe.ingredients.map(item => {
      const units = item.unit === 'ml' ? ['ml', 'cl', 'l'] : item.unit === 'g' ? ['g', 'kg'] : ['pz'];
      const id = escape(item.id);
      return `<div class="cocktail-ingredient" data-ingredient="${id}"><strong>${escape(item.name)}</strong>
        <label>Dose per cocktail${item.amount === null ? `<input class="form-control" data-dose type="text" inputmode="decimal" placeholder="q.b. — dose in ${item.unit}" aria-label="Dose per cocktail: ${escape(item.name)}">` : `<span>${quantity(item.amount, item.unit)}</span>`}</label>
        <label>Disponibile<input class="form-control" data-stock type="text" inputmode="decimal" placeholder="Non indicata" aria-label="Disponibilità: ${escape(item.name)}" ${item.amount === null ? 'disabled' : ''}></label>
        <label>Unità<select class="form-select" data-unit aria-label="Unità: ${escape(item.name)}">${units.map(unit => `<option>${unit}</option>`).join('')}</select></label></div>`;
    }).join('');
  }
  $('search').addEventListener('input', () => {
    const query = $('search').value.trim().toLocaleLowerCase('it');
    const matched = recipes.filter(r => r.name.toLocaleLowerCase('it').includes(query));
    select.innerHTML = matched.map(r => `<option value="${escape(r.id)}">${escape(r.name)}</option>`).join('');
    if (matched.length) renderRecipe();
    else {
      invalidate(); select.innerHTML = '<option value="">Nessun cocktail trovato</option>';
      $('name').textContent = 'Nessun cocktail trovato'; $('method').textContent = '';
      $('ingredients').replaceChildren(); $('source').removeAttribute('href');
    }
  });
  select.addEventListener('change', renderRecipe);
  form.addEventListener('input', event => {
    invalidate();
    if (event.target.matches('[data-dose]')) {
      const stock = event.target.closest('[data-ingredient]').querySelector('[data-stock]');
      stock.disabled = !event.target.value.trim();
      if (stock.disabled) stock.value = '';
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
        unit: row.querySelector('[data-unit]').value, dose: row.querySelector('[data-dose]')?.value.trim() || null};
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
  window.addEventListener('pagehide', () => controller?.abort());
  renderRecipe();
});
