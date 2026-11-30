import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const nodes=new Map();
class Element{
 constructor(id){this.id=id;this.html='';this.handlers={};this.disabled=false;this.textContent='';this.value='';this.dataset={};}
 set innerHTML(value){this.html=value;this.rows=[...value.matchAll(/data-column-row="(\d+)">([\s\S]*?)(?=<div class="holiday-column-row"|$)/g)].map(([,index,body])=>{
  const name={value:body.match(/data-column-name[^>]*value="([^"]*)"/)[1],focus(){},scrollIntoView(){}},terminal={checked:/data-column-terminal checked/.test(body)};
  return {querySelector:s=>s==='[data-column-name]'?name:terminal};
 });}
 get innerHTML(){return this.html;}
 querySelectorAll(selector){
  if(selector==='[data-column-row]')return this.rows||[];
  if(selector==='[data-column-name]')return (this.rows||[]).map(r=>r.querySelector('[data-column-name]'));
  if(selector==='button,input')return [get('holidayColumnAdd'),get('holidayColumnsSave')];
  return [];
 }
 addEventListener(name,fn){this.handlers[name]=fn;}
 fire(name){let prevented=false;this.handlers[name]?.({preventDefault(){prevented=true;}});return prevented;}
}
const get=id=>{if(!nodes.has(id))nodes.set(id,new Element(id));return nodes.get(id);};
const document={getElementById:get,body:{appendChild(){},classList:{add(){},remove(){}}}};
const modal=get('holidayColumnsModal'),instance={show(){modal.fire('show.bs.modal');modal.fire('shown.bs.modal');},hide(){if(!modal.fire('hide.bs.modal'))modal.fire('hidden.bs.modal');}};
const context={document,window:{},bootstrap:{Modal:{getOrCreateInstance:()=>instance,getInstance:()=>instance}},console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_columns.js','utf8'),context);
const calls=[];let fail=true,reloads=0,pending=null;
const config={revision:'old',columns:[{id:1,name:'In definizione',is_terminal:false,card_count:1},{id:2,name:'Pronti',is_terminal:false,card_count:0}]};
context.window.HolidayColumns.create({reload:async()=>reloads++,api:async(url,options={})=>{
 if(!options.method){if(pending)return pending;return structuredClone(config);}
 calls.push(JSON.parse(options.body));if(fail)throw Error('Errore di prova');return {};
}});
const tick=()=>new Promise(resolve=>setImmediate(resolve));
get('holidayConfigureColumns').onclick();await tick();
assert.equal(get('holidayColumnsSave').disabled,false);assert.equal(get('holidayColumnRows').rows.length,2);
get('holidayColumnRows').onclick({target:{closest:()=>({dataset:{colRemove:'0'}})}});assert.equal(get('holidayColumnRows').rows.length,2);
get('holidayColumnRows').onclick({target:{closest:()=>({dataset:{colRemove:'1'}})}});assert.equal(get('holidayColumnRows').rows.length,1);
get('holidayColumnAdd').onclick();const rows=get('holidayColumnRows').rows;rows[1].querySelector('[data-column-name]').value='Annullati';rows[1].querySelector('[data-column-terminal]').checked=true;
await get('holidayColumnsSave').onclick();
assert.equal(get('holidayColumnsError').textContent,'Errore di prova');assert.equal(get('holidayColumnsSave').disabled,false);
assert.equal(calls[0].columns[1].name,'Annullati');assert.equal(calls[0].columns[1].is_terminal,true);assert.deepEqual(calls[0].deleted_ids,[2]);
fail=false;await get('holidayColumnsSave').onclick();assert.equal(reloads,1);assert.equal(get('holidayColumnsSave').onclick,null);
get('holidayConfigureColumns').onclick();await tick();assert.equal(typeof get('holidayColumnsSave').onclick,'function');assert.equal(get('holidayColumnsSave').disabled,false);assert.equal(get('holidayColumnsError').textContent,'');
instance.hide();let resolve;pending=new Promise(r=>resolve=r);get('holidayConfigureColumns').onclick();instance.hide();resolve(structuredClone(config));await tick();assert.equal(get('holidayColumnsSave').onclick,null);assert.equal(get('holidayColumnRows').rows.length,0);
console.log('PASS holiday column controller: occupied protection, deferred deletion, payload, retry, reopen and obsolete load');
