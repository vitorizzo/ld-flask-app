/* Active catalog lookup for holiday package products; manual descriptions remain valid. */
window.HolidayArticleLookup={enhance(root){
 if(!root||!document.createElement)return;
 root.querySelectorAll('[data-product], [data-package-product]').forEach(row=>{
  const code=row.querySelector('[data-code], [data-package-code]'),description=row.querySelector('[data-description], [data-package-description]');if(!code||!description)return;
  row.setAttribute('data-article-row','');code.setAttribute('data-article-code','');description.setAttribute('data-article-description','');
  if(row.querySelector('[data-article-search]'))return;
  const picker=document.createElement('div');picker.className='holiday-article-picker';
  const search=document.createElement('input');search.type='search';search.className='form-control';search.autocomplete='off';search.placeholder='Cerca articolo in archivio';search.setAttribute('aria-label','Cerca articolo in archivio');search.setAttribute('data-article-search','');
  const results=document.createElement('div');results.className='holiday-article-results';results.setAttribute('data-article-results','');results.setAttribute('role','listbox');results.hidden=true;
  const hint=document.createElement('small');hint.className='form-text';hint.textContent='Facoltativo: se non presente, inserisci sotto una descrizione manuale.';
  picker.append(search,results,hint);description.parentElement.insertBefore(picker,description);
 });
},bind(root){
 if(!root||root.dataset.articleLookupBound)return;root.dataset.articleLookupBound='true';
 const timers=new WeakMap(),tokens=new WeakMap();
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 root.addEventListener('input',event=>{
  const input=event.target.closest('[data-article-search]');if(!input)return;
  const row=input.closest('[data-article-row]'),results=row?.querySelector('[data-article-results]');if(!results)return;
  clearTimeout(timers.get(input));const token=(tokens.get(input)||0)+1;tokens.set(input,token);const query=input.value.trim();
  if(query.length<2){results.hidden=true;results.innerHTML='';return;}
  results.hidden=false;results.innerHTML='<div class="holiday-article-lookup-status">Ricerca articoli...</div>';
  timers.set(input,setTimeout(async()=>{
   try{
    const response=await fetch(`/search/lista_articoli?filter=${encodeURIComponent(query)}&page=1&per_page=12&stock_only=0`,{credentials:'same-origin',cache:'no-store'});
    const data=await response.json();if(!response.ok)throw Error(data.error||'Ricerca articoli non disponibile.');if(tokens.get(input)!==token)return;
    const products=data.prodotti||[];
    results.innerHTML=products.length?products.map(item=>`<button type="button" role="option" class="holiday-article-option" data-select-article data-code="${esc(item.cod_art)}" data-description="${esc(item.descrizione||'')}"><strong>${esc(item.cod_art)}</strong><span>${esc(item.descrizione||'')}</span>${item.descrizione_aggiuntiva?`<small>${esc(item.descrizione_aggiuntiva)}</small>`:''}</button>`).join(''):'<div class="holiday-article-lookup-status">Nessun articolo trovato. Puoi inserire una descrizione manuale.</div>';
   }catch(error){if(tokens.get(input)===token)results.innerHTML=`<div class="holiday-article-lookup-status">${esc(error.message)} Puoi comunque inserire una descrizione manuale.</div>`;}
  },240));
 });
 root.addEventListener('click',event=>{
  const option=event.target.closest('[data-select-article]');if(!option||!root.contains(option))return;
  const row=option.closest('[data-article-row]');if(!row)return;
  const code=row.querySelector('[data-article-code]'),description=row.querySelector('[data-article-description]'),search=row.querySelector('[data-article-search]'),results=row.querySelector('[data-article-results]');
  clearTimeout(timers.get(search));tokens.set(search,(tokens.get(search)||0)+1);
  code.value=option.dataset.code;description.value=option.dataset.description;search.value='';results.innerHTML='';results.hidden=true;
  description.dispatchEvent(new Event('input',{bubbles:true}));
 });
}};
