import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
class Element{
 constructor(){this.innerHTML='';this.value='';this.disabled=false;this.handlers={};this.dataset={};this.style={};this.classList={toggle(){},contains(){return false;}};}
 querySelectorAll(selector){if(selector==='[data-edit-section]'){
  if(this.lastHtml!==this.innerHTML){this.lastHtml=this.innerHTML;this.buttons=[...this.innerHTML.matchAll(/data-edit-section="(\d+)"/g)].map(m=>Object.assign(new Element(),{dataset:{editSection:m[1]}}));}
  return this.buttons;
 }return [];}
 querySelector(){return null;}
 addEventListener(type,fn){this.handlers[type]=fn;}
 focus(){}scrollIntoView(){}setAttribute(){}removeAttribute(){}
}
const nodes=new Map(),reads=[];
const get=id=>{reads.push(id);if(!nodes.has(id))nodes.set(id,new Element());return nodes.get(id);};
const document={getElementById:get,addEventListener(){},body:{appendChild(el){el.parentElement=this;},classList:{add(){},remove(){}}},
 createElement(){let value='';return {set innerHTML(v){value=v;},get innerHTML(){return value;},get content(){return {childNodes:[],textContent:value.replace(/<[^>]*>/g,'')};}};}};
const context={document,window:{},Node:{COMMENT_NODE:8,ELEMENT_NODE:1},clearTimeout,setTimeout,bootstrap:{},console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/supplier_board_sections.js','utf8'),context);
const definitions=[{id:1,name:'Fatturazione'},{id:2,name:'Consegna'}];
const sections=context.window.SupplierBoardSections.create({api:()=>assert.fail('No catalog requests on holiday board'),getData:()=>({sections:definitions}),reload(){},configure:false,cardIds:{supplierCardModal:'holidayModal',supplierCardSave:'holidaySave',supplierCardArchive:'holidayArchive'}});
sections.reset({sections:[{section_id:1,content_html:'Dati fattura'}]});
assert.equal(sections.dirty(),false);assert.equal(get('holidaySave').disabled,false);assert.equal(sections.payload()['1'],'Dati fattura');
get('supplierCardSectionButtons').querySelectorAll('[data-edit-section]')[1].onclick();
assert.equal(sections.editing(),true);assert.equal(get('holidaySave').disabled,true);
get('supplierSectionEditor').innerHTML='Consegna venerdi';get('supplierSectionApply').onclick();
assert.equal(sections.editing(),false);assert.equal(sections.dirty(),true);assert.equal(sections.payload()['2'],'Consegna venerdi');assert.equal(get('holidaySave').disabled,false);
assert.ok(!reads.includes('supplierSectionsModal'));assert.ok(!reads.includes('supplierBadgeFill'));assert.ok(!reads.includes('supplierCardModal'));
sections.reset({sections:[]});assert.equal(sections.payload()['2'],'');assert.equal(sections.dirty(),false);
// The existing supplier board still initializes its full configurator by default.
const existing=context.window.SupplierBoardSections.create({api(){},getData:()=>({sections:definitions}),reload(){}});
existing.reset();assert.equal(typeof get('supplierSectionsConfigure').onclick,'function');assert.ok(reads.includes('supplierSectionsModal'));
const badge=context.window.SupplierBoardSections.badges;
const manual={section_id:1,name:'In attesa di prodotti',text:'Nota manuale',content_html:'Nota manuale'};
assert.equal(badge({sections:[manual],badge_sections:[]}), '');
assert.match(badge({sections:[manual]}),/In attesa di prodotti/);
assert.match(badge({sections:[],badge_sections:[manual]}),/In attesa di prodotti/);
console.log('PASS shared section editor: holiday control mapping, category text, dirty state, apply/reset, optional configurator and supplier defaults');
