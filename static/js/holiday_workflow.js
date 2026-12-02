/* Versioned compositions and partial packing for each independent customer order. */
window.HolidayWorkflow={packageRows(card){
 const active=(card.proposals||[]).find(p=>p.id===card.active_proposal_id),latest=active||card.proposals?.at(-1),rows=new Map();
 for(const p of card.proposals||[])for(const g of p.compositions){
  const done=p.prepared[g.key]||0,current=p===latest,quantity=current?g.quantity:done,budget=g.budget??p.budget;
  if(!quantity)continue;
  const type=g.type_key||JSON.stringify([g.label,Number(budget).toFixed(2),g.products||[]]);
  let row=rows.get(type);
  if(!row){row={label:g.label,quantity:0,done:0,budget,historical:true,proposalId:p.id,compositionKey:g.key};rows.set(type,row);}
  row.quantity+=quantity;row.done+=done;
  if(current){row.historical=false;row.proposalId=p.id;row.compositionKey=g.key;}
 }
 return [...rows.values()];
},packageSummary(card){
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const active=card.active_proposal_id,latest=(card.proposals||[]).at(-1),rows=window.HolidayWorkflow.packageRows(card);
 return `<div class="holiday-package-heading"><h5>Pacchi ordinati</h5><button type="button" class="btn btn-info" data-open-add-order ${card.is_archived?'disabled':''}>Aggiungi ordine</button></div>${latest&&!active?'<p class="small">In definizione: riepilogo dell’ultima versione, ancora da approvare.</p>':''}${rows.length?'<ul class="holiday-package-list">'+rows.map((r,i)=>`<li><div class="holiday-package-heading"><strong>${r.quantity} × ${esc(r.label)}</strong><button type="button" class="btn btn-outline-secondary btn-sm" data-change-quantity="${i}" ${card.is_archived?'disabled':''}>Modifica quantità</button></div><span>${Number(r.budget).toLocaleString('it-IT',{style:'currency',currency:'EUR'})} per pacco · Preparate ${r.done} di ${r.quantity}${r.historical?' · già preparati con una versione precedente':''}</span></li>`).join('')+'</ul>':'<p>Nessun pacco definito. Usa Aggiungi ordine per inserirlo da zero o da un pacco già presente.</p>'}`;
},create({getCard,setCard,api,setBusy,isBusy,metadataDirty,editorRoot=document.getElementById('holidayProposalEditor'),historyRoot=document.getElementById('holidayProposalHistory'),quantityRoot=null,addOrderRoot=null,openDialog=()=>{},backDialog=()=>{}}){
 const root=document.getElementById('holidayWorkflow');
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const money=value=>Number(value||0).toLocaleString('it-IT',{style:'currency',currency:'EUR'});
 const labels={prototype:'Prototipo',proposal:'Proposta',variation:'Variazione',draft:'Da valutare',approved:'Approvata',superseded:'Superata'};
 let draft=null,libraryKind='proposals',quantitySelection=null;
 const addOrderUi=addOrderRoot?window.HolidayAddOrder.create({root:addOrderRoot,getCard,api,isBusy,onSave:(payload,context)=>mutate(payload,context),onCancel:()=>backDialog()}):null;
 const active=card=>(card.proposals||[]).find(p=>p.id===card.active_proposal_id);
 function groupsTable(groups){return groups.map(g=>`<h6>${esc(g.label)} · ${g.quantity} confezioni</h6>${g.budget!==undefined?`<p>Budget di questo pacco: ${esc(money(g.budget))}</p>`:''}<ul>${g.products.map(p=>`<li>${esc(p.description)}${p.code?' · '+esc(p.code):''}: ${esc(p.units)} per confezione</li>`).join('')||'<li>Prodotti da definire</li>'}</ul>`).join('');}
 function render(){
  const card=getCard();draft=null;
  if(!card){root.innerHTML='<p class="mt-3">Salva la scheda per aggiungere prototipi e proposte.</p>';return;}
  const current=active(card), disabled=card.is_archived?'disabled':'';
  root.innerHTML=`${window.HolidayWorkflow.packageSummary(card)}<p><strong>Preparate ${card.prepared_count} di ${card.quantity} · Consegnate ${card.delivered_count} di ${card.quantity}</strong></p><div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-open-prototypes>Prototipi</button><button type="button" class="btn btn-outline-secondary" data-open-history>Storico proposte</button></div>
  ${current?`<h6 class="mt-3">Preparazione sulla proposta approvata</h6>${current.compositions.map(g=>{const done=current.prepared[g.key]||0,remaining=g.quantity-done;return `<div class="holiday-progress-row"><span>${esc(g.label)}: ${done} di ${g.quantity}</span><label class="visually-hidden" for="holidayPack${g.key}">Confezioni da aggiungere per ${esc(g.label)}</label><input id="holidayPack${g.key}" type="number" class="form-control" value="1" min="1" max="${remaining}" ${remaining&& !card.is_archived?'':'disabled'}><button type="button" class="btn btn-info" data-pack="${esc(g.key)}" ${remaining&&!card.is_archived?'':'disabled'}>Aggiungi preparate</button></div>`;}).join('')}${HolidayFulfillment.deliveryProgress(card)}`:'<p>La preparazione si abilita dopo la registrazione della proposta approvata dal cliente.</p>'}
  ${current?HolidayFulfillment.suppliesHtml(card):''}
  <div class="supplier-card-error" role="alert" data-workflow-error></div>`;
  if(editorRoot)editorRoot.innerHTML='';
  if(quantityRoot)quantityRoot.innerHTML='';quantitySelection=null;
  addOrderUi?.clear();
  renderHistory();
 }
 function renderHistory(){
  if(!historyRoot)return;const card=getCard();if(!card){historyRoot.innerHTML='';return;}
  const current=active(card),prototype=libraryKind==='prototypes',disabled=card.is_archived?'disabled':'';
  historyRoot.innerHTML=`<div class="holiday-workflow-actions">${!prototype||!current?`<button type="button" class="btn btn-info" ${prototype?'data-new-prototype':'data-new-proposal'} ${disabled}>${prototype?'Nuovo prototipo':current?'Nuova variazione':'Nuova proposta'}</button>`:''}</div>${[...(card.proposals||[])].reverse().filter(p=>prototype?p.kind==='prototype':p.kind!=='prototype').map(p=>`<details class="holiday-proposal-history"><summary>${labels[p.kind]} #${p.id} · ${p.quantity} confezioni · ${esc(money(p.budget))} · ${labels[p.status]}</summary><p>${esc(p.note)}</p>${p.prepared_base?`<p>${p.prepared_base} confezioni erano già preparate; questa versione riguarda le rimanenti ${p.quantity-p.prepared_base}.</p>`:''}${groupsTable(p.compositions)}<div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-copy-proposal="${p.id}" ${disabled}>Crea nuova versione da questa</button>${p.status==='draft'&&p.kind!=='prototype'?`<button type="button" class="btn btn-info" data-approve-proposal="${p.id}" ${disabled}>Registra approvazione cliente</button>`:''}</div></details>`).join('')||'<p>Nessuna versione presente.</p>'}<div class="supplier-card-error" role="alert" data-workflow-error></div>`;
 }
 function showHistory(kind){if(isBusy())return;if(metadataDirty()){error('Salva prima le modifiche della scheda.');return;}libraryKind=kind;renderHistory();openDialog('history',kind==='prototypes'?'Prototipi':'Storico proposte');}
 function notice(message,context={},failed=true){
  const row=context.productKey?root.querySelector(`[data-supply-row="${context.productKey}"]`):context.button?.closest('[data-supply-row]');
  const target=row?.querySelector('[data-supply-feedback]')||context.button?.closest('[data-workflow-surface]')?.querySelector('[data-workflow-error]')||root.querySelector('[data-workflow-error]');
  if(row)row.open=true;
  if(target){target.textContent=message;target.setAttribute?.('role',failed?'alert':'status');target.classList?.toggle('supplier-card-error',failed);target.classList?.toggle('text-success',!failed);target.scrollIntoView?.({block:'nearest',behavior:'smooth'});}
 }
 function error(message,context){notice(message,context,true);}
 function openAddOrder(){if(isBusy())return;if(metadataDirty()){error('Salva prima le modifiche alle sezioni della scheda.');return;}if(!addOrderUi)return;addOrderUi.reset();openDialog('addOrder','Aggiungi ordine');}
 function openQuantity(index){
  if(isBusy())return;if(metadataDirty()){error('Salva prima le modifiche alle sezioni della scheda.');return;}
  const card=getCard(),row=window.HolidayWorkflow.packageRows(card)[index];if(!row||!quantityRoot)return;
  quantitySelection=row;
  const assigned=(card.deliveries||[]).reduce((sum,d)=>sum+d.quantity,0),removable=Math.max(0,Math.min(row.quantity-row.done,card.quantity-assigned,card.quantity-1));
  quantitySelection.removable=removable;
  quantityRoot.innerHTML=`<h6>${esc(row.label)}</h6><p>Ordinati: <strong>${row.quantity}</strong> · Già preparati: <strong>${row.done}</strong></p><div class="supplier-card-fields"><div><label for="holidayQuantityDirection">Operazione</label><select id="holidayQuantityDirection" class="form-select" data-quantity-direction><option value="add">Aggiungi pacchi</option><option value="remove" ${removable?'':'disabled'}>Togli pacchi</option></select></div><div><label for="holidayQuantityCount">Numero di pacchi</label><input id="holidayQuantityCount" class="form-control" type="number" min="1" max="1000000" value="1" data-quantity-count></div></div><p class="mt-2">Puoi togliere fino a ${removable} pacchi non ancora preparati${assigned?' rispettando i '+assigned+' già assegnati a consegna o ritiro':''}.</p><p data-quantity-preview role="status" aria-live="polite"></p><label for="holidayQuantityNote" class="form-label">Nota (facoltativa)</label><textarea id="holidayQuantityNote" class="form-control" rows="2" maxlength="1000" data-quantity-note></textarea><p class="small mt-2">La modifica aggiorna il totale dell’ordine e i prodotti necessari. Le confezioni già preparate restano invariate.</p><div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-cancel-quantity>Annulla</button><button type="button" class="btn btn-info" data-save-quantity>Salva quantità</button></div><div class="supplier-card-error mt-2" role="alert" data-workflow-error></div>`;
  quantityPreview();openDialog('quantity','Modifica quantità');
 }
 function quantityPreview(){if(!quantitySelection||!quantityRoot)return;const direction=quantityRoot.querySelector('[data-quantity-direction]').value,count=Number(quantityRoot.querySelector('[data-quantity-count]').value),change=direction==='remove'?-count:count;quantityRoot.querySelector('[data-quantity-preview]').textContent=Number.isSafeInteger(count)&&count>0?`${quantitySelection.quantity} → ${quantitySelection.quantity+change} pacchi di questo tipo. Totale ordine: ${getCard().quantity+change}.`:'Indica un numero intero di pacchi maggiore di zero.';}
 function saveQuantity(button){
  const count=Number(quantityRoot.querySelector('[data-quantity-count]').value);
  if(!Number.isSafeInteger(count)||count<=0){error('Indica un numero intero di pacchi maggiore di zero.',{button});return;}
  if(quantityRoot.querySelector('[data-quantity-direction]').value==='remove'&&count>quantitySelection.removable){error(`Puoi togliere al massimo ${quantitySelection.removable} pacchi non ancora preparati e non assegnati.`,{button});return;}
  mutate({action:'quantity',proposal_id:quantitySelection.proposalId,composition_key:quantitySelection.compositionKey,direction:quantityRoot.querySelector('[data-quantity-direction]').value,quantity:count,note:quantityRoot.querySelector('[data-quantity-note]').value},{button});
 }
 function start(source,kind){
  if(isBusy())return;
  if(metadataDirty()){error('Salva prima le modifiche ai dati della scheda.');return;}
  const card=getCard(),current=active(card),base=card.prepared_count;
  const from=source||current||card.proposals?.at(-1);
  const quantity=Math.max(from?.quantity||1,base+1);
  const groups=from?from.compositions.map(g=>({...structuredClone(g),quantity:g.quantity-(from.prepared[g.key]||0)})).filter(g=>g.quantity>0):[{label:'Composizione principale',quantity:quantity-base,products:[]}];
  if(groups.reduce((sum,g)=>sum+g.quantity,0)!==quantity-base){groups.splice(0,groups.length,{label:'Composizione principale',quantity:quantity-base,products:structuredClone(from?.compositions[0]?.products||[])});}
  draft={kind:kind||(current?'variation':from?'proposal':'prototype'),quantity,budget:from?.budget||'0.00',note:'',compositions:groups};renderEditor();openDialog('proposal','Nuova versione');
 }
 function readEditor(){
  if(!draft)return;
  const panel=editorRoot;
  draft.kind=panel.querySelector('[data-draft-kind]').value;draft.quantity=Number(panel.querySelector('[data-draft-quantity]').value);draft.budget=panel.querySelector('[data-draft-budget]').value;draft.note=panel.querySelector('[data-draft-note]').value;
  draft.compositions=[...panel.querySelectorAll('[data-group]')].map((group,i)=>({...('budget' in draft.compositions[i]?{budget:draft.compositions[i].budget}:{}),label:group.querySelector('[data-group-label]').value,quantity:Number(group.querySelector('[data-group-quantity]').value),products:[...group.querySelectorAll('[data-product]')].map(row=>({code:row.querySelector('[data-code]').value,description:row.querySelector('[data-description]').value,units:row.querySelector('[data-units]').value}))}));
 }
 function renderEditor(){
  const base=getCard().prepared_count,current=active(getCard()),panel=editorRoot;
  panel.innerHTML=`<div class="holiday-proposal-editor"><h6>Nuova versione</h6><div class="supplier-card-fields"><div><label for="holidayDraftKind">Tipo</label><select id="holidayDraftKind" class="form-select" data-draft-kind>${(current?['variation']:['prototype','proposal']).map(k=>`<option value="${k}" ${draft.kind===k?'selected':''}>${labels[k]}</option>`).join('')}</select></div><div><label for="holidayDraftQuantity">Totale confezioni ordinate</label><input id="holidayDraftQuantity" type="number" class="form-control" data-draft-quantity value="${draft.quantity}" min="${Math.max(1,base)}" max="1000000"></div><div><label for="holidayDraftBudget">Budget per confezione (€)</label><input id="holidayDraftBudget" type="number" class="form-control" data-draft-budget value="${esc(draft.budget)}" min="0" step="0.01"></div></div><p class="mt-2">Già preparate: ${base}. Distribuisci le confezioni ancora da preparare tra le composizioni. Per una mancanza parziale, lascia una composizione originale e aggiungine una con il prodotto sostitutivo.</p>
  ${draft.compositions.map((g,i)=>`<div class="holiday-composition" data-group="${i}"><div class="supplier-card-fields"><div><label for="holidayGroupLabel${i}">Nome composizione</label><input id="holidayGroupLabel${i}" class="form-control" data-group-label value="${esc(g.label)}" maxlength="100"></div><div><label for="holidayGroupCount${i}">Confezioni con questa composizione</label><input id="holidayGroupCount${i}" class="form-control" type="number" data-group-quantity value="${g.quantity}" min="1"></div></div>${g.budget!==undefined?`<p class="small mt-2">Budget di questo pacco: ${esc(money(g.budget))}</p>`:''}<div class="holiday-table-scroll"><table class="table"><thead><tr><th>Codice (facoltativo)</th><th>Prodotto</th><th>Quantità per confezione</th><th></th></tr></thead><tbody>${g.products.map((p,j)=>`<tr data-product><td><input class="form-control" data-code value="${esc(p.code)}" maxlength="80" aria-label="Codice prodotto"></td><td><input class="form-control" data-description value="${esc(p.description)}" maxlength="300" aria-label="Descrizione prodotto"></td><td><input class="form-control" type="number" data-units value="${esc(p.units)}" min="0.001" step="0.001" aria-label="Quantità per confezione"></td><td><button type="button" class="btn btn-outline-danger" data-remove-product="${i}:${j}" aria-label="Rimuovi prodotto">×</button></td></tr>`).join('')}</tbody></table></div><div class="holiday-workflow-actions"><button type="button" class="btn btn-outline-secondary" data-add-product="${i}">Aggiungi prodotto</button><button type="button" class="btn btn-outline-danger" data-remove-group="${i}">Rimuovi composizione</button></div></div>`).join('')}
  <label for="holidayDraftNote" class="form-label">Note proposta / motivo della variazione</label><textarea id="holidayDraftNote" class="form-control" maxlength="5000" data-draft-note>${esc(draft.note)}</textarea><div class="holiday-workflow-actions mt-2"><button type="button" class="btn btn-outline-secondary" data-add-group>Aggiungi composizione alternativa</button><button type="button" class="btn btn-info" data-save-proposal>Salva nuova versione</button><button type="button" class="btn btn-outline-secondary" data-cancel-proposal>Annulla versione</button></div><div class="supplier-card-error" role="alert" data-workflow-error></div></div>`;
  window.HolidayArticleLookup?.enhance(editorRoot);
 }
 async function mutate(payload,context={}){
  if(isBusy())return;
  if(metadataDirty()){error('Salva prima le modifiche ai dati della scheda.',context);return;}
  const button=context.button,buttonText=button?.textContent;
  if(button)button.textContent='Registrazione…';
  if(context.productKey)notice('Registrazione in corso…',context,false);
  const card=getCard(),controls=[...new Set([root,editorRoot,historyRoot,quantityRoot,addOrderRoot].filter(Boolean).flatMap(el=>[...el.querySelectorAll('button,input,select,textarea')]))].map(el=>[el,el.disabled]);setBusy(true);controls.forEach(([el])=>el.disabled=true);
  let savedProposal=false,savedQuantity=false,savedOrder=false;
  try{
   const result=await api(`/holiday-orders/api/board/cards/${card.id}/workflow`,{method:'POST',body:JSON.stringify({...payload,revision:card.revision})});
   if(payload.action==='proposal')libraryKind=payload.kind==='prototype'?'prototypes':'proposals';
   setCard(result.card);render();
   savedProposal=payload.action==='proposal';
   savedQuantity=payload.action==='quantity';
   savedOrder=payload.action==='add_package';
   if(context.productKey)notice('Passaggio registrato. Quantità e stato aggiornati.',context,false);
   else if(payload.action==='confirm_supplies')notice('Presenza dei prodotti confermata.',{},false);
  }catch(ex){error(ex.message,context);}
  finally{controls.forEach(([el,disabled])=>{if(el.isConnected)el.disabled=disabled;});if(button?.isConnected)button.textContent=buttonText;setBusy(false);if(savedProposal)backDialog('history',libraryKind==='prototypes'?'Prototipi':'Storico proposte');else if(savedQuantity||savedOrder)backDialog();}
 }
 function supplyAction(button){
  try{return HolidayFulfillment.supplyAction(button,payload=>mutate(payload,{button,productKey:button.dataset.moveSupply}));}
  catch(ex){error(ex.message,{button,productKey:button.dataset.moveSupply});return true;}
 }
 async function dispatchDelivery(button){
  if(metadataDirty()){error('Salva le modifiche della scheda prima di metterla in consegna.',{button});return;}
  const row=button.closest('.holiday-progress-row'),routeId=button.dataset.routeId||row?.querySelector('[data-dispatch-route]')?.value;
  if(!routeId){error('Seleziona il giro di consegna.',{button});return;}
  const card=getCard(),original=button.textContent;setBusy(true);button.textContent='Pubblicazione...';
  try{const result=await api(`/holiday-orders/api/board/cards/${card.id}/deliveries/${button.dataset.dispatchDelivery}/dispatch`,{method:'POST',body:JSON.stringify({route_id:Number(routeId)})});setCard(result.card);render();notice(result.published?(result.was_draft?'Ordine già presente in Plancia, ora pubblicato in Bacheca.':result.already_added?'Ordine già pubblicato in Bacheca.':'Ordine pubblicato in Bacheca e inserito in Plancia.'):(result.warning||'Scheda salvata in Plancia, pubblicazione da riprovare.'),{},!result.published);}
  catch(ex){error(ex.message,{button});}
  finally{if(button.isConnected){button.disabled=false;button.textContent=original;}setBusy(false);}
 }
 function handleAction(event){
  const button=event.target.closest('button');if(!button||isBusy())return;
  if(draft&&!button.closest('[data-proposal-editor]')){error('Salva o annulla prima la nuova versione in modifica.',{button,productKey:button.dataset.moveSupply});return;}
  if(button.hasAttribute('data-open-add-order'))openAddOrder();
  else if(button.dataset.changeQuantity!==undefined)openQuantity(Number(button.dataset.changeQuantity));
  else if(button.hasAttribute('data-save-quantity'))saveQuantity(button);
  else if(button.hasAttribute('data-cancel-quantity')){quantitySelection=null;quantityRoot.innerHTML='';backDialog();}
  else if(button.hasAttribute('data-open-prototypes'))showHistory('prototypes');
  else if(button.hasAttribute('data-open-history'))showHistory('proposals');
  else if(button.hasAttribute('data-new-prototype'))start(null,'prototype');
  else if(button.hasAttribute('data-new-proposal'))start(null,active(getCard())?'variation':'proposal');
  else if(button.dataset.copyProposal)start(getCard().proposals.find(p=>p.id===Number(button.dataset.copyProposal)));
  else if(button.dataset.approveProposal){if(window.confirm('Registrare l’approvazione ricevuta dal cliente per questa proposta?'))mutate({action:'approve',proposal_id:Number(button.dataset.approveProposal)},{button});}
  else if(button.dataset.pack)mutate({action:'progress',kind:'prepared',composition_key:button.dataset.pack,quantity:Number(document.getElementById('holidayPack'+button.dataset.pack).value)});
  else if(button.dataset.deliverPlan)mutate({action:'progress',kind:'delivered',delivery_id:Number(button.dataset.deliverPlan),quantity:Number(document.getElementById('holidayDeliver'+button.dataset.deliverPlan).value)});
  else if(button.dataset.openDispatch!==undefined){const panel=button.parentElement.querySelector('[data-dispatch-choice]');if(panel){panel.hidden=!panel.hidden;button.textContent=panel.hidden?'Metti in consegna':'Annulla';if(!panel.hidden)panel.scrollIntoView({block:'nearest',behavior:'smooth'});}}
  else if(button.dataset.dispatchDelivery!==undefined)dispatchDelivery(button);
  else if(supplyAction(button))return;
  else if(button.hasAttribute('data-cancel-proposal')){draft=null;editorRoot.innerHTML='';backDialog();}
  else if(button.hasAttribute('data-save-proposal')){readEditor();mutate({action:'proposal',...draft},{button});}
  else if(draft){readEditor();if(button.hasAttribute('data-add-group'))draft.compositions.push({label:'Composizione alternativa',quantity:1,products:[]});else if(button.dataset.removeGroup!==undefined)draft.compositions.splice(Number(button.dataset.removeGroup),1);else if(button.dataset.addProduct!==undefined)draft.compositions[Number(button.dataset.addProduct)].products.push({code:'',description:'',units:'1'});else if(button.dataset.removeProduct){const [i,j]=button.dataset.removeProduct.split(':').map(Number);draft.compositions[i].products.splice(j,1);}else return;renderEditor();}
 }
 window.HolidayArticleLookup?.bind(editorRoot);
 root.addEventListener('click',handleAction);
 return {reset:render,isEditing:()=>Boolean(draft),cancelDraft(){draft=null;if(editorRoot)editorRoot.innerHTML='';},
  quantityDirty:()=>Boolean(quantitySelection&&quantityRoot&&(quantityRoot.querySelector('[data-quantity-direction]').value!=='add'||quantityRoot.querySelector('[data-quantity-count]').value!=='1'||quantityRoot.querySelector('[data-quantity-note]').value)),
  addOrderDirty:()=>addOrderUi?.dirty()||false,
  shown(name){if(name==='addOrder'){addOrderUi?.shown();return;}const panel=name==='proposal'?editorRoot:name==='quantity'?quantityRoot:historyRoot;if(panel){panel.onclick=handleAction;if(name==='quantity')panel.oninput=quantityPreview;panel.querySelectorAll('[data-save-proposal],[data-save-quantity]').forEach(button=>{button.disabled=isBusy();button.textContent=name==='quantity'?'Salva quantità':'Salva nuova versione';});}},
  hidden(name){if(name==='addOrder'){addOrderUi?.hidden();return;}const panel=name==='proposal'?editorRoot:name==='quantity'?quantityRoot:historyRoot;if(panel)panel.onclick=null;if(name==='quantity'){panel.oninput=null;quantitySelection=null;panel.innerHTML='';}},
  clear(){draft=null;quantitySelection=null;addOrderUi?.clear();[root,editorRoot,historyRoot,quantityRoot].filter(Boolean).forEach(el=>el.innerHTML='');}};
}};
