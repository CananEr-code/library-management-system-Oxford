"use strict";
let data, page="dashboard", memberId=null, filter={q:"",category:"",availability:"",loans:"active"};
const content=document.querySelector("#content"), dialog=document.querySelector("#dialog");
const pounds=c=>new Intl.NumberFormat("en-GB",{style:"currency",currency:"GBP"}).format(c/100);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const badge=(label,kind="")=>`<span class="badge ${kind}">${esc(label)}</span>`;
const action=(label,name,id,kind="")=>`<button class="small ${kind}" data-action="${name}" data-id="${id}">${label}</button>`;
const selectOption=(value,label,selected=false)=>`<option value="${esc(value)}"${selected?" selected":""}>${esc(label)}</option>`;
const head=(title,desc,button="")=>`<div class="page-head"><div><h1>${title}</h1><p class="muted">${desc}</p></div>${button}</div>`;
const table=(cols,rows,empty="No records found.")=>`<div class="table-wrap"><table><thead><tr>${cols.map(x=>`<th scope="col">${x}</th>`).join("")}</tr></thead><tbody>${rows.length?rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join("")}</tr>`).join(""):`<tr><td class="empty" colspan="${cols.length}">${empty}</td></tr>`}</tbody></table></div>`;
const panel=(title,html,extra="")=>`<section class="panel">${title?`<div class="panel-heading"><h2>${title}</h2>${extra}</div>`:""}${html}</section>`;
const memberName=id=>data.members.find(m=>m.id===id)?.name||"Unknown";
const active=()=>data.loans.filter(l=>!l.returned);
const outstanding=()=>data.loans.filter(l=>l.returned&&l.assessed_cents>0&&!l.paid);
const loanStatus=l=>l.returned?badge("Returned","neutral"):l.late_days?badge(`${l.late_days}d overdue`,"bad"):l.due===data.today?badge("Due today","warn"):badge("On loan");
const loanRows=ls=>ls.map(l=>[
  `<strong>${esc(l.title)}</strong><small>${esc(l.barcode)} · Loan #${l.id}</small>`,
  esc(l.name),esc(l.borrowed),esc(l.due),loanStatus(l),
  l.returned?esc(l.returned):l.late_days?pounds(l.estimated_cents)+" est.":"—",
  l.returned?"—":`<div class="actions">${action("Return","return",l.id)}${action("Renew","renew",l.id)}</div>`
]);
const loanTable=ls=>table(["Book / copy","Member","Borrowed","Due","Status","Returned / est. fine","Actions"],loanRows(ls));
const holdTable=hs=>table(["Title","Member","Placed","Queue position","Status","Actions"],hs.map(h=>[
  `<strong>${esc(h.title)}</strong>`,esc(memberName(h.member_id)),esc(h.placed),h.position,
  h.ready?badge("Ready to collect"):badge("Waiting","warn"),
  `<div class="actions">${h.ready?action("Collect","collect",h.id):""}${action("Cancel","cancel",h.id,"danger")}</div>`
]));
const fineTable=ls=>table(["Member","Title","Returned","Days late","Fine","Status","Action"],ls.map(l=>[
  esc(l.name),esc(l.title),esc(l.returned),l.late_days,pounds(l.assessed_cents),
  l.paid?badge("Settled"):badge("Unpaid","bad"),l.paid?"—":action("Record settlement","settle",l.id)
]));
const stat=(label,value,note,alert=false)=>`<div class="stat"><div class="label">${label}</div><div class="value ${alert?"alert":""}">${value}</div><div class="label">${note}</div></div>`;
function dashboard(){
  const loans=active(), overdue=loans.filter(l=>l.late_days), due=loans.filter(l=>l.due===data.today);
  return head("Library overview","Monitor circulation and today's priorities.",'<button class="primary" data-page="catalog">Find a book</button>')+
    `<div class="stats">${stat("Catalog titles",data.titles.length,`${data.titles.reduce((s,t)=>s+t.total,0)} physical copies`)}
    ${stat("Active loans",loans.length,`${due.length} due today`)}${stat("Overdue loans",overdue.length,"Require follow-up",overdue.length>0)}
    ${stat("Outstanding fines",pounds(outstanding().reduce((s,l)=>s+l.assessed_cents,0)),"Assessed, unpaid")}</div>`+
    panel("Overdue & due today",loanTable([...overdue,...due]),'<button class="small" data-page="loans">All loans</button>')+
    panel("Reservation queue",holdTable(data.holds),'<button class="small" data-page="holds">All reservations</button>')+
    panel("Lending policy",'<div class="rules"><span class="rule"><strong>14 days</strong> loan period</span><span class="rule"><strong>4 books</strong> per member</span><span class="rule"><strong>1 renewal</strong> of 14 days</span><span class="rule"><strong>£0.50/day</strong> late fee · £20 cap</span><span class="rule"><strong>£10+</strong> unpaid fees blocks checkout</span></div>');
}
function catalog(){
  const categories=[...new Set(data.titles.map(t=>t.category))].sort();
  return head("Book catalog","Search by title, author, ISBN, shelf or subject. See which copies can be borrowed.",'<button class="primary" data-action="add-title">Add title</button>')+
    `<div class="filters"><input aria-label="Search catalog" id="query" placeholder="Search title, author, ISBN…" value="${esc(filter.q)}">
    <select id="category" aria-label="Category">${selectOption("","All categories")}${categories.map(c=>selectOption(c,c,c===filter.category)).join("")}</select>
    <select id="availability" aria-label="Availability">${selectOption("","All availability")}${selectOption("available","Available now",filter.availability==="available")}${selectOption("unavailable","Unavailable / reserved",filter.availability==="unavailable")}</select></div>
    <div id="catalog-results">${catalogResults()}</div>`;
}
function catalogResults(){
  const q=filter.q.trim().toLowerCase();
  const items=data.titles.filter(t=>([t.title,t.author,t.isbn,t.category,t.shelf].join(" ").toLowerCase().includes(q))&&(!filter.category||t.category===filter.category)&&(!filter.availability||(filter.availability==="available"?t.available>0:t.available===0)));
  return panel(`${items.length} ${items.length===1?"title":"titles"}`,table(["Title / author","ISBN","Category / shelf","Availability","Reservations","Actions"],items.map(t=>[
    `<strong>${esc(t.title)}</strong><small>${esc(t.author)}</small>`,esc(t.isbn),`${esc(t.category)}<small>Shelf ${esc(t.shelf)}</small>`,
    `${t.available?badge(t.available+" available"):badge(t.free?"Reserved":"On loan","warn")}<small>${t.free} free of ${t.total} copies</small>`,
    t.waiting,`<div class="actions">${action("Borrow","borrow",t.id)}${action("Reserve","reserve",t.id)}</div>`
  ]),"No titles match your search."));
}
function members(){
  const selected=data.members.find(m=>m.id===memberId);
  let detail="";
  if(selected){
    const loans=data.loans.filter(l=>l.member_id===selected.id);
    detail=panel(`Account · ${esc(selected.name)}`,`<div class="rules"><span class="rule">Member #${selected.id}</span><span class="rule">${esc(selected.email)}</span><span class="rule">Balance: <strong>${pounds(selected.balance_cents)}</strong></span></div>`+loanTable(loans),'<button class="small" data-action="close-member">Close account</button>')+
      panel("Member reservations",holdTable(data.holds.filter(h=>h.member_id===memberId)))+
      panel("Fine history",fineTable(loans.filter(l=>l.assessed_cents>0)));
  }
  return head("Members","Register a member and review their borrowing history, reservations and fines.",'<button class="primary" data-action="add-member">Register member</button>')+detail+
    panel("Member directory",table(["Member","Contact","Active loans","Overdue","Balance","Account"],data.members.map(m=>[
      `<strong>${esc(m.name)}</strong><small>Member #${m.id}</small>`,esc(m.email),active().filter(l=>l.member_id===m.id).length,
      active().filter(l=>l.member_id===m.id&&l.late_days).length,pounds(m.balance_cents),action("View account","member",m.id)
    ])));
}
function render(){
  document.querySelectorAll("nav button").forEach(b=>{b.classList.toggle("selected",b.dataset.page===page);if(b.dataset.page===page)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current");});
  document.querySelector("#today").textContent=new Date(data.today+"T12:00:00").toLocaleDateString("en-GB",{dateStyle:"long"});
  if(page==="dashboard")content.innerHTML=dashboard();
  if(page==="catalog")content.innerHTML=catalog();
  if(page==="members")content.innerHTML=members();
  if(page==="loans")content.innerHTML=head("Loans & returns","Check due dates, renew eligible loans and process returns.")+
    `<div class="filters"><select id="loan-filter" aria-label="Loan status">${[["active","Active loans"],["overdue","Overdue"],["history","Returned history"],["all","All records"]].map(([v,l])=>selectOption(v,l,filter.loans===v)).join("")}</select></div>`+
    panel("Circulation records",loanTable(data.loans.filter(l=>filter.loans==="all"||(filter.loans==="active"&&!l.returned)||(filter.loans==="overdue"&&!l.returned&&l.late_days)||(filter.loans==="history"&&l.returned))));
  if(page==="holds")content.innerHTML=head("Reservations","Returned copies are offered in first-come, first-served order.")+panel("Active reservation queue",holdTable(data.holds));
  if(page==="fines")content.innerHTML=head("Fines","Late fees are assessed on return. Record settlements made outside the demo.")+
    `<div class="stats">${stat("Unpaid assessed",pounds(outstanding().reduce((s,l)=>s+l.assessed_cents,0)),"Across returned books")}${stat("Estimated active fines",pounds(active().reduce((s,l)=>s+l.estimated_cents,0)),"Not yet assessed")}</div>`+
    panel("Fine ledger",fineTable(data.loans.filter(l=>l.assessed_cents>0)));
}
async function request(path,payload){
  const res=await fetch(path,payload===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
  const value=await res.json();
  if(!res.ok)throw Error(value.error||"Request failed.");
  return value;
}
async function refresh(){data=await request("/api/state");render();}
let noticeTimer;
function notify(message,error=false){
  const n=document.querySelector("#notice");n.hidden=false;n.textContent=message;n.className=error?"notice-error":"";
  clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>{n.hidden=true;},5500);
}
const inputField=(name,label,type="text",value="")=>`<div class="field"><label for="field-${name}">${label}</label><input id="field-${name}" name="${name}" type="${type}" value="${esc(value)}" required ${type==="number"?'min="1" max="20"':'maxlength="200"'}></div>`;
const memberField=()=>`<div class="field"><label for="field-member_id">Member</label><select required name="member_id" id="field-member_id"><option value="">Select a member</option>${data.members.map(m=>selectOption(m.id,m.name+" · #"+m.id)).join("")}</select></div>`;
let pending;
function modal(title,message,fields,endpoint,base,label){
  pending={endpoint,base,label};
  document.querySelector("#dialog-title").textContent=title;
  document.querySelector("#dialog-text").textContent=message;
  document.querySelector("#fields").innerHTML=fields;
  document.querySelector("#form-error").textContent="";
  document.querySelector("#submit-label").textContent=label;
  dialog.showModal();
}
function handleAction(name,id){
  const title=data.titles.find(t=>t.id===id),loan=data.loans.find(l=>l.id===id),hold=data.holds.find(h=>h.id===id);
  if(name==="add-title")modal("Add catalog title","Create a title and its individual physical copies.",inputField("title","Title")+inputField("author","Author")+inputField("isbn","ISBN / catalog identifier")+inputField("category","Category")+inputField("shelf","Shelf location")+inputField("copies","Number of copies","number","1"),"titles",{},"Add title");
  if(name==="add-member")modal("Register member","Use fictional contact information for this local demo.",inputField("name","Full name")+inputField("email","Email","email"),"members",{},"Register");
  if(name==="borrow"||name==="reserve")modal(name==="borrow"?"Borrow book":"Reserve book",title.title+" · "+(name==="borrow"?"14-day loan. Availability and member eligibility are checked.":"Place member in the title's reservation queue."),memberField(),name==="borrow"?"checkout":"reserve",{title_id:id},name==="borrow"?"Check out":"Reserve");
  if(name==="return")modal("Return book",loan.title+" · "+(loan.late_days?`${loan.late_days} days overdue; assessed fee will be ${pounds(loan.estimated_cents)} if returned today.`:"No late fee if returned today.")+" Any waiting reservation may become ready.","","return",{loan_id:id},"Return book");
  if(name==="renew")modal("Renew loan",loan.title+" · extend the due date by 14 days if eligible.","","renew",{loan_id:id},"Renew");
  if(name==="cancel")modal("Cancel reservation",hold.title+" · remove "+memberName(hold.member_id)+" from the queue.","","cancel",{hold_id:id},"Cancel reservation");
  if(name==="collect")modal("Collect reservation",hold.title+" · check out to "+memberName(hold.member_id)+".","","checkout",{title_id:hold.title_id,member_id:hold.member_id},"Check out");
  if(name==="settle")modal("Record settlement",`${pounds(loan.assessed_cents)} · ${loan.name}. Confirm only after settlement outside this demo. No payment is processed.`,"","settle",{loan_id:id},"Record settlement");
  if(name==="member"){memberId=id;render();window.scrollTo(0,0);}
  if(name==="close-member"){memberId=null;render();}
}
document.addEventListener("click",e=>{
  const btn=e.target.closest("button");if(!btn)return;
  if(btn.dataset.page){page=btn.dataset.page;memberId=null;render();window.scrollTo(0,0);}
  if(btn.dataset.action)handleAction(btn.dataset.action,Number(btn.dataset.id));
  if(btn.classList.contains("close")||btn.classList.contains("cancel"))dialog.close();
});
content.addEventListener("input",e=>{if(e.target.id==="query"){filter.q=e.target.value;document.querySelector("#catalog-results").innerHTML=catalogResults();}});
content.addEventListener("change",e=>{if(e.target.id==="category"||e.target.id==="availability"){filter[e.target.id]=e.target.value;document.querySelector("#catalog-results").innerHTML=catalogResults();}if(e.target.id==="loan-filter"){filter.loans=e.target.value;render();}});
document.querySelector("#action-form").addEventListener("submit",async e=>{
  e.preventDefault();const submit=document.querySelector("#submit-label");submit.disabled=true;
  const {endpoint,base}=pending;
  try{
    const payload={...base,...Object.fromEntries(new FormData(e.target))};
    const value=await request("/api/"+endpoint,payload);
    dialog.close();
    try {await refresh();} catch(err){notify("Saved, but refresh failed. Reload the page.",true);return;}
    const messages={checkout:"Book checked out.",reserve:"Reservation placed.",cancel:"Reservation cancelled.",return:`Book returned. Late fee: ${pounds(value.result?.fine_cents||0)}.`,renew:"Renewed. New due date: "+value.result,settle:"Settlement recorded.",titles:"Title and copies added.",members:"Member registered."};
    notify(messages[endpoint]);
  }catch(err){document.querySelector("#form-error").textContent=err.message;}
  finally{submit.disabled=false;}
});
refresh().catch(e=>{content.textContent="Unable to load records: "+e.message;});
