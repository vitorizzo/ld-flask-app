/* Product bindings and base doses; the recipe remains separate from the preparation. */
window.CocktailPlanner = function ({page, current, invalidate, rerender, ingredients}) {
  const $ = id => document.getElementById(`cocktail-${id}`);
  const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const initial = JSON.parse($('planning-data').textContent);
  let settings = initial.defaults, plans = initial.plans || {}, drafts = {}, displayed = null, skipCapture=false;
  const sources = {...initial.sources, manual:'Importo manuale'};
  let basis = Object.hasOwn(initial.sources,'costo') ? 'costo' : Object.keys(initial.sources)[0];
  const rootUrl = page.dataset.baseUrl;
  let requestGeneration=0, productController, timer;
  const status = (message,error=false) => { $('plan-status').textContent=message; $('plan-status').setAttribute('role',error?'alert':'status'); };
  async function api(path,method='GET',body) {
    const response=await fetch(rootUrl+path,{method,cache:'no-store',credentials:'same-origin',headers:{Accept:'application/json','Content-Type':'application/json','X-Requested-With':'XMLHttpRequest'},...(body===undefined?{}:{body:JSON.stringify(body)})});
    const data=await response.json().catch(()=>({}));
    if(response.redirected || !response.ok) throw Error(data.error||'Operazione non disponibile. Ricarica e riprova.');
    return data;
  }
  const canonical=name=>String(name).replace(/\([^)]*\)/g,'').trim().replace(/\s+/g,' ').toLocaleLowerCase('it');
  function prepare(recipe) {
    const r=JSON.parse(JSON.stringify(recipe));
    r.ingredients.forEach(item=>{
      if(item.amount===null) {
        const rule=settings.rules.find(rule=>rule.amount!=='' && rule.names.split(',').some(name=>canonical(name)===canonical(item.name)));
        if(rule) {item.amount=rule.amount;item.unit=rule.unit;item.default_dose=true;}
      }
    });
    const iceRule=settings.rules.find(rule=>rule.amount!=='' && rule.names.split(',').some(n=>canonical(n)==='ghiaccio'));
    const iceNames=['ghiaccio','ice','ice cubes','ghiaccio per shaker',...(iceRule?iceRule.names.split(',').map(canonical):[])];
    if(settings.add_ice && iceRule && !r.ingredients.some(i=>iceNames.includes(canonical(i.name))))r.ingredients.push({id:'default-ice',name:'Ghiaccio',amount:iceRule.amount,unit:iceRule.unit,default_dose:true});
    displayed=r.id;
    return r;
  }
  function capture() { if(skipCapture){skipCapture=false;return;} if(displayed && page.querySelectorAll('[data-ingredient]').length) drafts[displayed]={ingredients:ingredients()}; }
  function entry(id) { return (drafts[displayed] || plans[displayed] || {}).ingredients?.[id] || {}; }
  function productMarkup(product={},share='100',unit='ml') {
    const source=product.price_source||basis||'manual';
    return `<div class="cocktail-product" data-code="${esc(product.code||'')}" data-name="${esc(product.name||'')}">
      <label>Prodotto dell’app<input class="form-control" data-product-query value="${esc(product.code ? `${product.code} · ${product.name||''}` : '')}" placeholder="Cerca Aperol, P31, prosecco, ghiaccio…" autocomplete="off" maxlength="160"></label>
      <div class="cocktail-product-results" data-product-results></div>
      <div class="cocktail-product-fields">
        <label>Quota della dose (%)<input class="form-control" data-share inputmode="decimal" value="${esc(product.share||share)}"></label>
        <label>Contenuto di 1 confezione<input class="form-control" data-package inputmode="decimal" value="${esc(product.package_amount||'')}" placeholder="Es. 700"></label>
        <label>Unità confezione<select class="form-select" data-package-unit>${(unit==='ml'?['ml','cl','l']:unit==='g'?['g','kg']:['pz']).map(u=>`<option ${u===(product.package_unit||unit)?'selected':''}>${u}</option>`).join('')}</select></label>
        <label>Fonte costo/prezzo<select class="form-select" data-price-source>${!Object.hasOwn(sources,source)?'<option value="" selected>Fonte non autorizzata: scegli</option>':''}${Object.entries(sources).map(([key,label])=>`<option value="${key}" ${key===source?'selected':''}>${esc(label)}</option>`).join('')}</select></label>
        <label>Importo manuale per confezione (€)<input class="form-control" data-manual-price inputmode="decimal" value="${esc(product.manual_price||'')}" ${source==='manual'?'':'disabled'}></label>
      </div><button class="btn btn-outline-secondary" type="button" data-remove-product>Rimuovi prodotto</button></div>`;
  }
  function markup(item) {
    const saved=entry(item.id), products=saved.products||[],unit=saved.dose_unit||item.unit;
    return `<div class="cocktail-bindings"><h3>Prodotti per ${esc(item.name)}</h3><div data-products>${products.map(p=>productMarkup(p,'100',unit)).join('')}</div><button type="button" class="btn btn-outline-secondary" data-add-product>Abbina prodotto / sostituzione</button></div>`;
  }
  function read(row) {
    return [...row.querySelectorAll('.cocktail-product')].map(p=>({code:p.dataset.code,name:p.dataset.name||'',share:p.querySelector('[data-share]').value.trim(),package_amount:p.querySelector('[data-package]').value.trim(),package_unit:p.querySelector('[data-package-unit]').value,price_source:p.querySelector('[data-price-source]').value,manual_price:p.querySelector('[data-manual-price]').value.trim()}));
  }
  function cancelSearch() {requestGeneration++;clearTimeout(timer);productController?.abort();}
  async function search(product,term,p=1) {
    cancelSearch(); const ticket=requestGeneration;productController=new AbortController();
    const results=product.querySelector('[data-product-results]');results.textContent='Ricerca…';
    try {
      const requested=product.querySelector('[data-price-source]').value;
      const source=requested==='manual'?(basis||'prezzo3'):requested;
      const response=await fetch(`${rootUrl}/products?${new URLSearchParams({q:term,page:String(p),basis:source})}`,{cache:'no-store',credentials:'same-origin',signal:productController.signal});
      if(response.redirected || response.status===401 || response.status===403)throw Error('Sessione scaduta o accesso non consentito. Ricarica la pagina.');
      const data=await response.json().catch(()=>({}));if(ticket!==requestGeneration)return;
      if(!response.ok)throw Error(data.error||'Ricerca non disponibile.');
      results.replaceChildren();
      data.products.forEach(article=>{
        const button=document.createElement('button');button.type='button';button.className='btn btn-outline-secondary';
        button.textContent=`${article.code} · ${article.name} · ${article.detail} · ${article.price===null?'importo assente':article.price+' € per unità articolo'} (${initial.sources[source]||source})`;
        button.addEventListener('click',()=>{
          product.dataset.code=article.code;product.dataset.name=article.name;
          product.querySelector('[data-product-query]').value=`${article.code} · ${article.name}`;cancelSearch();results.replaceChildren();invalidate();status('Abbinamenti modificati: salva se vuoi riusarli.');
        });results.append(button);
      });
      if(!data.products.length)results.textContent='Nessun prodotto. Prova un altro nome o codice.';
      for(const [label,next] of [['Precedenti',p-1],['Altri prodotti',p+1]])if((next<p&&p>1)||(next>p&&data.has_more)) {
        const button=document.createElement('button');button.type='button';button.className='btn btn-outline-secondary';button.textContent=label;button.addEventListener('click',()=>search(product,term,next));results.append(button);
      }
    }catch(error){if(ticket===requestGeneration&&error.name!=='AbortError')results.textContent=error.message;}
  }
  $('ingredients').addEventListener('click',event=>{
    const add=event.target.closest('[data-add-product]'),remove=event.target.closest('[data-remove-product]');
    if(add){const row=add.closest('[data-ingredient]'),list=row.querySelector('[data-products]');
      if(list.querySelectorAll('.cocktail-product').length>=10){status('Massimo 10 prodotti per ingrediente.',true);return;}
      const unit=row.querySelector('[data-dose-unit]').value;
      list.insertAdjacentHTML('beforeend',productMarkup({},list.children.length?'50':'100',unit));invalidate();
    }
    if(remove){cancelSearch();remove.closest('.cocktail-product').remove();invalidate();}
  });
  $('ingredients').addEventListener('input',event=>{
    const product=event.target.closest('.cocktail-product');
    if(!product)return;
    status('Abbinamenti modificati: salva se vuoi riusarli.');
    if(event.target.matches('[data-product-query]')) {
      product.dataset.code='';cancelSearch();const term=event.target.value.trim();product.querySelector('[data-product-results]').replaceChildren();
      if(term.length>=2)timer=setTimeout(()=>search(product,term),250);
    }
    if(event.target.matches('[data-price-source]')){product.querySelector('[data-manual-price]').disabled=event.target.value!=='manual';cancelSearch();product.querySelector('[data-product-results]').replaceChildren();}
  });
  $('save-plan').addEventListener('click',async()=>{
    const r=current();if(!r || r.preview_token){status('Salva prima la ricetta nel ricettario.',true);return;}
    $('save-plan').disabled=true;
    try{
      const data=await api('/plan','POST',{recipe_id:r.id,ingredients:ingredients(),revision:plans[r.id]?.revision||0});plans[r.id]=data;drafts[r.id]=data;status(`Abbinamenti salvati per ${r.name}.`);
    }catch(error){status(error.message,true);}finally{$('save-plan').disabled=false;}
  });
  const modal=$('settings-modal'),settingsForm=$('settings-form'),settingsButton=$('settings-save');
  let modalInstance,settingsBusy=false;
  function ruleMarkup(rule={names:'',amount:'',unit:'ml'}) {
    return `<div class="cocktail-default-rule"><label>Ingrediente / sinonimi separati da virgola<input class="form-control" data-rule-names value="${esc(rule.names)}" maxlength="400"></label><label>Dose per cocktail (vuota = da verificare)<input class="form-control" data-rule-amount value="${esc(rule.amount)}" inputmode="decimal"></label><label>Unità<select class="form-select" data-rule-unit>${['ml','g','pz'].map(u=>`<option ${u===rule.unit?'selected':''}>${u}</option>`).join('')}</select></label><button type="button" class="btn btn-outline-secondary" data-remove-rule>Rimuovi</button></div>`;
  }
  function showSettings() {
    if(!window.bootstrap){status('Impostazioni non disponibili: ricarica la pagina.',true);return;}
    document.body.append(modal);modalInstance=window.bootstrap.Modal.getOrCreateInstance(modal);modalInstance.show();
  }
  $('settings').addEventListener('click',showSettings);
  modal.addEventListener('shown.bs.modal',()=>{
    $('settings-status').textContent='';settingsButton.disabled=false;settingsButton.textContent='Salva valori base';
    $('rules').innerHTML=settings.rules.map(ruleMarkup).join('');$('add-ice').checked=settings.add_ice;
    settingsForm.onsubmit=async event=>{
      event.preventDefault();if(settingsBusy)return;
      settingsBusy=true;settingsButton.disabled=true;settingsButton.textContent='Salvataggio…';
      settingsForm.querySelectorAll('input,select,button').forEach(node=>{node.disabled=true;});
      try {
        settings=await api('/defaults','POST',{revision:settings.revision,add_ice:$('add-ice').checked,rules:[...$('rules').querySelectorAll('.cocktail-default-rule')].map(row=>({names:row.querySelector('[data-rule-names]').value,amount:row.querySelector('[data-rule-amount]').value.trim(),unit:row.querySelector('[data-rule-unit]').value}))});
        drafts={};skipCapture=true;invalidate();rerender();settingsBusy=false;modalInstance.hide();status('Valori base salvati. Le dosi personalizzate degli abbinamenti restano prioritarie.');
      }catch(error){$('settings-status').textContent=error.message;
        try{settings=await api('/defaults');}catch(_){} // Reload revision for an explicit retry.
      }finally{settingsBusy=false;settingsForm.querySelectorAll('input,select,button').forEach(node=>{node.disabled=false;});settingsButton.disabled=false;settingsButton.textContent='Salva valori base';}
    };
  });
  modal.addEventListener('hide.bs.modal',event=>{if(settingsBusy)event.preventDefault();});
  modal.addEventListener('hidden.bs.modal',()=>{settingsForm.onsubmit=null;settingsButton.disabled=false;settingsButton.textContent='Salva valori base';$('settings-status').textContent='';});
  $('add-rule').addEventListener('click',()=>{$('rules').insertAdjacentHTML('beforeend',ruleMarkup());});
  $('rules').addEventListener('click',event=>{event.target.closest('[data-remove-rule]')?.closest('.cocktail-default-rule').remove();});
  window.addEventListener('pagehide',cancelSearch);
  return {prepare,markup,entry,read,capture,cancelSearch,status};
};
