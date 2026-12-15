document.addEventListener('DOMContentLoaded', () => {
  const page = document.querySelector('.cocktail-page');
  if (!page) return;
  const recipes = JSON.parse(document.getElementById('cocktail-data').textContent);
  const $ = id => document.getElementById(`cocktail-${id}`);
  const select = $('select'), result = $('result'), error = $('error'), form = $('form');
  let generation = 0, controller;
  let searchGeneration = 0, searchController, searchTimer, downloading = false;
  const searchCache = new Map();
  let planner=null, activePreview=null, recipeBusy=false;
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
  const current = () => select.value==='__preview__' ? activePreview : recipes.find(r => r.id === select.value);
  const option = r => `<option value="${escape(r.id)}">${escape(r.name)} · ${escape(r.source_label||'IBA')}${r.provider_id?' #'+escape(r.provider_id):''}</option>`;
  function catalogueControls(busy) {
    $('search').disabled=select.disabled=$('online-button').disabled=busy;
    $('save-recipe').disabled=busy;
    $('delete-recipe').disabled=busy || !current() || !!current()?.preview_token;
  }
  function invalidate() {
    generation++;
    controller?.abort();
    result.hidden = true;
    error.hidden = true;
    form.querySelector('[type=submit]').disabled = false;
  }
  function renderRecipe() {
    planner?.capture(); planner?.cancelSearch();
    invalidate();
    const raw=current();
    $('save-recipe').hidden=!raw?.preview_token;
    $('delete-recipe').disabled=!raw || !!raw.preview_token;
    $('archive-state').textContent=raw?.preview_token?'Anteprima online: non salvata nel ricettario.':raw?'Ricetta nel ricettario interno.':'Nessuna ricetta selezionata.';
    if(!raw) {clearPhoto();$('name').textContent='Seleziona o cerca un cocktail';$('method').textContent='';$('notes').textContent='';$('ingredients').replaceChildren();$('source').textContent='';$('source').removeAttribute('href');return;}
    const recipe = planner ? planner.prepare(raw) : raw;
    loadPhoto(recipe);
    $('name').textContent = recipe.name;
    $('method').textContent = recipe.method;
    $('notes').textContent = recipe.notes || '';
    $('source').href = recipe.source;
    $('source').textContent = `Fonte della ricetta: ${recipe.source_label || 'IBA'}`;
    $('ingredients').innerHTML = recipe.ingredients.map(item => {
      const units = item.unit === 'ml' ? ['ml', 'cl', 'l'] : item.unit === 'g' ? ['g', 'kg'] : ['pz'];
      const id = escape(item.id);
      const saved=planner?.entry(item.id)||{}, dose=saved.dose || item.amount || '', doseUnit=saved.dose_unit||item.unit;
      const stockUnits=doseUnit==='ml'?['ml','cl','l']:doseUnit==='g'?['g','kg']:['pz'];
      return `<div class="cocktail-ingredient" data-ingredient="${id}"><strong>${escape(item.name)}${item.source_measure ? `<small>Dose originale: ${escape(item.source_measure)}</small>` : ''}</strong>
        <label>Dose per cocktail<input class="form-control" data-dose type="text" inputmode="decimal" value="${escape(dose)}" placeholder="Dose da indicare" aria-label="Dose per cocktail: ${escape(item.name)}"><select class="form-select" data-dose-unit aria-label="Unità dose: ${escape(item.name)}">${['ml','g','pz'].map(u => `<option ${u === doseUnit ? 'selected' : ''}>${u}</option>`).join('')}</select><small>Riferimento ${item.default_dose?'valore base':'ricetta'}: ${quantity(item.amount,item.unit)}</small></label>
        <label>Disponibile<input class="form-control" data-stock type="text" inputmode="decimal" value="${escape(saved.stock||'')}" placeholder="Non indicata" aria-label="Disponibilità: ${escape(item.name)}" ${dose===''?'disabled':''}></label>
        <label>Unità<select class="form-select" data-unit aria-label="Unità: ${escape(item.name)}">${stockUnits.map(unit => `<option ${unit===(saved.unit||doseUnit)?'selected':''}>${unit}</option>`).join('')}</select></label>${planner?.markup(item)||''}</div>`;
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
    $('online-status').textContent = results.length ? 'Apri l’anteprima: potrai provarla e scegliere se salvarla nel ricettario.' : 'Nessun cocktail trovato online. Prova un altro nome, anche in inglese.';
    $('online-results').innerHTML = results.map(r => `<button type="button" class="btn cocktail-primary" data-download="${escape(r.provider_id)}">Anteprima ${escape(r.name)}</button>`).join('');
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
    if (!button || downloading || recipeBusy) return;
    downloading = true;
    catalogueControls(true);
    $('online-results').querySelectorAll('button').forEach(b => { b.disabled = true; });
    $('online-status').textContent = 'Caricamento anteprima senza salvataggio…';
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
      const previewUrl=(page.dataset.baseUrl||page.dataset.downloadUrl.replace(/\/download$/,''))+'/preview';
      const data = await jsonResponse(await fetch(`${previewUrl}?${new URLSearchParams({provider_id:button.dataset.download})}`, {credentials:'same-origin',cache:'no-store'}));
      activePreview={...data.recipe,preview_token:data.preview_token};
      $('search').value = '';select.innerHTML=recipes.map(option).join('')+'<option value="__preview__">Anteprima online</option>';select.value='__preview__';
      cancelOnline(); renderRecipe();
      $('online-status').textContent = 'Anteprima pronta. Usa “Salva nel ricettario” solo se vuoi conservarla.';
    } catch (failure) {
      $('online-status').textContent = `${failure.message} Puoi riprovare a scaricare la ricetta.`;
    } finally {
      downloading = false;
      catalogueControls(false);
      $('online-results').querySelectorAll('button').forEach(b => { b.disabled = false; });
    }
  });
  $('save-recipe').addEventListener('click',async()=>{
    if(recipeBusy || downloading || !current()?.preview_token)return;
    const r=current();recipeBusy=true;catalogueControls(true);
    try{
      const data=await jsonResponse(await fetch(page.dataset.downloadUrl,{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({provider_id:r.provider_id,preview_token:r.preview_token})}));
      if(!recipes.some(item=>item.id===data.recipe.id))recipes.push(data.recipe);
      activePreview=null;select.innerHTML=recipes.map(option).join('');select.value=data.recipe.id;renderRecipe();$('online-status').textContent='Ricetta salvata nel ricettario interno.';
    }catch(error){$('online-status').textContent=error.message;}finally{recipeBusy=false;catalogueControls(false);}
  });
  $('delete-recipe').addEventListener('click',async()=>{
    const r=current();if(recipeBusy||downloading||!r||r.preview_token||!window.confirm(`Eliminare “${r.name}” dal ricettario interno e rimuoverne gli abbinamenti salvati?`))return;
    recipeBusy=true;catalogueControls(true);
    try{
      const base=page.dataset.baseUrl||page.dataset.downloadUrl.replace(/\/download$/,'');
      const data=await jsonResponse(await fetch(`${base}/recipes/${encodeURIComponent(r.id)}`,{method:'DELETE',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'}}));
      recipes.splice(0,recipes.length,...data.recipes);activePreview=null;$('search').value='';select.innerHTML=recipes.map(option).join('');select.value=recipes[0]?.id||'';renderRecipe();$('online-status').textContent='Ricetta eliminata dal ricettario.';
    }catch(error){$('online-status').textContent=error.message;}finally{recipeBusy=false;catalogueControls(false);}
  });
  $('search').addEventListener('input', () => {
    cancelOnline();
    const query = $('search').value.trim().toLocaleLowerCase('it');
    const matched = recipes.filter(r => r.name.toLocaleLowerCase('it').includes(query));
    select.innerHTML = matched.map(option).join('');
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
      row.querySelectorAll('.cocktail-product').forEach(product=>{
        product.querySelector('[data-package-unit]').innerHTML=(unit==='ml'?['ml','cl','l']:unit==='g'?['g','kg']:['pz']).map(u=>`<option>${u}</option>`).join('');product.querySelector('[data-package]').value='';
      });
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
    const ingredients = collectIngredients();
    const button = form.querySelector('[type=submit]'); button.disabled = true;
    try {
      const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
      const response = await fetch(page.dataset.calculateUrl, {method:'POST', credentials:'same-origin', cache:'no-store',
        signal:controller.signal, headers:{'Content-Type':'application/json', 'X-CSRFToken':csrf || '', 'X-Requested-With':'XMLHttpRequest'},
        body: JSON.stringify({recipe_id:current().id, preview_token:current().preview_token, mode:$('mode').value, count:$('count').value, ingredients})});
      if (!response.headers.get('content-type')?.includes('application/json')) throw new Error('Sessione scaduta o risposta non valida. Ricarica la pagina.');
      const data = await response.json();
      if (ticket !== generation) return;
      if (!response.ok) throw new Error(data.error || 'Calcolo non riuscito.');
      const unquantified = data.unquantified.length ? `Da verificare manualmente: ${data.unquantified.join(', ')}.` : 'Tutti gli ingredienti sono dosati.';
      result.innerHTML = `<h2>${escape(data.name)} — ${format(data.count)} cocktail</h2>
        <p>${data.mode === 'stock' ? 'Quantità coperta dagli ingredienti indicati.' : 'Lista della spesa per la quantità richiesta.'} ${data.limiting.length ? `Ingrediente limitante: ${escape(data.limiting.join(', '))}.` : ''}</p>
        <p><strong>${format(data.complete_dosed)} cocktail coperti da tutti gli ingredienti dosati disponibili.</strong> Gli ingredienti con disponibilità vuota sono considerati da acquistare. ${escape(unquantified)}</p>
        <div class="cocktail-table"><table><thead><tr><th>Ingrediente e prodotti</th><th>Necessario</th><th>Ho</th><th>Da acquistare</th><th>Avanza dopo la preparazione</th></tr></thead><tbody>${data.rows.map(r => `<tr><th scope="row">${escape(r.name)}${r.manual_dose ? ' (dose personalizzata)' : r.default_dose?' (valore base)':''}${r.products?.length?`<small class="cocktail-row-products">${r.products.map(p=>`${escape(p.code)} · ${escape(p.name)} (${escape(p.share)}%)`).join('<br>')}</small>`:''}</th><td>${quantity(r.needed,r.unit)}</td><td>${r.available === null ? 'Non indicato' : quantity(r.available,r.unit)}</td><td>${quantity(r.missing,r.unit)}</td><td>${r.remaining === null ? '—' : quantity(r.remaining,r.unit)}</td></tr>`).join('')}</tbody></table></div>
        ${costMarkup(data)}<p>Quantità teoriche senza scarti. Verifica gli ingredienti q.b. prima di preparare o acquistare.</p><button class="btn cocktail-primary" type="button" data-print>Stampa / Salva PDF</button>`;
      result.hidden = false;
      result.querySelector('[data-print]').addEventListener('click', () => window.print());
      result.scrollIntoView({block:'nearest', behavior:'smooth'});
    } catch (failure) {
      if (ticket === generation && failure.name !== 'AbortError') { error.textContent = failure.message; error.hidden = false; }
    } finally { if (ticket === generation) button.disabled = false; }
  });
  function collectIngredients() {
    const data={};page.querySelectorAll('[data-ingredient]').forEach(row=>{
      data[row.dataset.ingredient]={stock:row.querySelector('[data-stock]').value.trim(),unit:row.querySelector('[data-unit]').value,
        dose:row.querySelector('[data-dose]')?.value.trim()||null,dose_unit:row.querySelector('[data-dose-unit]')?.value,products:planner?.read(row)||[]};
    });return data;
  }
  function costMarkup(data) {
    if(!data.shopping)return '';
    const euro=value=>value===null?'Incompleto':`${Number(value).toLocaleString('it-IT',{minimumFractionDigits:2,maximumFractionDigits:2})} €`;
    return `<h3>Prodotti, confezioni e costi</h3><p>${data.cost_complete?'Stima completa per gli ingredienti elencati.':'Stima incompleta: '+escape(data.cost_issues.join('; '))}</p><p>Costo consumato: <strong>${euro(data.consumption_cost)}</strong> · Costo per cocktail: <strong>${euro(data.cocktail_cost)}</strong> · Spesa confezioni mancanti: <strong>${euro(data.purchase_cost)}</strong></p>${!data.cost_complete?`<p>Subtotali dei dati noti: consumo ${euro(data.known_consumption_cost)}; acquisti ${euro(data.known_purchase_cost)}.</p>`:''}
      <div class="cocktail-table"><table><thead><tr><th>Prodotto</th><th>Necessario</th><th>Mancante</th><th>Contenuto confezione</th><th>Confezioni da comprare</th><th>Importo confezione / fonte</th><th>Spesa</th></tr></thead><tbody>${data.shopping.map(p=>`<tr><th>${escape(p.code)} · ${escape(p.name)}</th><td>${quantity(p.needed,p.unit)}</td><td>${quantity(p.missing,p.unit)}</td><td>${quantity(p.package_amount,p.unit)}</td><td>${p.packages===null?'Da verificare':p.packages}</td><td>${euro(p.package_price)} · ${escape(p.price_source)}</td><td>${euro(p.purchase_cost)}</td></tr>`).join('')}</tbody></table></div><p>I prezzi ERP sono riletti al calcolo. Prezzo 1, Prezzo 3, costo e importi manuali possono avere basi IVA diverse: confrontali sulla stessa base. Nessun acquisto viene eseguito.</p>`;
  }
  if(window.CocktailPlanner)planner=window.CocktailPlanner({page,current,invalidate,rerender:renderRecipe,ingredients:collectIngredients});
  window.addEventListener('pagehide', () => { controller?.abort(); cancelOnline(); clearPhoto(); });
  renderRecipe();
});
