window.HolidayColumns={create({api,reload}){
 const $=id=>document.getElementById(id),esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const modal=$('holidayColumnsModal');document.body.appendChild(modal);
 let rows=[],original=[],revision=null,busy=false,generation=0;
 function controls(){modal.querySelectorAll('button,input').forEach(el=>el.disabled=busy);$('holidayColumnsSave').disabled=busy||!revision;}
 function read(){[...$('holidayColumnRows').querySelectorAll('[data-column-row]')].forEach((el,i)=>{rows[i].name=el.querySelector('[data-column-name]').value;rows[i].is_terminal=el.querySelector('[data-column-terminal]').checked;});}
 function render(){
  $('holidayColumnRows').innerHTML=rows.map((row,i)=>`<div class="holiday-column-row" data-column-row="${i}"><label for="holidayColName${i}" class="visually-hidden">Nome colonna ${i+1}</label><input id="holidayColName${i}" class="form-control" data-column-name maxlength="64" value="${esc(row.name)}"><label><input type="checkbox" data-column-terminal ${row.is_terminal?'checked':''}> Finale</label><div><button type="button" class="btn btn-outline-secondary" data-col-up="${i}" aria-label="Sposta su ${esc(row.name)}" ${i===0?'disabled':''}>↑</button><button type="button" class="btn btn-outline-secondary" data-col-down="${i}" aria-label="Sposta giù ${esc(row.name)}" ${i===rows.length-1?'disabled':''}>↓</button><button type="button" class="btn btn-outline-danger" data-col-remove="${i}" ${row.card_count?'disabled':''} title="${row.card_count?'Colonna occupata da '+row.card_count+' ordini':'Rimuovi alla conferma di salvataggio'}">Elimina</button></div><small>${row.card_count||0} ordini, compresi gli archiviati</small></div>`).join('');
 }
 async function load(){
  const token=++generation;revision=null;busy=true;controls();$('holidayColumnsError').textContent='';
  try{const result=await api('/holiday-orders/api/board/columns');if(token!==generation)return;rows=result.columns.map(c=>({...c}));original=rows.map(c=>c.id);revision=result.revision;render();}
  catch(error){if(token===generation)$('holidayColumnsError').textContent=error.message;}
  finally{if(token===generation){busy=false;controls();render();}}
 }
 async function save(){
  if(busy||!revision)return;const token=generation;read();busy=true;controls();$('holidayColumnsSave').textContent='Salvataggio…';$('holidayColumnsError').textContent='';
  try{await api('/holiday-orders/api/board/columns',{method:'PUT',body:JSON.stringify({revision,columns:rows.map(r=>({id:r.id??null,name:r.name,is_terminal:r.is_terminal})),deleted_ids:original.filter(id=>!rows.some(r=>r.id===id))})});busy=false;bootstrap.Modal.getInstance(modal).hide();await reload();}
  catch(error){$('holidayColumnsError').textContent=error.message;}
  finally{if(token===generation){busy=false;controls();render();$('holidayColumnsSave').textContent='Salva colonne';}}
 }
 $('holidayColumnRows').onclick=event=>{
  const button=event.target.closest('button');if(!button||busy)return;read();
  const up=button.dataset.colUp,down=button.dataset.colDown,remove=button.dataset.colRemove;
  if(up!==undefined&&Number(up)>0){const i=Number(up);[rows[i-1],rows[i]]=[rows[i],rows[i-1]];}
  else if(down!==undefined&&Number(down)<rows.length-1){const i=Number(down);[rows[i+1],rows[i]]=[rows[i],rows[i+1]];}
  else if(remove!==undefined&&!rows[Number(remove)].card_count)rows.splice(Number(remove),1);
  render();
 };
 modal.addEventListener('show.bs.modal',()=>{document.body.classList.add('holiday-modal-open');rows=[];render();load();});
 modal.addEventListener('shown.bs.modal',()=>{controls();render();$('holidayColumnsSave').textContent='Salva colonne';$('holidayColumnsSave').onclick=save;$('holidayColumnAdd').onclick=()=>{if(busy)return;read();rows.push({id:null,name:'',is_terminal:false,card_count:0});render();const input=$('holidayColumnRows').querySelectorAll('[data-column-name]');input[input.length-1]?.scrollIntoView({block:'nearest'});input[input.length-1]?.focus();};});
 modal.addEventListener('hide.bs.modal',event=>{if(busy&&revision)event.preventDefault();});
 modal.addEventListener('hidden.bs.modal',()=>{generation++;busy=false;revision=null;rows=[];document.body.classList.remove('holiday-modal-open');$('holidayColumnsSave').onclick=null;$('holidayColumnAdd').onclick=null;$('holidayColumnsSave').textContent='Salva colonne';$('holidayColumnsError').textContent='';});
 $('holidayConfigureColumns').onclick=()=>bootstrap.Modal.getOrCreateInstance(modal).show();
}};
