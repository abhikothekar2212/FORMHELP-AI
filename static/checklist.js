(()=>{
 const root=document.getElementById('checklistResult'); if(!root)return;
 const slug=root.dataset.service, track=root.dataset.track||'', title=root.dataset.title, baseKey='formhelp_checklist_v3_'+slug+'_'+track;
 const list=document.getElementById('documentList'), search=document.getElementById('documentSearch');
 const filters=[...document.querySelectorAll('.filter-tab')];
 let state={done:[],custom:[]};
 try{state={...state,...JSON.parse(localStorage.getItem(baseKey)||'{}')}}catch(_e){}
 if(!Array.isArray(state.done))state.done=[];if(!Array.isArray(state.custom))state.custom=[];
 const original=[...document.querySelectorAll('.document-check')];
 original.forEach(box=>{box.checked=state.done.includes(box.dataset.name);box.addEventListener('change',()=>{save();render()})});
 let activeFilter='all';
 function save(){state.done=original.filter(x=>x.checked).map(x=>x.dataset.name);try{localStorage.setItem(baseKey,JSON.stringify(state))}catch(_e){}}
 function makeCustom(item,index){const row=document.createElement('div');row.className='custom-row';const label=document.createElement('label');const box=document.createElement('input');box.type='checkbox';box.checked=!!item.done;box.addEventListener('change',()=>{item.done=box.checked;persistCustom();render()});const name=document.createElement('span');name.textContent=item.name;label.append(box,name);const remove=document.createElement('button');remove.type='button';remove.textContent='Remove';remove.setAttribute('aria-label','Remove '+item.name);remove.addEventListener('click',()=>{state.custom.splice(index,1);persistCustom();render()});row.append(label,remove);return row}
 function persistCustom(){try{localStorage.setItem(baseKey,JSON.stringify(state))}catch(_e){}}
 function render(){const customHost=document.getElementById('customDocumentList');customHost.replaceChildren();state.custom.forEach((item,i)=>customHost.append(makeCustom(item,i)));
  const baseDone=original.filter(x=>x.checked).length, customDone=state.custom.filter(x=>x.done).length,total=original.length+state.custom.length,done=baseDone+customDone,pct=total?Math.round(done/total*100):0;
  document.getElementById('progressText').textContent=`${done} of ${total} prepared`;document.getElementById('progressPercent').textContent=pct+'%';document.getElementById('progressBar').style.width=pct+'%';document.getElementById('progressHint').textContent=total&&done===total?'All items in this preparation list are checked. Verify the official requirements before submitting.':'Check off items as you prepare them. Your progress is saved in this browser.';
  document.getElementById('allCount').textContent=total;document.getElementById('pendingCount').textContent=total-done;document.getElementById('doneCount').textContent=done;
  const q=(search.value||'').trim().toLowerCase();original.forEach(box=>{const row=box.closest('.document-item'),isDone=box.checked,matchFilter=activeFilter==='all'||(activeFilter==='done'&&isDone)||(activeFilter==='pending'&&!isDone),matchText=row.dataset.name.includes(q);row.hidden=!(matchFilter&&matchText);row.classList.toggle('is-checked',isDone);row.querySelector('.document-status').textContent=isDone?'Prepared':'To prepare'});
  filters.forEach(btn=>btn.classList.toggle('active',btn.dataset.filter===activeFilter));
 }
 filters.forEach(btn=>btn.addEventListener('click',()=>{activeFilter=btn.dataset.filter;render()}));search.addEventListener('input',render);
 document.getElementById('customDocumentForm').addEventListener('submit',e=>{e.preventDefault();const input=document.getElementById('customDocumentName'),name=input.value.trim();if(!name)return;if(state.custom.some(x=>x.name.toLowerCase()===name.toLowerCase())){input.setCustomValidity('This reminder is already in your list.');input.reportValidity();return}input.setCustomValidity('');state.custom.push({name,done:false});input.value='';persistCustom();render()});
 document.getElementById('downloadChecklist').addEventListener('click',()=>{const lines=[title,'FORMHELP AI — Personal preparation checklist','',`Progress: ${original.filter(x=>x.checked).length+state.custom.filter(x=>x.done).length} of ${original.length+state.custom.length} prepared`,'','GUIDE DOCUMENTS',...original.map(x=>`${x.checked?'[x]':'[ ]'} ${x.dataset.name}`),'','MY ADDITIONAL REMINDERS',...state.custom.map(x=>`${x.done?'[x]':'[ ]'} ${x.name}`),'','IMPORTANT: Indicative preparation aid only. Verify the exact, current requirements with the official department.',`Official portal: ${document.querySelector('.official-button')?.href||''}`];const blob=new Blob([lines.join('\n')],{type:'text/plain;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=`${slug}-document-checklist.txt`;document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url)});
 render();
})();
