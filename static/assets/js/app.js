
document.addEventListener('DOMContentLoaded',()=>{
 const side=document.querySelector('.orbit-sidebar');
 document.querySelectorAll('[data-sidebar-toggle]').forEach(b=>b.addEventListener('click',()=>side?.classList.toggle('show')));
 document.querySelectorAll('[data-global-search]').forEach(i=>i.addEventListener('input',()=>{
  const q=i.value.toLowerCase().trim();document.querySelectorAll('[data-searchable]').forEach(el=>el.classList.toggle('d-none',q&&!el.textContent.toLowerCase().includes(q)));
 }));
 document.querySelectorAll('[data-filter]').forEach(b=>b.addEventListener('click',()=>{
  document.querySelectorAll('[data-filter]').forEach(x=>x.classList.remove('active'));b.classList.add('active');
  document.querySelectorAll('[data-project-status]').forEach(r=>r.classList.toggle('d-none',b.dataset.filter!=='all'&&r.dataset.projectStatus!==b.dataset.filter));
 }));
 const form=document.querySelector('#taskForm');form?.addEventListener('submit',e=>{
  e.preventDefault();const title=document.querySelector('#taskTitle').value.trim(),col=document.querySelector('#taskColumn').value;
  if(!title)return;const target=document.querySelector(`[data-task-column="${col}"]`);if(target){const card=document.createElement('article');card.className='task';const h=document.createElement('h6');h.textContent=title;card.append(h);target.append(card);}
  bootstrap.Modal.getInstance(document.querySelector('#addTaskModal'))?.hide();form.reset();
 });
});
