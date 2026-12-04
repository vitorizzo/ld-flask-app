window.SupplierCardLookup={create({api,onSelect}){
 const input=document.getElementById('supplierSearch'),id=document.getElementById('supplierRegistry'),results=document.getElementById('supplierSearchResults'),hint=document.getElementById('supplierSearchHint');
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let generation=0,timer,items=[];
 function close(){results.innerHTML='';results.hidden=true;input.setAttribute('aria-expanded','false');}
 function cancel(){clearTimeout(timer);generation++;close();}
 function select(item){cancel();id.value=String(item.id);input.value=item.display_name;hint.textContent='Fornitore selezionato'+(item.source_code?' · '+item.source_code:'');onSelect?.(item);input.focus();}
 async function search(token){
  if(input.value.trim().length<2){hint.textContent='Digita almeno due caratteri.';return;}
  hint.textContent='Ricerca fornitori…';
  try{
   const data=await api('/registry/api/registries?kind=supplier&compact=1&q='+encodeURIComponent(input.value.trim()));
   if(token!==generation)return;items=data.registries||[];
   results.innerHTML=items.map((s,i)=>`<button type="button" role="option" data-supplier-result="${i}"><strong>${esc(s.display_name)}</strong><small>${esc([s.source_code,s.city,s.province].filter(Boolean).join(' · '))}</small></button>`).join('');
   results.hidden=!items.length;input.setAttribute('aria-expanded',String(!!items.length));hint.textContent=items.length?'Seleziona un fornitore dai risultati.':'Nessun fornitore trovato.';
  }catch(error){if(token===generation){close();hint.textContent=error.message;}}
 }
 input.addEventListener('input',()=>{cancel();id.value='';hint.textContent='Seleziona un risultato per collegare il fornitore.';const token=generation;timer=setTimeout(()=>search(token),250);});
 input.addEventListener('keydown',event=>{if(event.key==='Escape'){event.preventDefault();event.stopPropagation();cancel();}if(event.key==='ArrowDown'&&!results.hidden){event.preventDefault();results.querySelector('button')?.focus();}});
 results.addEventListener('click',event=>{const b=event.target.closest('[data-supplier-result]');if(b)select(items[Number(b.dataset.supplierResult)]);});
 results.addEventListener('keydown',event=>{const buttons=[...results.querySelectorAll('button')],i=buttons.indexOf(event.target);if(['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();buttons[(i+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length]?.focus();}if(event.key==='Escape'){event.preventDefault();event.stopPropagation();cancel();input.focus();}});
 document.getElementById('supplierClear').onclick=()=>{cancel();id.value='';input.value='';hint.textContent='Nessun fornitore collegato.';input.focus();};
 return {cancel,reset(card){cancel();id.value=card?.supplier_id?String(card.supplier_id):'';input.value=card?.supplier_name||'';hint.textContent=id.value?'Fornitore collegato alla Rubrica.':'Digita almeno due caratteri per cercare in Rubrica.';},validate(){if(input.value.trim()&&!id.value)throw Error('Seleziona il fornitore dai risultati oppure svuota il campo.');}};
}};
