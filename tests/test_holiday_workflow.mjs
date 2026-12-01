import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const editor={innerHTML:'',querySelectorAll(){return [];}}, history={innerHTML:'',querySelectorAll(){return [];}}, error={textContent:''};
const controls=[{disabled:false,isConnected:true},{disabled:true,isConnected:true}];
const root={innerHTML:'',handlers:{},addEventListener(name,fn){this.handlers[name]=fn;},
 querySelector(selector){return selector==='[data-proposal-editor]'?editor:error;},querySelectorAll(){return controls;}};
const counts={holidayPack1:{value:'5'},holidayDeliver1:{value:'3'}};
const context={window:{confirm:()=>true},document:{getElementById:id=>id==='holidayWorkflow'?root:counts[id]},structuredClone,console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_fulfillment.js','utf8'),context);context.HolidayFulfillment=context.window.HolidayFulfillment;vm.runInContext(fs.readFileSync('static/js/holiday_workflow.js','utf8'),context);
let card={id:1,revision:4,quantity:50,budget:'70.00',prepared_count:30,delivered_count:10,is_archived:false,active_proposal_id:1,deliveries:[{id:1,place:'Magazzino',quantity:50,method:'pickup',requested_date:'2026-12-20',delivered_count:10}],
 proposals:[{id:1,kind:'proposal',status:'approved',quantity:50,budget:'70.00',note:'',prepared_base:0,prepared:{'1':30},compositions:[{key:'1',label:'Originale',quantity:50,products:[{code:'A',description:'Vino <img src=x onerror=alert(1)>',units:'1'}]}]}],
 requirements:[{code:'A',description:'Vino A',total:'50',packed:'30',remaining:'20'}]};
let busy=false,dirty=false,fail=true;
const calls=[];
const ui=context.window.HolidayWorkflow.create({editorRoot:editor,historyRoot:history,getCard:()=>card,setCard:value=>card=value,isBusy:()=>busy,setBusy:value=>busy=value,metadataDirty:()=>dirty,
 api:async(url,options)=>{calls.push({url,payload:JSON.parse(options.body)});if(fail)throw Error('Riprova');return {card:{...card,revision:5,prepared_count:35}};}});
const click=(attribute,value='')=>{const button={dataset:{[attribute.replace(/^data-/,'').replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]:value},hasAttribute:name=>name===attribute,closest:()=>null};root.handlers.click({target:{closest:()=>button}});};
const tick=()=>new Promise(resolve=>setImmediate(resolve));
ui.reset();assert.match(root.innerHTML,/Preparate 30 di 50/);assert.match(root.innerHTML,/Consegnate 10 di 50/);
assert.ok(!root.innerHTML.includes('<img src=x'));assert.ok(history.innerHTML.includes('&lt;img'));
dirty=true;click('data-new-proposal');assert.match(error.textContent,/Salva prima/);assert.equal(ui.isEditing(),false);
dirty=false;click('data-new-proposal');assert.equal(ui.isEditing(),true);assert.match(editor.innerHTML,/value="20"/);assert.match(editor.innerHTML,/value="variation" selected/);
ui.reset();assert.equal(ui.isEditing(),false);
click('data-pack','1');await tick();assert.equal(calls[0].payload.kind,'prepared');assert.equal(calls[0].payload.quantity,5);assert.equal(calls[0].payload.revision,4);
assert.equal(busy,false);assert.equal(controls[0].disabled,false);assert.equal(controls[1].disabled,true);assert.equal(error.textContent,'Riprova');
fail=false;click('data-pack','1');await tick();assert.equal(card.prepared_count,35);assert.match(root.innerHTML,/Preparate 35 di 50/);assert.equal(busy,false);
click('data-deliver-plan','1');await tick();assert.equal(calls.at(-1).payload.kind,'delivered');assert.equal(calls.at(-1).payload.delivery_id,1);assert.equal(calls.at(-1).payload.quantity,3);
ui.clear();assert.equal(root.innerHTML,'');assert.equal(ui.isEditing(),false);
console.log('PASS holiday workflow: counters, escaping, remainder, dirty metadata, progress payloads, error recovery, disabled controls and cleanup');
