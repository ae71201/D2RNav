"use strict";

// Work on a copy. Only a complete, font-validated edit enters preview history.
function initTargetPage(){
 const page=$("targetPage"),rows=$("targetRows"),search=$("searchTargets"),view=$("targetView");
 const ids=[...new Set([...meta.samples,...meta.names.flatMap((name,id)=>name?[id]:[])])];
 let draft, generation=0, loaded=[], matches=new Map(), shown=[], waiting=false;
 const short=id=>draft.labels[id]||baseNames(draft)[id];
 const toKorean=()=>$("locale").value===meta.korean.locale;
 const switching=()=>loaded.length>0&&$("locale").value!==draft.locale;
 const fileLabels=()=>switching()?draft.labelsByLocale[$("locale").value]||{}:draft.labels;
 const fontMissing=()=>toKorean()&&!meta.korean.available;
 const standardHint=$("translationHint").textContent;
 const glyphs=()=>new Set(ids.flatMap(id=>Array.from(short(id)))).size;
 $("nameLimit").textContent="最多 "+meta.nameLimit+" 字符";
 const valid=t=>!!t&&Array.from(t).length<=meta.nameLimit&&t.trim()===t&&!/[\p{C}\p{M}\p{Zl}\p{Zp}]|ÿc/u.test(t);
 const changed=id=>!!(draft.labels[id]||draft.colors[id]||draft.hidden.includes(id));
 function message(text="",error=false){
  const box=$("targetMessage");box.hidden=!text;box.textContent=text;box.classList.toggle("invalid",error);
 }
 function setWaiting(on){
  waiting=on;
  for(const id of ["importTranslations","applyTargets","acceptNames","unload","locale","targetLocale","replaceNames"])$(id).disabled=on;
  $("tableWrap").inert=on;
  if(!on)update();
 }
 function pageState(show){
  $("editor").hidden=$("modes").hidden=$("editorActions").hidden=show;
  $("targetActions").hidden=page.hidden=!show;
  document.title=show?"目标管理 · D2RNav":"D2RNav · 显示配置器";
  if(show){
   draft=clone(current());
   languageMenu($("targetLocale"),draft);
   $("editingMode").textContent=document.querySelector('[data-mode="'+draft.mode+'"]').textContent+"版";
   search.value="";view.value="all";$("replaceNames").checked=false;
   syncReference();setWaiting(false);search.focus();
  }else{
   generation++;arrange();$("openTargets").focus();
  }
 }
 function route(){
  const show=location.hash==="#targets";
  if(show===page.hidden)pageState(show);
 }
 function leave(){
  if(history.state?.targetPage)history.back();
  else{history.replaceState(null,"",location.pathname+location.search);route()}
 }
 $("openTargets").disabled=false;
 $("openTargets").onclick=()=>{
  history.pushState({targetPage:true},"","#targets");route();
 };
 window.addEventListener("popstate",route);
 $("cancelTargets").onclick=leave;
 $("applyTargets").onclick=async()=>{
  const version=generation;
  if(JSON.stringify(draft)===JSON.stringify(current())){leave();return}
  setWaiting(true);message("正在检查全部名称和字库…");
  try{
   const checked=await (await post("import",{json:JSON.stringify(draft)})).json();
   if(generation!==version)return;
   remember("");profiles[mode]=checked;options();leave();schedule(0);
  }catch(err){
   if(generation===version){setWaiting(false);message(err.message,true)}
  }
 };

 function update(){
  $("koreanLock").hidden=!isKorean(draft);
  $("translationHint").textContent=fontMissing()?"缺少 Windows Malgun Gothic，请安装韩语补充字体后重启配置器。":
   switching()?"采用后切换为 "+localeNames[$("locale").value]+(toKorean()?"，锁定 Malgun Gothic。":"，各语言的改名独立保留。"):standardHint;
  const n=glyphs(),bad=ids.find(id=>!valid(short(id))),hidden=shown.filter(id=>draft.hidden.includes(id)).length;
  $("counts").textContent="列出 "+shown.length+" / "+ids.length+"   ·   已隐藏 "+draft.hidden.length;
  $("glyphBudget").textContent=bad?"编号 "+bad+" 的名称无效，请填写 1–"+meta.nameLimit+" 个独立字符":
    "字库 "+n+" / "+meta.glyphLimit+(n>meta.glyphLimit?"，请减少不同字符":"");
  $("glyphBudget").classList.toggle("invalid",!!bad||n>meta.glyphLimit);
  $("applyTargets").disabled=waiting||!!bad||n>meta.glyphLimit;
  $("targetLocale").disabled=$("applyTargets").disabled;
  $("hideSelection").checked=!!hidden&&hidden===shown.length;
  $("hideSelection").indeterminate=!!hidden&&hidden<shown.length;
  $("hideSelection").disabled=!shown.length;
  $("noResults").hidden=!!shown.length;
  const candidates=candidateIds().length;
  $("acceptNames").textContent=candidates?"采用 "+candidates+" 项译名":"无可批量采用的译名";
  $("acceptNames").disabled=waiting||!candidates||fontMissing()||(switching()&&$("targetLocale").disabled);
 }
 function hide(ids,on){
  const next=new Set(draft.hidden);
  for(const id of ids)on?next.add(id):next.delete(id);
  draft.hidden=[...next].sort((a,b)=>a-b);
 }
 $("hideSelection").onchange=e=>{hide(shown,e.target.checked);message();renderTable()};
 function setName(id,value){
  if(!value||value===baseNames(draft)[id])delete draft.labels[id];
  else draft.labels[id]=value;
 }
 function syncReference(){
  if(loaded.length&&[...$("locale").options].some(opt=>opt.value===draft.locale)){
   $("locale").value=draft.locale;
  }
  $("replaceNames").checked=false;
  translate();
 }
 $("targetLocale").onchange=()=>{
  switchLanguage(draft,$("targetLocale").value);
  syncReference();
 };
 function adoptLocale(){
  switchLanguage(draft,$("locale").value);
  languageMenu($("targetLocale"),draft);
 }
 function row(id){
  const tr=elem("tr");tr.dataset.id=id;
  const cell=(text,cls)=>{const td=elem("td",cls,text);tr.append(td);return td};
  const title=baseNames(draft)[id],category=meta.categories[id],info=matches.get(id);
  const hideBox=elem("input");hideBox.type="checkbox";hideBox.checked=draft.hidden.includes(id);
  hideBox.setAttribute("aria-label","隐藏 "+title+" "+id);cell().append(hideBox);
  cell(String(id).padStart(3,"0"),"navId");
  const name=cell(title,"defaultName");
  if(id===meta.demoBoss)name.append(elem("small","","仅预览"));
  if(meta.arrived.includes(id))name.append(elem("small","","预览已抵达"));
  const kind=cell(categories[category],"kind");
  kind.style.setProperty("--dot",draft[category]);
  if(meta.arrived.includes(id))kind.title="预览中已抵达，使用抵达颜色";
  const key=cell((meta.translationKeys[id]||[]).join(" / ")||"手动设置","gameKey");
  key.title=key.textContent;
  const translated=cell(undefined,"translated");
  if(info){
   const value=elem("span","gameString",info.value||"—");translated.append(value);
   if(info.reason)translated.append(elem("small","reason",info.reason));
   if(info.values.length>1)value.title=info.values.join(" / ");
   if(info.value&&valid(info.value)&&!info.conflict){
    const use=elem("button","flat useName","→");
    use.title="使用此译名";use.setAttribute("aria-label","采用 "+info.value+" "+id);
    use.onclick=()=>{
     if(switching()&&$("targetLocale").disabled)return;
     const change=switching();
     adoptLocale();setName(id,info.value);message();
     if(change)renderTable();else refreshRow();
    };
    translated.append(use);
   }
  }else translated.textContent="—";
  const field=elem("input","targetName");field.type="text";field.placeholder=title;
  field.setAttribute("aria-label","显示名称 "+title+" "+id);field.value=draft.labels[id]||"";
  cell().append(field);
  const ink=cell(undefined,"ink");
  color(ink,title+" "+id,draft.colors[id]||draft[category],value=>{
   draft.colors[id]=value;message();syncRow();
  },text=>message(text,true));
  const reset=elem("button","flat","还原");
  reset.setAttribute("aria-label","还原 "+title+" "+id);cell().append(reset);
  function syncRow(){
   reset.disabled=!changed(id);
   tr.classList.toggle("concealed",hideBox.checked);
   field.setAttribute("aria-invalid",String(!valid(short(id))));
   field.title=short(id)+" · "+Array.from(short(id)).length+" / "+meta.nameLimit;
   const use=translated.querySelector("button");
   if(use)use.disabled=fontMissing()||(!switching()&&short(id)===info.value);
  }
  function refreshRow(){tr.replaceWith(row(id));filter()}
  hideBox.onchange=()=>{hide([id],hideBox.checked);message();syncRow();filter()};
  field.oninput=()=>{setName(id,field.value);message();syncRow();update()};
  reset.onclick=()=>{delete draft.labels[id];delete draft.colors[id];hide([id],false);message();refreshRow()};
  syncRow();return tr;
 }
 function filter(){
  const query=search.value.trim().toLowerCase(),key=view.value;
  shown=[];
  for(const tr of rows.children){
   const id=Number(tr.dataset.id),info=matches.get(id);
   const pass=key==="all"||key==="hidden"&&draft.hidden.includes(id)||key==="sample"&&meta.samples.includes(id)
     ||key==="changed"&&changed(id)||key==="matched"&&!!info||key==="review"&&!!info?.reason;
   tr.hidden=!pass||!!query&&![meta.names[id],...Object.values(meta.locales).map(table=>table[id]),short(id),String(id).padStart(3,"0"),categories[meta.categories[id]],
    ...(meta.translationKeys[id]||[]),...(info?.values||[])].some(v=>v.toLowerCase().includes(query));
   if(!tr.hidden)shown.push(id);
  }
  update();
 }
 function renderTable(){
  rows.replaceChildren(...ids.map(row));filter();
 }
 search.oninput=view.onchange=()=>{filter();$("tableWrap").scrollTop=0};

 // Match by the game's Key, even when the string-table id looks like a valid navigation ID.
 function translate(){
  const lang=$("locale").value;
  matches=new Map();
  for(const file of loaded)for(const entry of file.rows)for(const id of entry.ids){
   const info=matches.get(id)||{values:[],conflict:false,shared:false};
   const text=entry.values[lang]?.normalize("NFC").replace(/[\u00a0\u202f]/g," ");
   if(text&&!info.values.includes(text))info.values.push(text);
   info.conflict||=entry.conflict||info.values.length>1;
   info.shared||=entry.ids.length>1;
   matches.set(id,info);
  }
  for(const info of matches.values()){
   info.value=info.values[0];
   info.reason=info.conflict?"译名冲突":!info.value?"缺少译文":info.shared?"共用键":
    Array.from(info.value).length>meta.nameLimit?"超过 "+meta.nameLimit+" 字符":!valid(info.value)?"需改写":"";
  }
  const review=[...matches.values()].filter(i=>i.reason).length;
  $("matchCount").textContent=loaded.length+" 个文件 · 匹配 "+matches.size+" 项 · 需核对 "+review+" 项";
  page.classList.toggle("withTranslation",!!loaded.length);
  $("translationPanel").hidden=!loaded.length;
  for(const opt of view.options)if(["matched","review"].includes(opt.value))opt.disabled=!loaded.length;
  message();renderTable();
 }
 function candidateIds(){
  const overrides=fileLabels();
  return shown.filter(id=>{
   const info=matches.get(id);
   return info&&!info.reason&&($("replaceNames").checked||!overrides[id])
     &&(switching()||info.value!==short(id));
  });
 }
 $("acceptNames").onclick=()=>{
  const candidates=candidateIds();
  if(!candidates.length||fontMissing())return;
  adoptLocale();
  const before=clone(draft.labels);
  for(const id of candidates)setName(id,matches.get(id).value);
  let skipped=0;
  if(glyphs()>meta.glyphLimit){
   // Prefer changes that release space, then add entries within the atlas budget.
   draft.labels=clone(before);
   const restore=id=>setName(id,before[id]);
   const initial=glyphs();
   const cost=id=>{
    setName(id,matches.get(id).value);
    const delta=glyphs()-initial;restore(id);return delta;
   };
   const ranked=candidates.map(id=>[id,cost(id)]).sort((a,b)=>a[1]-b[1]);
   for(const [id] of ranked){
    setName(id,matches.get(id).value);
    if(glyphs()>meta.glyphLimit){restore(id);skipped++}
   }
  }
  renderTable();
  message("已采用 "+(candidates.length-skipped)+" 项译名"+(skipped?"，另有 "+skipped+" 项会超出字库容量，保留原名。":"。"));
 };
 $("replaceNames").onchange=update;
 $("locale").onchange=translate;
 $("unload").onclick=()=>{loaded=[];view.value="all";translate()};
 $("importTranslations").onclick=()=>$("translationFiles").click();
 $("translationFiles").onchange=async event=>{
  const files=[...event.target.files],version=generation;
  event.target.value="";if(!files.length)return;
  setWaiting(true);message("正在匹配游戏翻译…");
  try{
   const batch=[];
   for(const file of files){
    if(file.size>meta.translationBytes)throw Error(file.name+" 超过 16 MiB");
    if(!file.size)throw Error(file.name+" 为空");
    try{batch.push(await (await post("translations",file)).json())}
    catch(e){throw Error(file.name+" · "+e.message)}
    if(version!==generation)return;
   }
   if(!batch.some(file=>file.rows.length))throw Error("没有匹配的游戏 Key，请检查所选翻译表。");
   const languages=[...new Set(batch.flatMap(f=>f.locales))];
   const prev=draft.locale;
   $("locale").replaceChildren(...languages.map(lang=>new Option(localeNames[lang]+" · "+lang,lang)));
   $("locale").value=languages.includes(prev)?prev:languages.includes("zhCN")?"zhCN":languages[0];
   loaded=batch;view.value="matched";search.value="";$("replaceNames").checked=false;translate();$("tableWrap").scrollTop=0;
  }catch(err){if(generation===version)message(err.message,true)}
  finally{if(generation===version)setWaiting(false)}
 };
 route();
}
