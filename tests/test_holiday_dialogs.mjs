import fs from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const nodes=new Map(),instances=new Map();let visible=0,ended=0,allow=true;
const node=id=>{if(!nodes.has(id))nodes.set(id,{id,handlers:{},addEventListener(name,fn){this.handlers[name]=fn;}});return nodes.get(id);};
function instance(el){if(!instances.has(el))instances.set(el,{show(){visible++;assert.equal(visible,1,'Modal stacking');el.handlers['show.bs.modal']();el.handlers['shown.bs.modal']();},hide(){let blocked=false;el.handlers['hide.bs.modal']({preventDefault(){blocked=true;}});if(blocked)return;visible--;el.handlers['hidden.bs.modal']();}});return instances.get(el);}
const events=[];
const context={document:{getElementById:node,body:{appendChild(){},classList:{add(){},remove(){}}}},window:{},bootstrap:{Modal:{getOrCreateInstance:instance,getInstance:instance}},console};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/js/holiday_dialogs.js','utf8'),context);
const dialogs=context.window.HolidayDialogs.create({ids:{detail:'detail',general:'general',history:'history',proposal:'proposal'},canHide:()=>allow,onShown:name=>events.push('shown:'+name),onHidden:name=>events.push('hidden:'+name),onEnd:()=>ended++});
dialogs.open('detail');dialogs.open('general');assert.equal(dialogs.current(),'general');dialogs.back();assert.equal(dialogs.current(),'detail');
dialogs.open('history');dialogs.open('proposal');assert.equal(dialogs.current(),'proposal');
allow=false;dialogs.back();assert.equal(dialogs.current(),'proposal');assert.equal(visible,1);
allow=true;dialogs.back();assert.equal(dialogs.current(),'history');dialogs.back();assert.equal(dialogs.current(),'detail');dialogs.back();assert.equal(ended,1);assert.equal(visible,0);
dialogs.open('general');dialogs.replace('detail');dialogs.back();assert.equal(ended,2);assert.equal(visible,0);
assert.ok(events.indexOf('hidden:detail')<events.indexOf('shown:general'));
console.log('PASS serial dialogs: edit/return, history/editor/return, busy guard, create-to-detail replacement and no stacking');
