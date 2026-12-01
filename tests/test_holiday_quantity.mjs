import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const feedback=()=>({textContent:'',setAttribute(){},classList:{toggle(){}},scrollIntoView(){}});
const values={'[data-quantity-direction]':{value:'add'},'[data-quantity-count]':{value:'1'},'[data-quantity-note]':{value:''}};
const preview={textContent:''},error=feedback();
const quantity={innerHTML:'',querySelector:s=>s==='[data-workflow-error]'?error:s==='[data-quantity-preview]'?preview:values[s],querySelectorAll:()=>[]};
const editor={innerHTML:'',querySelectorAll:()=>[]},history={innerHTML:'',querySelectorAll:()=>[]};
const root={innerHTML:'',handlers:{},addEventListener(name,fn){this.handlers[name]=fn;},querySelector:()=>error,querySelectorAll:()=>[]};
const context={window:{confirm:()=>true},document:{getElementById:()=>root},structuredClone,console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_fulfillment.js','utf8'),context);context.HolidayFulfillment=context.window.HolidayFulfillment;vm.runInContext(fs.readFileSync('static/js/holiday_workflow.js','utf8'),context);
const group=count=>({key:'1',label:'Dipendenti',type_key:'A',quantity:count,products:[{code:'A',description:'Vino A',units:'1'}]});
let card={id:1,revision:4,quantity:50,budget:'70.00',prepared_count:20,delivered_count:0,active_proposal_id:1,proposals:[{id:1,kind:'proposal',status:'approved',quantity:50,budget:'70.00',note:'',prepared_base:0,compositions:[group(50)],prepared:{'1':20}}],deliveries:[],supplies:[],supply_history:[]},busy=false,dirty=false,fail=true,backCount=0;
const calls=[],opened=[];
const ui=context.window.HolidayWorkflow.create({quantityRoot:quantity,editorRoot:editor,historyRoot:history,getCard:()=>card,setCard:value=>card=value,isBusy:()=>busy,setBusy:value=>busy=value,metadataDirty:()=>dirty,
 openDialog(name,title){opened.push({name,title});ui.shown(name);},backDialog(){assert.equal(busy,false);backCount++;ui.hidden('quantity');},
 api:async(url,options)=>{calls.push(JSON.parse(options.body));if(fail)throw Error('Consegne già assegnate');return {card:{...card,revision:5,quantity:55,active_proposal_id:2,proposals:[{...card.proposals[0],status:'superseded'},{...card.proposals[0],id:2,quantity:55,compositions:[group(35)],prepared:{},prepared_base:20}]}};}});
function click(panel,attribute,value=''){
 const button={dataset:{[attribute.replace(/^data-/,'').replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]:value},textContent:'Azione',hasAttribute:name=>name===attribute,closest:s=>s==='[data-workflow-surface]'?panel:null};
 (panel===root?root.handlers.click:panel.onclick)({target:{closest:()=>button}});
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));ui.reset();
dirty=true;click(root,'data-change-quantity','0');assert.equal(opened.length,0);assert.match(error.textContent,/Salva prima/);
dirty=false;click(root,'data-change-quantity','0');assert.equal(opened[0].name,'quantity');assert.match(quantity.innerHTML,/Modifica|Ordinati/);assert.equal(ui.quantityDirty(),false);
values['[data-quantity-direction]'].value='remove';quantity.oninput();assert.match(preview.textContent,/50 → 49/);
values['[data-quantity-count]'].value='31';click(quantity,'data-save-quantity');assert.equal(calls.length,0);assert.match(error.textContent,/massimo 30/);
values['[data-quantity-direction]'].value='add';
values['[data-quantity-count]'].value='5';quantity.oninput();assert.match(preview.textContent,/50 → 55/);assert.equal(ui.quantityDirty(),true);
click(quantity,'data-save-quantity');await tick();assert.equal(calls[0].action,'quantity');assert.equal(calls[0].quantity,5);assert.equal(calls[0].proposal_id,1);assert.equal(calls[0].composition_key,'1');assert.equal(calls[0].revision,4);assert.match(error.textContent,/Consegne/);assert.equal(backCount,0);assert.equal(values['[data-quantity-count]'].value,'5');
fail=false;click(quantity,'data-save-quantity');await tick();assert.equal(card.quantity,55);assert.match(root.innerHTML,/55 × Dipendenti/);assert.match(root.innerHTML,/Preparate 20 di 55/);assert.equal(backCount,1);assert.equal(quantity.onclick,null);assert.equal(ui.quantityDirty(),false);
click(root,'data-change-quantity','0');values['[data-quantity-count]'].value='0';click(quantity,'data-save-quantity');assert.match(error.textContent,/numero intero/);assert.equal(calls.length,2);
click(quantity,'data-cancel-quantity');assert.equal(backCount,2);
console.log('PASS package quantity dialog: row targeting, add/remove form, preview, dirty/error/retry, revision payload, merged totals and close lifecycle');
