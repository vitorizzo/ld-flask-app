/* Add one package type to the currently open order; templates are read-only sources. */
window.HolidayAddOrder={create({root,getCard,api,isBusy,onSave,onCancel}){
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const kindNames={prototype:'Prototipo',proposal:'Proposta',variation:'Variazione'};
 let draft=null,sources=[],selected=null,loaded=false,generation=0,timer,searchText='',sourceKind='',loading=false;
 const id=source=>source.proposal_id+':'+source.composition_key;
 const field=selector=>root.querySelector(selector);
 window.HolidayArticleLookup?.bind(root);
 function cancelPending(){clearTimeout(timer);generation++;loading=false;}
 function error(message){const target=field('[data-workflow-error]');if(target){target.textContent=message;target.scrollIntoView?.({block:'nearest'});}}
 function read(){
  if(!draft||!field('[data-package-label]'))return;
  draft.label=field('[data-package-label]').value;draft.quantity=Number(field('[data-package-quantity]').value);draft.budget=field('[data-package-budget]').value;draft.note=field('[data-package-note]').value;
  draft.products=[...root.querySelectorAll('[data-package-product]')].map(row=>({code:row.querySelector('[data-package-code]').value,description:row.querySelector('[data-package-description]').value,units:row.querySelector('[data-package-units]').value}));
 }
 function preview(){if(!draft)return;const target=field('[data-add-package-preview]');if(target)target.textContent=Number.isSafeInteger(draft.quantity)&&draft.quantity>0?`Aggiungi ${draft.quantity} pacchi. Totale ordine: ${(getCard()?.quantity||0)+draft.quantity}.`:'Indica un numero intero di pacchi maggiore di zero.';}
 function sourceOptions(){
  const select=field('[data-package-source]');if(!select)return;
  const rows=[...sources];if(selected&&!rows.some(s=>id(s)===id(selected)))rows.unshift(selected);
  select.innerHTML='<option value="">Seleziona un prototipo o una proposta</option>'+rows.map(s=>`<option value="${esc(id(s))}" ${selected&&id(s)===id(selected)?'selected':''}>${esc(s.label)} · ${kindNames[s.kind]} #${s.proposal_id} · ${esc(s.customer||s.card_title)}${s.is_archived?' · archiviata':''}</option>`).join('');
 }
 function render(){
  if(!draft)return;
  root.innerHTML=`<p>Il nuovo pacco viene aggiunto all’ordine <strong>${esc(getCard()?.title)}</strong>. I pacchi già ordinati restano invariati.</p><label for="holidayAddPackageMode" class="form-label">Come vuoi creare il pacco?</label><select id="holidayAddPackageMode" class="form-select mb-3" data-add-package-mode><option value="scratch" ${draft.mode==='scratch'?'selected':''}>Crea un pacco da zero</option><option value="copy" ${draft.mode==='copy'?'selected':''}>Parti da un prototipo o da una proposta</option></select>
  ${draft.mode==='copy'?`<div class="holiday-package-source"><label for="holidayPackageSourceSearch" class="form-label">Cerca tra i pacchi già presenti</label><input id="holidayPackageSourceSearch" type="search" class="form-control" maxlength="200" data-package-source-search value="${esc(searchText)}" placeholder="Nome pacco, cliente, titolo o articolo"><label for="holidayPackageSourceKind" class="visually-hidden">Tipo origine</label><select id="holidayPackageSourceKind" class="form-select mt-2" data-package-source-kind><option value="">Prototipi e proposte</option><option value="prototype" ${sourceKind==='prototype'?'selected':''}>Solo prototipi</option><option value="proposal" ${sourceKind==='proposal'?'selected':''}>Solo proposte</option></select><label for="holidayPackageSource" class="visually-hidden">Prototipo o proposta da copiare</label><select id="holidayPackageSource" class="form-select mt-2" data-package-source></select><small data-package-source-status role="status" aria-live="polite">${loaded?'Copia caricata: puoi modificare nome, quantità, budget e articoli.':'Scegli un pacco di partenza.'}</small></div>`:''}
  <fieldset data-package-fields ${draft.mode==='copy'&&!loaded?'disabled':''}><div class="supplier-card-fields mt-3"><div><label for="holidayNewPackageLabel">Nome del pacco</label><input id="holidayNewPackageLabel" class="form-control" maxlength="100" data-package-label value="${esc(draft.label)}"></div><div><label for="holidayNewPackageQuantity">Numero di pacchi da aggiungere</label><input id="holidayNewPackageQuantity" class="form-control" type="number" min="1" max="1000000" data-package-quantity value="${draft.quantity}"></div><div><label for="holidayNewPackageBudget">Budget per pacco (€)</label><input id="holidayNewPackageBudget" class="form-control" type="number" min="0" step="0.01" data-package-budget value="${esc(draft.budget)}"></div></div><p class="mt-2" data-add-package-preview role="status"></p>
  <h6>Articoli del pacco</h6><div class="holiday-table-scroll"><table class="table"><thead><tr><th>Codice (facoltativo)</th><th>Articolo</th><th>Quantità per pacco</th><th></th></tr></thead><tbody>${draft.products.map((p,i)=>`<tr data-package-product><td><input class="form-control" data-package-code maxlength="80" value="${esc(p.code)}" aria-label="Codice articolo"></td><td><input class="form-control" data-package-description maxlength="300" value="${esc(p.description)}" aria-label="Descrizione articolo"></td><td><input class="form-control" type="number" min="0.001" step="0.001" data-package-units value="${esc(p.units)}" aria-label="Quantità per pacco"></td><td><button type="button" class="btn btn-outline-danger" data-remove-package-product="${i}">Rimuovi articolo</button></td></tr>`).join('')}</tbody></table></div><button type="button" class="btn btn-outline-secondary" data-add-package-product>Aggiungi articolo</button><label for="holidayNewPackageNote" class="form-label d-block mt-3">Nota (facoltativa)</label><textarea id="holidayNewPackageNote" class="form-control" rows="2" maxlength="1000" data-package-note>${esc(draft.note)}</textarea></fieldset><div class="holiday-workflow-actions mt-3"><button type="button" class="btn btn-outline-secondary" data-cancel-add-package>Annulla</button><button type="button" class="btn btn-info" data-save-add-package>Aggiungi all’ordine</button></div><div class="supplier-card-error mt-2" role="alert" data-workflow-error></div>`;
  sourceOptions();preview();window.HolidayArticleLookup?.enhance(root);
 }
 async function search(){
  if(!draft||draft.mode!=='copy')return;const token=++generation;loading=true;
  const status=field('[data-package-source-status]');if(status)status.textContent='Ricerca prototipi e proposte…';
  try{
   const result=await api('/holiday-orders/api/board/package-sources?q='+encodeURIComponent(searchText)+'&kind='+encodeURIComponent(sourceKind));
   if(token!==generation||!draft)return;sources=result.sources||[];sourceOptions();field('[data-package-source-status]').textContent=sources.length?'Seleziona un pacco da copiare.':'Nessun pacco trovato.';
  }catch(ex){if(token===generation&&draft)error(ex.message);}
  finally{if(token===generation)loading=false;}
 }
 async function chooseSource(value){
  const candidate=sources.find(s=>id(s)===value)||(selected&&id(selected)===value?selected:null);
  if(!candidate)return;
  read();if(loaded&&!window.confirm('Caricare un altro pacco e sostituire gli articoli in modifica?')){field('[data-package-source]').value=id(selected);return;}
  cancelPending();selected=candidate;loaded=false;const token=++generation;loading=true;render();field('[data-package-source-status]').textContent='Caricamento pacco...';
  try{
   const result=await api(`/holiday-orders/api/board/package-sources/${candidate.proposal_id}/${encodeURIComponent(candidate.composition_key)}`);
   if(token!==generation||!draft)return;const source=result.source;
   draft.label=source.label;draft.quantity=source.quantity;draft.budget=source.budget;draft.products=structuredClone(source.products);loaded=true;render();
  }catch(ex){if(token===generation&&draft)error(ex.message);}
  finally{if(token===generation)loading=false;}
 }
 function save(button){
  read();
  if(loading){error('Attendi il completamento del caricamento.');return;}
  if(draft.mode==='copy'&&(!selected||!loaded)){error('Seleziona e carica un prototipo o una proposta di partenza.');return;}
  if(!draft.label.trim()){error('Inserisci il nome del pacco.');return;}
  if(!Number.isSafeInteger(draft.quantity)||draft.quantity<=0){error('Indica un numero intero di pacchi maggiore di zero.');return;}
  if(!draft.budget.trim()||!Number.isFinite(Number(draft.budget))||Number(draft.budget)<0){error('Indica un budget valido.');return;}
  if(!draft.products.length||draft.products.some(p=>!p.description.trim()||!Number.isFinite(Number(p.units))||Number(p.units)<=0)){error('Aggiungi gli articoli indicando descrizione e quantità positiva per pacco.');return;}
  onSave({action:'add_package',mode:draft.mode,...(draft.mode==='copy'?{source_proposal_id:selected.proposal_id,source_composition_key:selected.composition_key}:{}),package:{label:draft.label,quantity:draft.quantity,budget:draft.budget,products:draft.products},note:draft.note},{button});
 }
 function click(event){
  const button=event.target.closest('button');if(!button||isBusy())return;
  if(button.hasAttribute('data-save-add-package')){save(button);return;}
  if(button.hasAttribute('data-cancel-add-package')){clear();onCancel();return;}
  read();if(button.hasAttribute('data-add-package-product'))draft.products.push({code:'',description:'',units:'1'});
  else if(button.dataset.removePackageProduct!==undefined)draft.products.splice(Number(button.dataset.removePackageProduct),1);
  else return;render();
 }
 function input(event){if(isBusy())return;if(event.target.matches('[data-package-source-search]')){searchText=event.target.value;if(loading&&!loaded)selected=null;cancelPending();timer=setTimeout(search,250);}else{read();preview();}}
 function change(event){
  if(isBusy())return;
  if(event.target.matches('[data-add-package-mode]')){
   const mode=event.target.value;read();if((draft.label||draft.products.length)&&!window.confirm('Cambiare modalità e ripartire con un nuovo pacco?')){event.target.value=draft.mode;return;}
   cancelPending();draft={mode,label:'',quantity:1,budget:getCard()?.budget||'0.00',products:[],note:draft.note};selected=null;loaded=false;sources=[];render();if(mode==='copy')search();
  }else if(event.target.matches('[data-package-source-kind]')){sourceKind=event.target.value;cancelPending();search();}
  else if(event.target.matches('[data-package-source]'))chooseSource(event.target.value);
 }
 function clear(){cancelPending();draft=null;selected=null;loaded=false;root.innerHTML='';}
 return {reset(){cancelPending();draft={mode:'scratch',label:'',quantity:1,budget:getCard()?.budget||'0.00',products:[],note:''};selected=null;loaded=false;sources=[];searchText='';sourceKind='';render();},clear,
  dirty(){if(!draft)return false;read();return Boolean(draft.mode!=='scratch'||draft.label||draft.products.length||draft.note||draft.quantity!==1||draft.budget!==(getCard()?.budget||'0.00'));},
  shown(){root.onclick=click;root.oninput=input;root.onchange=change;root.querySelectorAll('[data-save-add-package]').forEach(button=>{button.disabled=isBusy();button.textContent='Aggiungi all’ordine';});},
  hidden(){root.onclick=null;root.oninput=null;root.onchange=null;clear();}};
}};
