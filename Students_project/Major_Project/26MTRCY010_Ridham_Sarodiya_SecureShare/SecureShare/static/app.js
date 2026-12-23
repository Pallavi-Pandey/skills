"use strict";
const $ = id => document.getElementById(id);
let token = "", user = null, registerMode = false, files = [], selectedFile = null;
const pageNames = {files:"Files",audit:"Audit trail",alerts:"Security alerts",users:"User management"};
function message(id, text, bad=false){
  const el=$(id); el.textContent=text; el.hidden=!text; el.classList.toggle("error",bad);
}
async function api(path,options={}){
  const headers=new Headers(options.headers||{});
  if(token) headers.set("Authorization","Bearer "+token);
  if(options.json!==undefined){headers.set("Content-Type","application/json"); options.body=JSON.stringify(options.json); delete options.json;}
  const res=await fetch("/api"+path,{...options,headers,cache:"no-store"});
  if(!res.ok){
    let data={};try{data=await res.json();}catch{}
    const error=new Error(data.error||"Request failed ("+res.status+")");
    error.status=res.status;
    if(token && [401,423].includes(res.status)){signOut();message("auth-message",error.message,true);}
    throw error;
  }
  return res;
}
async function json(path,options){return (await api(path,options)).json();}
function button(text,fn,klass="secondary small-btn"){const el=document.createElement("button");el.className=klass;el.textContent=text;el.addEventListener("click",fn);return el;}
function node(tag,text,klass=""){const el=document.createElement(tag); el.textContent=text;el.className=klass;return el;}
function row(parent,values){const tr=document.createElement("tr");for(const value of values){const td=document.createElement("td");if(value instanceof Node)td.append(value);else td.textContent=value??"";tr.append(td);}parent.append(tr);return tr;}
function readableSize(b){return b<1024?b+" B":b<1048576?(b/1024).toFixed(1)+" KB":(b/1048576).toFixed(1)+" MB";}
function fmt(t){return t.replace("T"," ").replace("+00:00","");}
function signOut(){token="";user=null;$("workspace").hidden=true;$("auth").hidden=false;$("password").value="";if($("share-dialog").open)$("share-dialog").close();}
$("switch-auth").addEventListener("click",()=>{
  registerMode=!registerMode;$("auth-title").textContent=registerMode?"Create your account":"Welcome back";$("auth-desc").textContent=registerMode?"New accounts receive viewer access.":"Sign in to access your secure files."; $("auth-submit").textContent=registerMode?"Create account":"Sign in";$("switch-label").textContent=registerMode?"Already registered?":"New to SecureShare?";$("switch-auth").textContent=registerMode?"Sign in":"Create an account";$("password").autocomplete=registerMode?"new-password":"current-password";$("password-hint").hidden=!registerMode;message("auth-message","");
});
$("auth-form").addEventListener("submit",async event=>{
  event.preventDefault();const submit=$("auth-submit");submit.disabled=true;message("auth-message","");
  try{
    const data=await json(registerMode?"/register":"/login",{method:"POST",json:{username:$("username").value,password:$("password").value}});
    $("password").value="";
    if(registerMode){$("switch-auth").click();message("auth-message",data.message);return;}
    token=data.access_token;user=data.user;$("auth").hidden=true;$("workspace").hidden=false;
    $("account-name").textContent=user.username;$("account-role").textContent=user.role;$("avatar").textContent=user.username[0].toUpperCase();
    document.querySelectorAll(".admin-only").forEach(el=>el.hidden=user.role!=="admin");
    $("upload-box").hidden=user.role==="viewer";await showPage("files");
  }catch(error){message("auth-message",error.message,true);}finally{submit.disabled=false;}
});
$("logout").addEventListener("click",async()=>{try{await json("/logout",{method:"POST"});}catch(error){if(token){message("status",error.message,true);return;}}signOut();message("auth-message","Signed out.");});
async function guarded(fn){try{await fn();}catch(error){if(token)message("status",error.message,true);}}
async function showPage(name){
  if(!user)return;message("status","");
  document.querySelectorAll(".page").forEach(el=>el.hidden=el.id!=="page-"+name);
  document.querySelectorAll(".nav").forEach(el=>el.classList.toggle("active",el.dataset.page===name));
  $("current-page").textContent=pageNames[name];
  await guarded({files:loadFiles,audit:loadAudit,alerts:loadAlerts,users:loadUsers}[name]);
}
document.querySelectorAll(".nav").forEach(b=>b.addEventListener("click",()=>showPage(b.dataset.page)));
async function loadFiles(){files=(await json("/files")).files;$("file-count").textContent=files.length;$("total-size").textContent=readableSize(files.reduce((sum,f)=>sum+f.size,0));renderFiles();}
function renderFiles(){
  $("files-body").replaceChildren();const query=$("search").value.toLowerCase();const visible=files.filter(f=>f.name.toLowerCase().includes(query));$("empty-files").hidden=visible.length>0;
  for(const f of visible){
    const actions=node("div","","actions");
    actions.append(button("Download",()=>guarded(async()=>{
      const response=await api("/files/"+f.id+"/download");const blob=await response.blob();const url=URL.createObjectURL(blob);const link=document.createElement("a");link.href=url;link.download=f.name;link.click();setTimeout(()=>URL.revokeObjectURL(url),1000);message("status","Download complete: "+f.name);
    })));
    if(f.can_manage){
      actions.append(button("Share",()=>guarded(()=>openSharing(f))),button("Delete",()=>guarded(async()=>{if(!confirm("Delete "+f.name+"?"))return;await json("/files/"+f.id,{method:"DELETE"});await loadFiles();message("status","File deleted.");}),"secondary small-btn danger"));
    }
    row($("files-body"),[node("strong",f.name),f.owner_name,readableSize(f.size),fmt(f.created_at),actions]);
  }
}
$("search").addEventListener("input",renderFiles);
$("refresh-files").addEventListener("click",()=>guarded(loadFiles));
$("upload-form").addEventListener("submit",event=>{event.preventDefault();guarded(async()=>{
  const file=$("file-input").files[0];if(!file)return;if(file.size>5*1024*1024)throw new Error("File exceeds 5 MB.");
  const response=await json("/files?name="+encodeURIComponent(file.name),{method:"POST",body:file,headers:{"Content-Type":"application/octet-stream"}});
  $("file-input").value="";await loadFiles();message("status",response.message+": "+response.name);
});});
async function openSharing(f){selectedFile=f;$("share-name").textContent=f.name;message("share-message","");await loadSharing();$("share-dialog").showModal();}
async function loadSharing(){
  const data=await json("/files/"+selectedFile.id+"/sharing");$("share-list").replaceChildren();
  if(!data.users.length)$("share-list").append(node("p","Not shared with anyone.","muted"));
  for(const username of data.users){const item=node("div","","share-item");item.append(node("span",username),button("Revoke",async()=>{try{await json("/files/"+selectedFile.id+"/sharing",{method:"DELETE",json:{username}});await loadSharing();message("share-message","Permission removed.");}catch(e){message("share-message",e.message,true);}}));$("share-list").append(item);}
}
$("share-form").addEventListener("submit",async e=>{e.preventDefault();try{await json("/files/"+selectedFile.id+"/sharing",{method:"POST",json:{username:$("share-user").value}});$("share-user").value="";await loadSharing();message("share-message","Access granted.");}catch(error){message("share-message",error.message,true);}});
async function loadAudit(){
  const data=await json("/audit");$("audit-title").textContent=data.scope==="organisation"?"Organisation activity":"Your activity (masked actor)";$("audit-body").replaceChildren();
  for(const e of data.entries){const values=[e.seq,fmt(e.timestamp),e.actor,e.action.replaceAll("_"," "),node("span",String(e.status),"tag"+(e.status>=400?" bad":""))];if(user.role==="admin"){const hash=node("span",e.entry_hash.slice(0,16)+"…","hash");hash.title=e.entry_hash;values.push(hash);}row($("audit-body"),values);}
}
$("refresh-audit").addEventListener("click",()=>guarded(loadAudit));
$("verify").addEventListener("click",async()=>{try{const data=await json("/audit/verify");message("verify-result","PASS — "+data.message+" ("+data.checked_entries+" entries).");await loadAudit();}catch(e){message("verify-result",e.message,true);}});
async function loadAlerts(){const data=await json("/alerts");$("alerts-body").replaceChildren();$("empty-alerts").hidden=data.alerts.length>0;for(const a of data.alerts)row($("alerts-body"),[fmt(a.timestamp),a.actor,node("span",a.kind,"tag bad"),a.detail]);}
$("refresh-alerts").addEventListener("click",()=>guarded(loadAlerts));
async function loadUsers(){
  const data=await json("/users");$("users-body").replaceChildren();for(const u of data.users){
    const locked=u.locked_until>Date.now()/1000;
    const select=document.createElement("select");select.className="role-select";select.setAttribute("aria-label","Role for "+u.username);
    for(const role of ["viewer","editor","admin"]){const o=node("option",role);o.value=role;o.selected=role===u.role;select.append(o);}
    select.disabled=u.username===user.username;select.addEventListener("change",()=>guarded(async()=>{await json("/users/"+u.id+"/role",{method:"PATCH",json:{role:select.value}});message("status","Role updated.");await loadUsers();}));
    const actions=node("div","","actions");if(locked)actions.append(button("Unlock",()=>guarded(async()=>{await json("/users/"+u.id+"/unlock",{method:"POST"});await loadUsers();message("status","Account unlocked.");})));
    row($("users-body"),[u.username,select,u.failed_logins,node("span",locked?"Locked":"Active","tag"+(locked?" bad":"")),actions]);
  }
}
$("refresh-users").addEventListener("click",()=>guarded(loadUsers));
