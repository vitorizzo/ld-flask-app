import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element{
 constructor(){this.value='';this.innerHTML='';this.hidden=true;this.textContent='';this.handlers={};this.attributes={};}
 addEventListener(name,fn){this.handlers[name]=fn;}setAttribute(name,value){this.attributes[name]=value;}focus(){}
}
const nodes=Object.fromEntries(['supplierSearch','supplierRegistry','supplierSearchResults','supplierSearchHint','supplierClear'].map(id=>[id,new Element()]));
const timers=new Map();let sequence=0;
const context={window:{},document:{getElementById:id=>nodes[id]},setTimeout(fn){const id=++sequence;timers.set(id,fn);return id;},clearTimeout:id=>timers.delete(id)};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/supplier_card_lookup.js','utf8'),context);
const pending=[],picked=[];
const lookup=context.window.SupplierCardLookup.create({api:url=>new Promise((resolve,reject)=>pending.push({url,resolve,reject})),onSelect:item=>picked.push(item)});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const type=value=>{nodes.supplierSearch.value=value;nodes.supplierSearch.handlers.input();};
const flush=()=>{const entries=[...timers.values()];timers.clear();entries.forEach(fn=>fn());};
lookup.reset(null);type('R');flush();assert.equal(pending.length,0);
type('Ro');flush();type('Rossi');flush();assert.equal(pending.length,2);
assert.match(pending[1].url,/kind=supplier&compact=1&q=Rossi/);
pending[1].resolve({registries:[{id:7,display_name:'Rossi <img src=x>',source_code:'S7',city:'Roma'}]});await tick();
assert.ok(!nodes.supplierSearchResults.innerHTML.includes('<img src=x>'));assert.equal(nodes.supplierSearchResults.hidden,false);
pending[0].resolve({registries:[{id:9,display_name:'Obsoleta'}]});await tick();assert.ok(!nodes.supplierSearchResults.innerHTML.includes('Obsoleta'));
nodes.supplierSearchResults.handlers.click({target:{closest:()=>({dataset:{supplierResult:'0'}})}});
assert.equal(nodes.supplierRegistry.value,'7');assert.equal(picked.length,1);lookup.validate();
type('Modificato');assert.equal(nodes.supplierRegistry.value,'');assert.throws(()=>lookup.validate(),/Seleziona/);
flush();lookup.cancel();pending.at(-1).resolve({registries:[{id:99,display_name:'Dopo chiusura'}]});await tick();assert.equal(nodes.supplierSearchResults.hidden,true);
lookup.reset({supplier_id:12,supplier_name:'Collegato'});assert.equal(nodes.supplierRegistry.value,'12');lookup.validate();
nodes.supplierClear.onclick();assert.equal(nodes.supplierRegistry.value,'');assert.equal(nodes.supplierSearch.value,'');lookup.validate();
type('Errore');flush();pending.at(-1).reject(Error('Rete non disponibile'));await tick();assert.match(nodes.supplierSearchHint.textContent,/Rete/);
console.log('PASS supplier lookup: query, debounce, stale responses, selection, validation, escaping, reset, clear, errors');
