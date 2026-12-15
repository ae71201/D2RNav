"use strict";
const $=id=>document.getElementById(id), all=s=>[...document.querySelectorAll(s)];
const paths={
 check:"m4 12 5 5L20 6",list:"M8 5h13M8 12h13M8 19h13M3 5h.5M3 12h.5M3 19h.5",
 open:"M3 18V5h6l2 2h9v4M3 19l3-8h16l-3 8H3Z",
 save:"M4 3h13l4 4v14H4ZM8 3v6h8V3M8 21v-8h9v8",
 export:"M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5",
 edge:"M3 8V3h5m8 0h5v5M3 16v5h5m8 0h5v-5M9 12h6m-3-3v6",
 head:"m7 8 5-5 5 5M12 4v9M5 21q7-13 14 0",
 feet:"M7 16l5 5 5-5m-5 4V10M5 9q7-13 14 0",
 full:"M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5",
 undo:"m8 5-5 5 5 5M3 10h10q7 0 7 8",redo:"m16 5 5 5-5 5m5-5H11q-7 0-7 8",
 camera:"M3 7h5l1-3h6l1 3h5v13H3ZM16 13a4 4 0 1 0-8 0 4 4 0 1 0 8 0",
};
const icon=k=>'<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" fill="none"><path d="'+paths[k]+'"/></svg>';
all("[data-icon]").forEach(b=>b.insertAdjacentHTML("afterbegin",icon(b.dataset.icon)));
const token=document.querySelector('meta[name=token]').content;
async function post(path,data={}){
 const r=await fetch('/'+path,{method:"POST",headers:{"Content-Type":"application/json","X-Display":token},body:data instanceof File?data:JSON.stringify(data)});
 if(!r.ok){const e=await r.json().catch(()=>({}));throw Error(e.error||'本地服务异常，状态码 '+r.status)}
 return r;
}
const clone=structuredClone;
const labels={corners:["切角","圆角","直角"],arrowShape:["经典","三角","折角"],markerShape:["菱形","圆环","十字"],estimate:["空心","实心"]};
const categories={boss:"首领",quest:"任务",waypoint:"小站",normal:"普通目标",arrived:"已抵达"};
let meta, mode="edge", tab="layout", profiles;
let past=[], future=[], editAt=0, lastKey="", serial=0, timer, queued=false, busy=false, exporting=false;
let drag, width=1920, height=1080, frameURL, digest="", frameKey;
let measuredWidths={};
const current=()=>profiles[mode];
const isKorean=s=>s.locale===meta.korean.locale;
const localeNames={compact:"简中短名",zhCN:"简体中文",sgCN:"国服松岗",zhTW:"繁體中文",enUS:"English",koKR:"한국어",
 deDE:"Deutsch",esES:"Español",frFR:"Français",itIT:"Italiano",plPL:"Polski",esMX:"Español (MX)",
 jaJP:"日本語",ptBR:"Português",ruRU:"Русский"};
const baseNames=s=>meta.locales[s.locale]||meta.names;
function languageMenu(node,s){
 const keys=new Set([meta.defaults[s.mode].locale,"compact",...Object.keys(meta.locales),s.locale,...Object.keys(s.labelsByLocale)]);
 node.replaceChildren();
 for(const key of keys){
  const item=new Option(localeNames[key],key);
  if(key===meta.korean.locale&&!meta.korean.available){
   item.text+="（缺少 Malgun Gothic）";item.disabled=true;
  }
  node.add(item);
 }
 node.value=s.locale;
}
function switchLanguage(s,next){
 if(s.locale===next)return;
 if(Object.keys(s.labels).length)s.labelsByLocale[s.locale]=s.labels;
 s.labels=s.labelsByLocale[next]||{};
 delete s.labelsByLocale[next];
 if(isKorean(s)){
  s.font=s.previousFont||meta.defaults[s.mode].font;s.previousFont="";
 }else if(next===meta.korean.locale){
  s.previousFont=s.font;s.font=meta.korean.font;
 }
 s.locale=next;
}
const ranges=()=>meta.limits[mode];
const msg=t=>{$("changes").textContent=t;$("changes").hidden=!t};
const state=text=>$("status").textContent=text;

