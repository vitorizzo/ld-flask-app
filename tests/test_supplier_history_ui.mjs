import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element{
 constructor(){this.value='';this.innerHTML='';this.hidden=false;this.disabled=false;this.dataset={};this.handlers={};this.parentElement=null;this.classList={add(){},remove(){}};}
 addEventListener(name,fn,opts){(this.handlers[name]??=[]).push({fn,once:opts?.once});}
 emit(name){const entries=[...(this.handlers[name]||[])];this.handlers[name]=(this.handlers[name]||[]).filter(e=>!e.once);entries.forEach(e=>e.fn({preventDefault(){}}));}
 querySelectorAll(){return [];}setAttribute(){}removeAttribute(){}focus(){}
 insertAdjacentHTML(where,html){this.innerHTML+=html;}
}
const nodes=new Map(),node=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const body=new Element();body.appendChild=e=>e.parentElement=body;
const card={id:1,title:'Ordine',supplier_id:7,supplier_name:'Rossi',column_id:1,order_revision:1,notes:'Salvate',lot_photos:[{url:'/uploads/lot-photo.jpg',label:'Lotto rosso',received_on:'2026-12-15'}]};
let ready,fail=false,hold=false,pending,lookupResets=0,sectionResets=0;
const calls=[],modals=new Map(),modalFor=el=>{if(!modals.has(el))modals.set(el,{show(){el.emit('show.bs.modal');el.emit('shown.bs.modal');},hide(){el.emit('hide.bs.modal');el.emit('hidden.bs.modal');}});return modals.get(el);};
const context={document:{body, getElementById:node,addEventListener:(name,fn)=>ready=fn},window:{confirm:()=>true},
 location:{search:''},history:{replaceState(){}},URLSearchParams,URL,FormData,matchMedia:()=>({matches:false}),
 setTimeout,clearTimeout,console,
 SupplierBoardSections:{disposeHints(){},hideHints(){},badges(){return '';},bindHints(){},create(){return {reset(){sectionResets++;},editing:()=>false,payload:()=>({}),closeEditor(){}};}},
 SupplierCardFields:{create:()=>({reset(){},multipart:p=>p})},
 SupplierCardLookup:{create:()=>({reset(){lookupResets++;node('supplierRegistry').value='7';},cancel(){},validate(){}})},
 bootstrap:{Modal:{getOrCreateInstance:modalFor,getInstance:modalFor}},
 fetch:async(url)=>{
  calls.push(url);
  if(url.endsWith('/api/board'))return {ok:true,json:async()=>({ok:true,columns:[{id:1,name:'In arrivo'}],cards:[card],sections:[]})};
  if(hold)return new Promise(resolve=>pending=resolve);
  return {ok:!fail,status:fail?500:200,json:async()=>fail?{error:'Errore prova'}:{ok:true,has_more:!url.includes('page=2'),events:[{action:'Modifica <script>',actor:'Mario <img>',at:'2026-12-04T10:00:00+00:00',changes:{Note:{prima:'Prima',dopo:'Nuova <img>'}}}]}};
 }};
// Requesting a concrete card exercises the real openCard path without mocking it.
context.location.search='?card_id=1';context.location.href='https://example.invalid/supplier-orders/board?card_id=1';
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/supplier_board.js','utf8'),context);
const tick=()=>new Promise(resolve=>setImmediate(resolve));ready();await tick();
assert.doesNotMatch(node('supplierColumns').innerHTML,/supplier-lot-photos|lot-photo\.jpg/,'lot photos stay off the board cover');
assert.match(node('supplierCardLotPhotos').innerHTML,/lot-photo\.jpg/,'lot photos remain inside the opened card');
assert.equal(lookupResets,1);node('supplierCardNotes').value='Modifica non salvata';
node('supplierCardHistory').onclick();await tick();
assert.equal(node('supplierCardNotes').value,'Modifica non salvata');
assert.match(node('supplierHistoryEvents').innerHTML,/&lt;script&gt;/);assert.ok(!node('supplierHistoryEvents').innerHTML.includes('<img>'));
assert.equal(node('supplierHistoryMore').disabled,false);await node('supplierHistoryMore').onclick();
assert.ok(calls.at(-1).endsWith('page=2'));assert.equal(node('supplierHistoryMore').hidden,true);
modalFor(node('supplierHistoryModal')).hide();assert.equal(node('supplierCardNotes').value,'Modifica non salvata');
assert.equal(lookupResets,1);assert.equal(sectionResets,1);assert.equal(node('supplierCardSave').disabled,false);
fail=true;node('supplierCardHistory').onclick();await tick();assert.match(node('supplierHistoryError').textContent,/Errore prova/);
fail=false;await node('supplierHistoryMore').onclick();assert.match(node('supplierHistoryEvents').innerHTML,/Modifica/);
modalFor(node('supplierHistoryModal')).hide();hold=true;node('supplierCardHistory').onclick();await tick();
modalFor(node('supplierHistoryModal')).hide();pending({ok:true,json:async()=>({events:[{action:'STALE'}]})});await tick();
assert.ok(!node('supplierHistoryEvents').innerHTML.includes('STALE'));assert.equal(node('supplierHistoryMore').onclick,null);
console.log('PASS history UI: serial modals, unsaved values, pagination, escaping, error/retry, reopen, stale response cleanup');
