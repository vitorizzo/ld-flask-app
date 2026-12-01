/* Serial Bootstrap dialogs: detail -> edit/history -> proposal; no stacked backdrops. */
window.HolidayDialogs={create({ids,canHide=()=>true,onShown=()=>{},onHidden=()=>{},onEnd=()=>{}}){
 let active=null,pending=null,transition=false;const stack=[];
 const nodes=Object.fromEntries(Object.entries(ids).map(([name,id])=>[name,document.getElementById(id)]));
 function display(name){active=name;bootstrap.Modal.getOrCreateInstance(nodes[name]).show();}
 for(const [name,node] of Object.entries(nodes)){
  document.body.appendChild(node);
  node.addEventListener('show.bs.modal',()=>document.body.classList.add('holiday-modal-open'));
  node.addEventListener('shown.bs.modal',()=>{transition=false;onShown(name);});
  node.addEventListener('hide.bs.modal',event=>{if(!canHide(name)){event.preventDefault();pending=null;transition=false;}else transition=true;});
  node.addEventListener('hidden.bs.modal',()=>{
   document.body.classList.remove('holiday-modal-open');onHidden(name);
   const next=pending;pending=null;
   if(next){if(next.push)stack.push(name);active=null;display(next.name);}
   else if(stack.length){active=null;display(stack.pop());}
   else{active=null;transition=false;onEnd();}
  });
 }
 return {current:()=>active,open(name){if(transition||active===name)return;if(!active){transition=true;display(name);}else{pending={name,push:true};bootstrap.Modal.getInstance(nodes[active]).hide();}},
  back(){if(!active||transition)return;bootstrap.Modal.getInstance(nodes[active]).hide();},
  replace(name){if(transition)return;stack.length=0;if(!active){transition=true;display(name);}else{pending={name,push:false};bootstrap.Modal.getInstance(nodes[active]).hide();}}};
}};
