import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const key='abc123',bottom={textContent:''};
let row,busy=false,dirty=false,card,resolveRequest,rejectRequest;
const calls=[];
function makeRow(){
 const feedback={textContent:'',scrolls:0,setAttribute(){},classList:{toggle(){}},scrollIntoView(){this.scrolls++;}};
 const fields=Object.fromEntries(Object.entries({'data-supply-from':'unverified','data-supply-to':'to_order','data-supply-quantity':'5','data-replacement-code':'','data-replacement-description':''}).map(([name,value])=>[name,{value,disabled:false,isConnected:true}]));
 const result={open:false,feedback,fields,querySelector(selector){return selector==='[data-supply-feedback]'?feedback:fields[selector.slice(1,-1)];}};
 result.button={dataset:{moveSupply:key},textContent:'Registra passaggio dei pezzi',disabled:false,isConnected:true,
  hasAttribute:name=>name==='data-move-supply',closest:selector=>selector==='[data-supply-row]'?result:null};
 return result;
}
const root={handlers:{},html:'',addEventListener(name,fn){this.handlers[name]=fn;},
 set innerHTML(value){if(row){row.button.isConnected=false;Object.values(row.fields).forEach(f=>f.isConnected=false);}this.html=value;row=makeRow();},get innerHTML(){return this.html;},
 querySelector(selector){return selector.startsWith('[data-supply-row=')?row:bottom;},
 querySelectorAll(){return [row.button,...Object.values(row.fields)];}};
const context={window:{confirm:()=>true},document:{getElementById:()=>root},structuredClone,console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_fulfillment.js','utf8'),context);context.HolidayFulfillment=context.window.HolidayFulfillment;
vm.runInContext(fs.readFileSync(process.env.HOLIDAY_WORKFLOW_SOURCE||'static/js/holiday_workflow.js','utf8'),context);
card={id:1,revision:4,quantity:20,budget:'10.00',prepared_count:0,delivered_count:0,is_archived:false,active_proposal_id:1,
 proposals:[{id:1,kind:'proposal',status:'approved',quantity:20,budget:'10.00',note:'',prepared_base:0,prepared:{},compositions:[{key:'1',label:'Pacco',quantity:20,products:[{code:'A',description:'Torrone',units:'1'}]}]}],
 supplies:[{key,description:'Torrone',code:'A',total:'20',packed:'0',remaining:'20',unverified:'20',missing:'20',ready:'0',buckets:[]}],supply_history:[],deliveries:[]};
const panel=()=>({innerHTML:'',querySelectorAll(){return [];}});
const ui=context.window.HolidayWorkflow.create({editorRoot:panel(),historyRoot:panel(),getCard:()=>card,setCard:value=>card=value,metadataDirty:()=>dirty,isBusy:()=>busy,setBusy:value=>busy=value,
 api:async(url,options)=>{calls.push(JSON.parse(options.body));return new Promise((resolve,reject)=>{resolveRequest=resolve;rejectRequest=reject;});}});
const click=()=>root.handlers.click({target:{closest:()=>row.button}}),tick=()=>new Promise(resolve=>setImmediate(resolve));
ui.reset();dirty=true;click();assert.equal(calls.length,0);assert.match(row.feedback.textContent,/Salva prima/);assert.ok(row.open);assert.ok(row.feedback.scrolls>0);
dirty=false;row.fields['data-supply-to'].value='unverified';click();assert.equal(calls.length,0);assert.match(row.feedback.textContent,/stato di destinazione diverso/);
row.fields['data-supply-to'].value='replaced';click();assert.equal(calls.length,0);assert.match(row.feedback.textContent,/prodotto sostitutivo/);
row.fields['data-supply-to'].value='to_order';click();assert.equal(calls.length,1);assert.equal(calls[0].action,'supply');assert.equal(calls[0].quantity,'5');assert.equal(calls[0].revision,4);
assert.equal(row.button.textContent,'Registrazione…');assert.equal(row.button.disabled,true);assert.match(row.feedback.textContent,/in corso/);
rejectRequest(Error('La quantità supera i pezzi presenti.'));await tick();assert.match(row.feedback.textContent,/supera/);assert.equal(row.fields['data-supply-quantity'].value,'5');assert.equal(row.button.disabled,false);assert.equal(row.button.textContent,'Registra passaggio dei pezzi');
click();resolveRequest({card:{...card,revision:5,supplies:[{...card.supplies[0],unverified:'15',buckets:[{key:'to_order',status:'to_order',quantity:'5'}]}]}});await tick();
assert.equal(card.revision,5);assert.equal(calls.length,2);assert.ok(row.open);assert.match(row.feedback.textContent,/Passaggio registrato/);assert.ok(row.feedback.scrolls>0);assert.equal(busy,false);assert.equal(row.button.disabled,false);
console.log('PASS actual delegated supply click: visible dirty/validation/API errors, pending state, retry, updated quantities and reopened product');
