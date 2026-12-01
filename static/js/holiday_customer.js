window.HolidayCustomer={create({api}){
 const input=document.getElementById('holidayCustomer'),results=document.getElementById('holidayCustomerResults'),hint=document.getElementById('holidayCustomerHint');
 const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 let selected=null,legacy='',baseline='',generation=0,timer,items=[];
 const payload=()=>({customer_id:selected?.id??null,customer:input.value.trim()});
 function close(){results.innerHTML='';results.hidden=true;input.setAttribute('aria-expanded','false');}
 function cancel(){clearTimeout(timer);generation++;close();}
 function select(item){selected=item;input.value=item.display_name;cancel();hint.textContent=`Cliente selezionato${item.source_code?' · '+item.source_code:''}`;input.focus();}
 async function search(token){
  const query=input.value.trim();if(query.length<2){close();hint.textContent=selected?'Cliente selezionato':'Digita almeno due caratteri per cercare in Rubrica.';return;}
  hint.textContent='Ricerca clienti…';
  try{
   const data=await api('/registry/api/registries?kind=customer&compact=1&q='+encodeURIComponent(query));
   if(token!==generation)return;items=data.registries||[];
   results.innerHTML=items.map((c,i)=>`<button type="button" class="holiday-customer-result" role="option" data-customer-index="${i}"><strong>${esc(c.display_name)}</strong><small>${esc([c.source_code,c.city,c.province].filter(Boolean).join(' · '))}</small></button>`).join('');
   results.hidden=!items.length;input.setAttribute('aria-expanded',String(Boolean(items.length)));hint.textContent=items.length?'Seleziona il cliente dai risultati.':'Nessun cliente trovato.';
  }catch(error){if(token===generation){close();hint.textContent=error.message;}}
 }
 input.addEventListener('input',()=>{selected=null;clearTimeout(timer);const token=++generation;close();timer=setTimeout(()=>search(token),250);});
 input.addEventListener('focus',()=>{if(!selected&&input.value.trim().length>=2){clearTimeout(timer);const token=++generation;timer=setTimeout(()=>search(token),150);}});
 input.addEventListener('keydown',event=>{if(event.key==='Escape'){cancel();return;}if(event.key==='ArrowDown'&&!results.hidden){event.preventDefault();results.querySelector('button')?.focus();}});
 results.addEventListener('click',event=>{const button=event.target.closest('[data-customer-index]');if(button)select(items[Number(button.dataset.customerIndex)]);});
 results.addEventListener('keydown',event=>{const buttons=[...results.querySelectorAll('button')],i=buttons.indexOf(event.target);if(event.key==='Escape'){cancel();input.focus();}else if(['ArrowDown','ArrowUp'].includes(event.key)){event.preventDefault();buttons[(i+(event.key==='ArrowDown'?1:-1)+buttons.length)%buttons.length]?.focus();}});
 return {reset(card){cancel();selected=card?.customer_id?{id:card.customer_id,display_name:card.customer,source_code:card.customer_code}:null;legacy=selected?'':card?.customer||'';input.value=card?.customer||'';hint.textContent=selected?'Cliente collegato alla Rubrica.':legacy?'Nome preesistente: cerca e seleziona il cliente per collegarlo alla Rubrica.':'Digita almeno due caratteri per cercare in Rubrica.';baseline=JSON.stringify(payload());},cancel,payload,dirty:()=>JSON.stringify(payload())!==baseline,
  validate(){if(input.value.trim()&&!selected&&input.value.trim()!==legacy)throw Error('Seleziona il cliente dai risultati della ricerca.');}};
}};
