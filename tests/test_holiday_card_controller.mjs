import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const nodes=new Map();
class Element{
 constructor(id){this.id=id;this.html='';this.value='';this.checked=false;this.disabled=false;this.hidden=false;this.isConnected=true;this.handlers={};this.textContent='';this.classList={add(){},remove(){},toggle(){}};}
 set innerHTML(value){this.html=value;if(this.id==='holidayColumn')this.value=value.match(/value="(\d+)" selected/)?.[1]||value.match(/value="(\d+)"/)?.[1]||'';}
 get innerHTML(){return this.html;}
 addEventListener(type,fn){this.handlers[type]=fn;}querySelectorAll(){return [];}scrollIntoView(){}closest(){return null;}
}
const get=id=>{if(!nodes.has(id))nodes.set(id,new Element(id));return nodes.get(id);};
const document={getElementById:get,handlers:{},addEventListener(type,fn){this.handlers[type]=fn;},body:{appendChild(){},classList:{add(){},remove(){}}}};
let visible=null,selected=null,deliveryRows=[],sectionDirty=false,auditShown=0,auditHidden=0,card={id:1,title:'Pacchi dipendenti',customer:'Azienda Rossi',customer_id:21,customer_code:'C21',column_id:1,revision:1,phone:'',reference:'',holiday:'Natale',order_text:'',notes:'',deliveries:[],quantity:50,prepared_count:0,delivered_count:0,sections:[]};
const instances=new Map();
function instance(el){if(!instances.has(el))instances.set(el,{show(){assert.equal(visible,null);visible=el.id;el.handlers['show.bs.modal']?.();el.handlers['shown.bs.modal']?.();},hide(){let blocked=false;el.handlers['hide.bs.modal']?.({preventDefault(){blocked=true;}});if(blocked)return;visible=null;el.handlers['hidden.bs.modal']?.();}});return instances.get(el);}
const requests=[];
const context={window:{confirm:()=>true},document,console,structuredClone,matchMedia:()=>({matches:false}),
 bootstrap:{Modal:{getOrCreateInstance:instance,getInstance:instance}},
 fetch:async(url,options={})=>{if(!options.method)return {ok:true,json:async()=>({ok:true,columns:[{id:1,name:'In definizione'}],cards:[card],sections:[]})};const payload=JSON.parse(options.body);requests.push({url,method:options.method,payload});const {sections,...metadata}=payload;card={...card,...metadata,id:options.method==='POST'?2:card.id,revision:card.revision+1};return {ok:true,json:async()=>({ok:true,card})};},
 SupplierBoardSections:{disposeHints(){},hideHints(){},bindHints(){},badges(){return '';},create:()=>({reset(){sectionDirty=false;},closeEditor(){},dirty:()=>sectionDirty,editing:()=>false,payload:()=>({})})},
 HolidayColumns:{create(){}},HolidayDeliveryQueue:{render:()=>''},BoardCardHistory:{create:()=>({shown(){auditShown++;},hidden(){auditHidden++;}})},
 HolidayCustomer:{create:()=>({reset(c){selected=c?.customer_id??null;get('holidayCustomer').value=c?.customer||'';},cancel(){},payload:()=>({customer_id:selected,customer:get('holidayCustomer').value}),validate(){},dirty:()=>false})},
 HolidayFulfillment:{deliverySummary:()=>'',deliveriesEditor:()=>({reset(c){deliveryRows=c?.deliveries||[];},payload:()=>deliveryRows,dirty:()=>false})},
 HolidayWorkflow:{create:({getCard})=>({reset(){get('holidayWorkflow').innerHTML='Pacchi ordinati: '+getCard()?.quantity;},clear(){},isEditing:()=>false,cancelDraft(){},shown(){},hidden(){}})}
};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_dialogs.js','utf8'),context);context.HolidayDialogs=context.window.HolidayDialogs;
vm.runInContext(fs.readFileSync('static/js/holiday_orders.js','utf8'),context);document.handlers.DOMContentLoaded();await new Promise(r=>setImmediate(r));
const article={dataset:{card:'1'}};get('holidayColumns').onclick({target:{closest:s=>s==='[data-card]'?article:null}});
assert.equal(visible,'holidayModal');assert.equal(get('holidayModalTitle').textContent,'Pacchi dipendenti');assert.equal(get('holidayModalCustomer').textContent,'Azienda Rossi · C21');assert.match(get('holidayWorkflow').innerHTML,/Pacchi ordinati: 50/);
sectionDirty=true;get('holidayAuditOpen').onclick();assert.equal(visible,'holidayAuditModal');assert.equal(auditShown,1);instance(get('holidayAuditModal')).hide();assert.equal(visible,'holidayModal');assert.equal(auditHidden,1);assert.equal(sectionDirty,true);sectionDirty=false;
get('holidayEditCard').onclick();assert.equal(visible,'holidayGeneralModal');get('holidayTitle').value='Regali clienti';await get('holidayGeneralSave').onclick();
assert.equal(requests[0].method,'PUT');assert.equal(requests[0].payload.customer_id,21);assert.ok(!('sections' in requests[0].payload));assert.equal(visible,'holidayModal',get('holidayGeneralError').textContent);assert.equal(get('holidayModalTitle').textContent,'Regali clienti');
get('holidayEditCard').onclick();get('holidayTitle').value='Modifica scartata';instance(get('holidayGeneralModal')).hide();assert.equal(visible,'holidayModal');assert.equal(get('holidayModalTitle').textContent,'Regali clienti');assert.equal(requests.length,1);
await get('holidaySave').onclick();assert.deepEqual(Object.keys(requests[1].payload).sort(),['revision','sections']);assert.equal(visible,'holidayModal');
instance(get('holidayModal')).hide();get('holidayNew').onclick();assert.equal(visible,'holidayGeneralModal');get('holidayTitle').value='Pacchi dirigenti';selected=22;get('holidayCustomer').value='Cliente Alfa';await get('holidayGeneralSave').onclick();
assert.equal(requests.at(-1).method,'POST');assert.equal(visible,'holidayModal',get('holidayGeneralError').textContent);assert.equal(get('holidayModalTitle').textContent,'Pacchi dirigenti');assert.match(get('holidayModalCustomer').textContent,/Cliente Alfa/);
console.log('PASS card controller: title/customer header, separate edit modal, cancel, isolated section save and create-to-detail flow');
