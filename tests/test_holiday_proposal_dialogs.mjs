import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
const feedback=()=>({textContent:'',setAttribute(){},classList:{toggle(){}},scrollIntoView(){}});
const values={'[data-draft-kind]':{value:'proposal'},'[data-draft-quantity]':{value:'50'},'[data-draft-budget]':{value:'70.00'},'[data-draft-note]':{value:'Nuova proposta'}};
const product={querySelector:s=>({value:{'[data-code]':'A','[data-description]':'Vino','[data-units]':'1'}[s]})};
const group={querySelector:s=>({value:s==='[data-group-label]'?'Dipendenti':'50'}),querySelectorAll:()=>[product]};
const editor={innerHTML:'',feedback:feedback(),querySelector:s=>s==='[data-workflow-error]'?editor.feedback:values[s],querySelectorAll:s=>s==='[data-group]'?[group]:[]};
const history={innerHTML:'',feedback:feedback(),querySelector:()=>history.feedback,querySelectorAll:()=>[]};
const root={innerHTML:'',handlers:{},feedback:feedback(),addEventListener(name,fn){this.handlers[name]=fn;},querySelector:()=>root.feedback,querySelectorAll:()=>[]};
const context={window:{confirm:()=>true},document:{getElementById:()=>root},console,structuredClone};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_fulfillment.js','utf8'),context);context.HolidayFulfillment=context.window.HolidayFulfillment;vm.runInContext(fs.readFileSync('static/js/holiday_workflow.js','utf8'),context);
const version=(id,kind)=>({id,kind,status:'draft',quantity:50,budget:'70.00',note:'',prepared_base:0,prepared:{},compositions:[{key:'1',label:'Dipendenti',quantity:50,products:[{code:'A',description:'Vino',units:'1'}]}]});
let card={id:1,revision:1,quantity:50,budget:'70.00',prepared_count:0,delivered_count:0,active_proposal_id:null,proposals:[version(1,'prototype'),version(2,'proposal')],deliveries:[]},busy=false,active=null,fail=true,backCount=0;
const calls=[],opened=[];
const ui=context.window.HolidayWorkflow.create({editorRoot:editor,historyRoot:history,getCard:()=>card,setCard:value=>card=value,metadataDirty:()=>false,isBusy:()=>busy,setBusy:value=>busy=value,
 openDialog(name,title){if(active)ui.hidden(active);active=name;ui.shown(name);opened.push({name,title});},
 backDialog(name,title){assert.equal(busy,false,'Return must happen after busy clears');backCount++;ui.hidden(active);active='history';ui.shown(active);assert.equal(title,'Storico proposte');},
 api:async(url,options)=>{calls.push(JSON.parse(options.body));if(fail)throw Error('Errore di salvataggio');return {card:{...card,revision:2,proposals:[...card.proposals,version(3,'proposal')]}};}});
function click(panel,attribute,value=''){
 const button={dataset:{[attribute.replace(/^data-/,'').replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]:value},textContent:'Azione',hasAttribute:name=>name===attribute,
  closest:selector=>selector==='[data-proposal-editor]'?(panel===editor?editor:null):selector==='[data-workflow-surface]'?panel:null};
 (panel===root?root.handlers.click:panel.onclick)({target:{closest:()=>button}});
}
const tick=()=>new Promise(resolve=>setImmediate(resolve));ui.reset();
assert.ok(!root.innerHTML.includes('holiday-proposal-history'));assert.ok(!root.innerHTML.includes('data-draft-quantity'));
click(root,'data-open-prototypes');assert.equal(opened.at(-1).title,'Prototipi');assert.match(history.innerHTML,/Prototipo #1/);assert.ok(!history.innerHTML.includes('Proposta #2'));
click(history,'data-copy-proposal','1');assert.equal(opened.at(-1).name,'proposal');assert.equal(history.onclick,null);assert.match(editor.innerHTML,/data-draft-quantity/);
click(editor,'data-save-proposal');await tick();assert.match(editor.feedback.textContent,/Errore di salvataggio/);assert.equal(ui.isEditing(),true);assert.equal(backCount,0);
fail=false;click(editor,'data-save-proposal');await tick();assert.equal(calls.at(-1).kind,'proposal');assert.equal(calls.at(-1).quantity,50);assert.equal(card.revision,2);assert.equal(ui.isEditing(),false);assert.equal(backCount,1);assert.equal(editor.onclick,null);assert.match(history.innerHTML,/Proposta #3/);
console.log('PASS proposal dialogs: separate prototype/history views, copy to editor, failure/retry, lifecycle handlers and return after save');
