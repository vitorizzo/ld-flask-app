import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element{
 constructor(){this.value='';this.innerHTML='';this.hidden=true;this.textContent='';this.handlers={};this.attributes={};}
 addEventListener(name,fn){this.handlers[name]=fn;}setAttribute(name,value){this.attributes[name]=value;}focus(){}
}
const input=new Element(),results=new Element(),hint=new Element(),nodes={holidayCustomer:input,holidayCustomerResults:results,holidayCustomerHint:hint};
const timers=new Map();let sequence=0;
const context={window:{},document:{getElementById:id=>{assert.ok(nodes[id],`Unexpected field access: ${id}`);return nodes[id];}},setTimeout(fn){const id=++sequence;timers.set(id,fn);return id;},clearTimeout:id=>timers.delete(id),console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_customer.js','utf8'),context);
const pending=[];
const picker=context.window.HolidayCustomer.create({api:url=>new Promise((resolve,reject)=>pending.push({url,resolve,reject}))});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
const type=value=>{input.value=value;input.handlers.input();};
const flush=()=>{const entries=[...timers.values()];timers.clear();entries.forEach(fn=>fn());};
picker.reset(null);type('R');flush();assert.equal(pending.length,0);
type('Ro');flush();type('Rossi');flush();assert.equal(pending.length,2);
assert.match(pending[1].url,/kind=customer&compact=1&q=Rossi/);
pending[1].resolve({registries:[{id:7,display_name:'Rossi <img src=x>',source_code:'C7',city:'Roma'}]});await tick();
assert.ok(!results.innerHTML.includes('<img src=x>'));assert.equal(results.hidden,false);
pending[0].resolve({registries:[{id:9,display_name:'Risposta obsoleta'}]});await tick();assert.ok(!results.innerHTML.includes('obsoleta'));
results.handlers.click({target:{closest:()=>({dataset:{customerIndex:'0'}})}});
assert.equal(picker.payload().customer_id,7);assert.equal(input.value,'Rossi <img src=x>');assert.equal(results.hidden,true);picker.validate();
type('Testo senza selezione');assert.throws(()=>picker.validate(),/Seleziona il cliente/);
picker.reset({customer:'Nome precedente',customer_id:null});picker.validate();assert.equal(picker.dirty(),false);
type('Nuovo nome');flush();picker.cancel();pending.at(-1).resolve({registries:[{id:99,display_name:'Risposta dopo chiusura'}]});await tick();assert.equal(results.hidden,true);
picker.reset({customer:'Cliente collegato',customer_id:12,customer_code:'C12'});assert.equal(picker.payload().customer_id,12);assert.equal(picker.dirty(),false);
console.log('PASS customer lookup: registry query, debounce, stale responses, selection/validation, escaping, legacy names and close cleanup');