function posBounds(s){
 if(s.mode==="edge"){
   const base=meta.limits.edge.rangeX[0];
   return {offsetX:meta.offsets[s.rangeX-base].offsetX,offsetY:meta.offsets[s.rangeY-base].offsetY};
 }
 const [w,h]=meta.cell,n=Math.ceil(meta.capacity/s.columns),pitch=h+s.gapY;
 const margin=(v,z)=>Math.ceil((v*(s.scale/100)+meta.margin)*1000/z);
 const dx=margin((s.columns*w+(s.columns-1)*s.gapX)/2,1920);
 return {x:[dx,1000-dx],y:[margin((n-1.5)*pitch+h/2,1080),1000-margin(pitch/2+h/2,1080)]};
}
function remember(key){
 if(!key||lastKey!==key||Date.now()-editAt>550){
   past.push(clone(current()));if(past.length>50)past.shift();
 }
 lastKey=key;editAt=Date.now();future=[];historyButtons();
}
function historyButtons(){$("undo").disabled=!past.length;$("redo").disabled=!future.length}
function historyStep(from,to){
 if(!from.length)return;
 to.push(clone(current()));profiles[mode]=from.pop();lastKey='';historyButtons();options();schedule(0);
}
function clampPosition(s){
 for(const [k,[min,max]] of Object.entries(posBounds(s))){
   s[k]=Math.max(min,Math.min(max,s[k]));
   if($("n"+k))sync(k);
 }
}
function apply(key,value){
 const s=current();
 if(key==="font"&&isKorean(s))return;
 if(s[key]===value)return;
 remember(key);s[key]=value;
 clampPosition(s);
 if($("n"+key))sync(key);
 schedule();
}
function sync(k){
 const [a,b]=ranges()[k]||posBounds(current())[k];
 for(const id of ['r'+k,'n'+k]){
 const node=$(id),factor=id[0]=='n' && ['x','y','stroke','offsetX','offsetY'].includes(k)?10:1;
 node.min=a/factor;node.max=b/factor;node.step=1/factor;
 node.value=current()[k]/factor;node.title=node.min+' – '+node.max;
 }
}
function elem(tag,cls,text){
 const n=document.createElement(tag);if(cls)n.className=cls;if(text!==undefined)n.textContent=text;return n;
}
function block(title,sub=''){
 const n=elem("section","block"),h=elem("h2","",title);h.append(elem("small","",sub));n.append(h);$("options").append(n);return n;
}
function range(parent,k,title,unit=""){
 const line=elem("div","row range"),label=elem("label","",title),r=elem("input"),num=elem("input");
 label.htmlFor=r.id='r'+k;r.type="range";num.type="number";num.id='n'+k;num.setAttribute("aria-label",title+"数值");
 r.oninput=()=>apply(k,Number(r.value));
 num.onchange=()=>{
  if(!num.value||!num.checkValidity()){const m=num.title;sync(k);msg(title+"的允许范围为 "+m);return;}
  apply(k,Math.round(Number(num.value)/Number(num.step)));sync(k);
 };
 line.append(label,r,num,elem("span","unit",unit));parent.append(line);sync(k);
}
function check(parent,k,title){
 const lab=elem("label","row",title),box=elem("input");box.type="checkbox";box.id=k;box.checked=current()[k];
 box.onchange=()=>apply(k,box.checked);lab.append(box);parent.append(lab);
}
function select(parent,k,title,map){
 const l=elem("label","row",title),sel=elem("select");sel.id=k;
 for(const [v,t] of Object.entries(map||Object.fromEntries(meta.choices[k].map((v,j)=>[v,labels[k][j]]))))sel.add(new Option(t,v));
 sel.value=current()[k];sel.onchange=()=>apply(k,sel.value);l.append(sel);parent.append(l);
}
function color(parent,title,value,change,onError=msg){
 const row=elem("div","row"),p=elem("div","picker"),c=elem("input"),hex=elem("input","hex");
 c.type="color";c.value=value;c.setAttribute("aria-label",title);hex.type="text";hex.value=value;hex.maxLength=7;
 hex.setAttribute("aria-label",title+"色值");
 c.oninput=()=>{hex.value=c.value.toUpperCase();change(hex.value)};
 hex.onchange=()=>{
  if(!/^#[a-f0-9]{6}$/i.test(hex.value)){hex.value=c.value;onError("颜色格式示例 #85DEFF");return;}
  c.value=hex.value;change(hex.value.toUpperCase());
 };
 p.append(c,hex);row.append(elem("span","",title),p);parent.append(row);
}

function pair(parent){let p=elem('div','pair');parent.append(p);return p}

function options(){
 const host=$("options"),scroll=host.scrollTop;
 host.replaceChildren();
 all("[data-tab]").forEach(b=>b.classList.toggle("active",b.dataset.tab===tab));
 const s=current();
 languageMenu($("previewLocale"),s);
 if(tab==="layout"){
  if(mode==="edge"){
   const area=block("箭头范围");
   area.querySelector("small").id="dimensions";
   range(area,"rangeX","宽度","%");
   range(area,"rangeY","高度","%");
   const place=block("位置偏移","相对默认位置");
   range(place,"offsetX","左右","%");
   range(place,"offsetY","上下","%");
  }else{
   const area=block("面板位置");
   range(area,"x","水平","%");range(area,"y","垂直","%");range(area,"scale","缩放","%");
   const grid=block("面板排布");
   range(grid,"columns","列数","列");range(grid,"gapX","列间距","px");range(grid,"gapY","行间距","px");
  }
  const size=block("标记大小");
  range(size,"arrowSize","远处箭头","%");range(size,"markerSize","近处标记","%");
  const display=block("显示");
  let p=pair(display);check(p,"showMarker","显示标记");check(p,"showText","显示文字");
  p=pair(display);check(p,"hideArrived","抵达后隐藏");check(p,"hideTown","主城隐藏");
 }else if(tab==="look"){
  const m=block("标记");
  select(m,"arrowShape","箭头形状");select(m,"markerShape","近处形状");
  select(m,"estimate","估算目标");range(m,"stroke","线条粗细","px");
  range(m,"markerAlpha","不透明度","%");
  const text=block("文字");
  if(isKorean(s)){
   select(text,"font","字体（韩文锁定）",{[meta.korean.font]:meta.korean.title});
   $("font").disabled=true;
   $("font").title="韩文固定使用 Windows Malgun Gothic";
  }else select(text,"font","字体",meta.fonts);
  range(text,"fontSize","字号","px");
  check(text,"autoWidth","标签宽度自适应");
  const auto=$("autoWidth");
  const names=baseNames(s).map((name,id)=>s.labels[id]||name);
  if(names.some(name=>Array.from(name).length>4)||new Set(names.join("")).size>meta.fixedGlyphLimit){
   auto.checked=auto.disabled=true;
   auto.parentElement.firstChild.textContent="标签宽度自适应（自动开启）";
  }
  range(text,"textAlpha","不透明度","%");
  const p=pair(text);check(p,"outline","描边");check(p,"shadow","阴影");
  const paper=block("底板");
  color(paper,"颜色",s.background,v=>apply("background",v));
  select(paper,"corners","边角");range(paper,"backgroundAlpha","不透明度","%");
 }
 host.scrollTop=scroll;
 arrange();
}
function updatePalette(){
 const s=current();
 for(const k of Object.keys(categories)){
   const picker=$("palette-"+k);
   if(picker&&picker.value.toUpperCase()!==s[k])picker.value=s[k];
 }

}
function makePalette(){
 for(const [key,title] of Object.entries(categories)){
  const field=elem('label','swatch'),c=elem("input");
  c.type="color";c.id="palette-"+key;c.setAttribute("aria-label",title+"颜色");
  c.oninput=()=>apply(key,c.value.toUpperCase());
  field.append(c,elem("span","",title));
  $("palette").append(field);
 }
}
function visibleSamples(s){
 return meta.samples.filter(id=>!s.hidden.includes(id)&&!(s.hideArrived&&meta.arrived.includes(id)));
}
function geometry(s){
 if(mode==="edge"){
   const [x,y,baseX,baseY]=meta.frames[width+'x'+height];
   return {cx:x+width*s.offsetX/1000,cy:y+height*s.offsetY/1000,
     rx:baseX*s.rangeX/100,ry:baseY*s.rangeY/100,baseX,baseY,
     scale:Math.min(2.5,Math.max(.8,height/1080))};
 }
 const visible=visibleSamples(s),count=Math.max(1,visible.length);
 const cols=Math.min(count,s.columns),rows=Math.ceil(count/s.columns);
 const sx=s.scale*.01*width/1920,sy=s.scale*.01*height/1080;
 const pitch=meta.cell[1]+s.gapY;
 let rowWidth=meta.cell[0]*cols+s.gapX*(cols-1);
 if(visible.length&&measuredWidths[visible[0]]&&s.showText&&s.textAlpha){
   const extra=12+(s.showMarker&&s.markerAlpha?28:0);
   const available=2*(1920*Math.min(s.x,1000-s.x)/1000-meta.margin)/(s.scale/100);
   rowWidth=0;
   for(let i=0;i<visible.length;i+=cols){
     const row=visible.slice(i,i+cols);
     const natural=row.reduce((sum,id)=>sum+extra+measuredWidths[id],0)+s.gapX*(row.length-1);
     rowWidth=Math.max(rowWidth,Math.min(available,natural));
   }
 }
 return {cx:width*s.x/1000,cy:height*s.y/1000-Math.max(0,rows-2)*pitch*sy/2,
    rx:(rowWidth/2+6)*sx,
    ry:((meta.cell[1]*rows+s.gapY*(rows-1))/2+6)*sy};
}
function arrange(){
 if(!meta||$("editor").hidden)return;
 const view=$("viewport"), box=$("boundary"),s=current(),edge=mode==="edge";
 const fit=Math.min(view.clientWidth/width,view.clientHeight/height);
 Object.assign($("plane").style,{width:width*fit+"px",height:height*fit+"px"});
 const {cx,cy,rx,ry,scale}=geometry(s);
 $("gameFrame").classList.toggle("bottom",!edge&&(cy-ry)*fit<26&&(cx-rx)*fit<72);
 // The inner guide follows the pixel shader clip. Handles sit outside it.
 const pad=edge?14*scale*fit:0;
 Object.assign(box.style,{left:(cx-rx)*fit-pad+"px",top:(cy-ry)*fit-pad+"px",
    width:2*(rx*fit+pad)+"px",height:2*(ry*fit+pad)+"px"});
 const empty=!visibleSamples(s).length;
 $("guideSwitch").hidden=!edge;
 box.hidden=edge?!$("guide").checked:empty;
 box.classList.toggle("panel",!edge);
 box.classList.toggle("below", (cy-ry)*fit-pad<26);
 $("renderFrame").hidden=!edge;
 if(edge){
   $("sizeTag").textContent=Math.round(2*(rx+14*scale))+" × "+Math.round(2*(ry+14*scale));
   if($("dimensions"))$("dimensions").textContent=Math.round(2*rx)+" × "+Math.round(2*ry)+" px";
 }
 $("hint").textContent=empty?"预览中的目标均已隐藏":box.hidden?"开启范围框即可拖动":edge?
   "拖动框内移动位置，拖动手柄调整范围":"拖动面板调整位置";
}
function controls(){
 all('[data-mode]').forEach(b=>b.classList.toggle('active',b.dataset.mode===mode));
 $('restorePosition').textContent=mode==='edge'?'还原位置和范围':'还原面板布局';
 updatePalette();arrange();
}

function pending(on,caption){
 $("working").hidden=!on;
 $("progress").textContent=caption||"正在渲染";
 $("shot").disabled=$("export").disabled=on||!digest;
 if(on)state("");
}
function schedule(wait=170){
 ++serial;digest='';msg("");controls();pending(true);
 clearTimeout(timer);queued=false;
 timer=setTimeout(()=>{queued=true;refresh()},wait);
}
async function fetchFrame(tier,id){
 const req={style:clone(current()),size:[width,height],scene:"showcase",background:"scene",tier};
 const r=await post('preview',req);
 const url=URL.createObjectURL(await r.blob());
 const img=new Image();img.src=url;await img.decode();
 if(serial!==id){URL.revokeObjectURL(url);return false}
 if(frameURL)URL.revokeObjectURL(frameURL);
 frameURL=url;$("preview").src=url;$("plane").hidden=false;
 measuredWidths=JSON.parse(r.headers.get("X-Display-Widths")||"{}");
 digest=r.headers.get("X-Display-PS");frameKey=tier;
 arrange();
 state('已更新');
 return true;
}
async function refresh(){
 if(busy||!queued||exporting)return;
 const id=serial;
 busy=true;queued=false;
 try{await fetchFrame('quick',id)}
 catch(e){if(id===serial){msg(e.message);state("预览未更新");digest=''}}
 finally{busy=false;if(id===serial)pending(false);if(queued)refresh()}
}
async function complete(){
 if(!digest||busy||exporting)return;
 exporting=true;const id=serial,s=clone(current());
 pending(true,'正在编译完整字库…');msg("");
 try{
  if(frameKey!=='full'&&!(await fetchFrame('full',id)))return;
  pending(true,'正在校验安装包…');
  const {zip,report}=await (await post('export',{style:s,digest})).json();
  const bytes=Uint8Array.from(atob(zip),ch=>ch.charCodeAt(0));
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes)),x=>x.toString(16).padStart(2,'0')).join("");
  if(serial!==id)return;
  if(report.csSha256!==meta.sources[mode].csSha256||report.psSha256!==digest||report.zipSha256!==hash)throw Error("导出校验失败");
  const filename=meta.sources[mode].name+'.zip';
  save(new Blob([bytes],{type:"application/zip"}),filename);
  state('已校验并导出 '+filename);
 }catch(e){if(id===serial){msg(e.message);state("导出失败")}}
 finally{exporting=false;if(id===serial)pending(false);if(queued)refresh()}
}
function save(blob,name){
 const u=URL.createObjectURL(blob),link=document.createElement("a");link.href=u;link.download=name;link.click();setTimeout(()=>URL.revokeObjectURL(u),60000);
}
function changeMode(m){
 mode=m;past=[];future=[];lastKey="";historyButtons();$("options").scrollTop=0;
 options();schedule(0);
}
function adjust(changes,wait=150){
 const s=current();
 for(const [key,value] of Object.entries(changes)){
   const interval=ranges()[key];
   s[key]=interval?Math.min(interval[1],Math.max(interval[0],value)):value;
   if(interval&&$("r"+key))sync(key);
 }
 clampPosition(s);schedule(wait);
}
function wireDrag(){
 const box=$('boundary');
 box.onpointerdown=e=>{
   if(exporting||!frameURL||e.button!==0||drag)return;
   const grip=e.target.dataset.grip||"";
   drag={grip,x:e.clientX,y:e.clientY,rect:$("plane").getBoundingClientRect(),
         settings:clone(current()),geom:geometry(current()),id:e.pointerId,moved:false};
   box.setPointerCapture(e.pointerId);
   box.classList.add('dragging');
 };
 box.onpointermove=e=>{
   if(!drag||drag.id!==e.pointerId)return;
   const {grip,rect,settings:s,geom}=drag;
   const dx=(e.clientX-drag.x)/rect.width,dy=(e.clientY-drag.y)/rect.height;
   if(!drag.moved){
    if(!dx&&!dy)return;
    remember("");drag.moved=true;
   }
   if(mode!=="edge"){
     adjust({x:s.x+Math.round(dx*1000),y:s.y+Math.round(dy*1000)});
   }else if(!grip){
     adjust({offsetX:s.offsetX+Math.round(dx*1000),offsetY:s.offsetY+Math.round(dy*1000)});
   }else{
     const mx=grip.includes("e")?1:grip.includes("w")?-1:0;
     const my=grip.includes("s")?1:grip.includes("n")?-1:0;
     adjust({rangeX:s.rangeX+Math.round(mx*dx*width/geom.baseX*100),
             rangeY:s.rangeY+Math.round(my*dy*height/geom.baseY*100),
             offsetX:s.offsetX,offsetY:s.offsetY});
   }
 };
 box.onlostpointercapture=()=>{
   box.classList.remove('dragging');
   if(drag?.moved)schedule(0);
   drag=null;
 };
 box.onkeydown=e=>{
   if(!['ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(e.key))return;
   e.preventDefault();
   const axis=e.key==='ArrowLeft'||e.key==='ArrowRight'?'X':'Y';
   const k=mode==='edge'?(e.shiftKey?'range':'offset')+axis:axis.toLowerCase();
   remember('key-'+k);
   adjust({[k]:current()[k]+(e.key==='ArrowDown'||e.key==='ArrowRight'?1:-1)});
 };
}
function events(){
 all("[data-tab]").forEach(b=>b.onclick=()=>{
   tab=b.dataset.tab;$("options").scrollTop=0;options();
 });
 all("[data-mode]").forEach(b=>b.onclick=()=>{if(b.dataset.mode!==mode)changeMode(b.dataset.mode)});
 $('resolution').onchange=()=>{
  [width,height]=$('resolution').value.split('x').map(Number);schedule(0);
 };
 $('guide').onchange=arrange;
 $('previewLocale').onchange=()=>{
  const lang=$('previewLocale').value;
  if(lang===current().locale)return;
  remember("");switchLanguage(current(),lang);options();schedule(0);
 };
 $('full').onclick=()=>document.fullscreenElement?document.exitFullscreen():$('workspace').requestFullscreen();
 $('undo').onclick=()=>historyStep(past,future);
 $('redo').onclick=()=>historyStep(future,past);
 $('reset').onclick=()=>{remember('');profiles[mode]=clone(meta.defaults[mode]);options();schedule(0)};
 $('restorePosition').onclick=()=>{
   remember('');
   for(const k of mode==='edge'?['rangeX','rangeY','offsetX','offsetY']:['x','y','scale','gapX','gapY','columns'])current()[k]=meta.defaults[mode][k];
   options();schedule(0);
 };
 $('save').onclick=()=>save(new Blob([JSON.stringify(current(),null,2)+'\n'],{type:"application/json"}),meta.sources[mode].name+'.display.json');
 $('shot').onclick=()=>{const a=elem("a");a.href=frameURL;a.download=mode+'-'+width+'x'+height+'.png';a.click()};
 $('import').onclick=()=>$('pick').click();
 $('pick').onchange=async()=>{
   const file=$('pick').files[0];$('pick').value="";if(!file)return;
   try{
     if(file.size>meta.profileLimit)throw Error("配置文件超过 "+meta.profileLimit/1024+" KiB");
     const s=await (await post("import",{json:await file.text()})).json();
     if(!$('editor').hidden){profiles[s.mode]=s;changeMode(s.mode);}
   }catch(e){msg("导入失败 · "+e.message)}
 };
 $('export').onclick=complete;
 wireDrag();
 new ResizeObserver(arrange).observe($('viewport'));
}
async function boot(){
 meta=await (await post('setup')).json();profiles=clone(meta.defaults);
 for(const [w,h] of meta.sizes)$('resolution').add(new Option(w+' × '+h,w+'x'+h));
 $('resolution').value="1920x1080";
 makePalette();events();changeMode('edge');
 initTargetPage();
}
boot().catch(e=>{msg(e.message);state("初始化失败");$('working').hidden=true});
