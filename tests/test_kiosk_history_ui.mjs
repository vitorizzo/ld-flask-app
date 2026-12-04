import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
class Element{
 constructor(){this.handlers={};this.hidden=false;this.bodyText='Dati non resettati';}
 addEventListener(name,fn,opts){(this.handlers[name]??=[]).push({fn,once:opts?.once});}
 emit(name){const entries=[...(this.handlers[name]||[])];this.handlers[name]=(this.handlers[name]||[]).filter(e=>!e.once);entries.forEach(e=>e.fn());}
 querySelector(){return null;}
}
const nodes=new Map(),get=id=>{if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
let visible='orderModal',shown=0,hidden=0,historyUrl;
const instances=new Map();function modal(el){if(!instances.has(el))instances.set(el,{show(){assert.equal(visible,null);visible=el===get('orderModal')?'orderModal':'customerHistoryModal';el.emit('show.bs.modal');el.emit('shown.bs.modal');},hide(){visible=null;el.emit('hidden.bs.modal');}});return instances.get(el);}
const source=fs.readFileSync('static/js/kiosk_overview.js','utf8');const fn=source.slice(source.indexOf('  function setupCardHistory'),source.indexOf('  const API_ALL'));
const context={document:{body:{appendChild(){},classList:{add(){},remove(){}}}},window:{bootstrap:{Modal:{getOrCreateInstance:modal}},BoardCardHistory:{create:({url})=>({shown(){shown++;historyUrl=url();},hidden(){hidden++;}})}},get};
vm.createContext(context);const controls=vm.runInContext(`(()=>{const $=selector=>get(selector.slice(1));let historyIds=[],customerHistoryOpen=false,orderModalRequest=0;${fn};setupCardHistory();return {setIds(ids){historyIds=ids;},ids:()=>historyIds};})()`,context);
controls.setIds([1,2]);get('customerHistoryOpen').onclick();assert.equal(visible,'customerHistoryModal');assert.equal(historyUrl,'/kiosk/api/order-history?ids=1,2');assert.equal(shown,1);
modal(get('customerHistoryModal')).hide();assert.equal(visible,'orderModal');assert.equal(hidden,1);assert.equal(get('orderModal').bodyText,'Dati non resettati');
get('customerHistoryOpen').onclick();assert.equal(shown,2);modal(get('customerHistoryModal')).hide();modal(get('orderModal')).hide();assert.equal(controls.ids().length,0);assert.equal(get('customerHistoryOpen').hidden,true);
console.log('PASS customer history: grouped ids, serial Bootstrap modals, return preserves detail, reopen and final cleanup');
