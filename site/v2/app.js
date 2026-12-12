import {AREAS,LETTERS,WIDTHS,roots,PROOFS,key,loadYear,loadQuestion,contentRefs,getOverview,getTaxonomy,getItemTopics,getPedagogy,band,chance,examMetrics} from './data.js';
import {LEVELS,skillText,difficulty,examDifficulty} from './pedagogy.js';
import {semanticAvailable,embedLight,embedNeural,rankSemantic} from './semantic.js';
import {searchScore,filterTheme,topicLabels,disciplineLabels} from './search.js';
import {emptyContent,contentReady,getContent,importPDF} from './content.js';
import {DEFAULTS,marker,numberLabel,filename,documentModel,missingItems,keyModel,plainDocument,makeDocx,makePdf,makeZip,makeSQLite,dataFiles,saveFile,copyDocument} from './export.js';
const $=id=>document.getElementById(id);
const node=(tag,text,cls)=>{const e=document.createElement(tag);if(text!=null)e.textContent=String(text);if(cls)e.className=cls;return e};
const set=(id,t)=>$(id).textContent=t==null?"—":String(t);
const fmt=(v,d=0)=>v==null||!Number.isFinite(Number(v))?"—":Number(v).toLocaleString("pt-BR",{maximumFractionDigits:d});
const pct=v=>v==null||!Number.isFinite(v)?"—":fmt(v*100,1)+"%";
const COLORS=["#e4472e","#2474a4","#629332","#8d55b4","#c48a1b"];
let pedagogy={matrix:null,scale:null},aiInfo={lite:null,neural:null},searchMode="word",aiEmbed=null,aiScores=null,aiToken=0,aiBusy=false;
let overview,taxonomy={disciplinas:{},assuntos:{}},yearData=null,filtered=[],page=0,current=null,currentToken=0,yearToken=0,currentTab="question",chartScale=null;
let settings={...DEFAULTS},cart=[],overrides={},entries=new Map(),pending=new Map(),editing=null,editDraft=null,toastTimer,dragging=null;
const PAGE_SIZE=24,STORAGE="enem-professor-v2";
let dbPromise;
function getDB(){if(!globalThis.indexedDB)return Promise.reject(Error("Armazenamento local indisponível"));if(!dbPromise)dbPromise=new Promise((resolve,reject)=>{const r=indexedDB.open(STORAGE,1);r.onupgradeneeded=()=>r.result.createObjectStore("drafts");r.onsuccess=()=>resolve(r.result);r.onerror=()=>reject(r.error)});return dbPromise}
async function readOverrides(){try{const d=await getDB();return await new Promise((res,rej)=>{const r=d.transaction("drafts").objectStore("drafts").get("overrides");r.onsuccess=()=>res(r.result||{});r.onerror=()=>rej(r.error)})}catch{try{return JSON.parse(localStorage.getItem(STORAGE+"-edits")||"{}")}catch{return {}}}}
async function persistOverrides(){try{const d=await getDB();await new Promise((res,rej)=>{const t=d.transaction("drafts","readwrite");t.objectStore("drafts").put(overrides,"overrides");t.oncomplete=res;t.onerror=()=>rej(t.error)})}catch{try{localStorage.setItem(STORAGE+"-edits",JSON.stringify(overrides))}catch{toast("Conteúdo mantido nesta sessão; o armazenamento local não comportou as imagens.")}}}
function compactQ(q){const result=Object.fromEntries(["ano","area","id","co_item","habilidade","gabarito","anulado_ou_abandonado","tri","origem","total_respondentes","percentual_acerto","hasContent","hasPDF","printed","topicInfo","pedagogy"].map(k=>[k,q[k]]));if(result.topicInfo){const {tokens,...rest}=result.topicInfo;result.topicInfo=rest}return result}
function persist(){try{localStorage.setItem(STORAGE,JSON.stringify({settings,cart:cart.map(compactQ)}))}catch{}}
function restore(){try{const d=JSON.parse(localStorage.getItem(STORAGE)||"{}");settings={...DEFAULTS,...d.settings};cart=(d.cart||[]).filter(q=>q?.ano&&AREAS[q.area]&&q.id!=null).map(q=>({...q,id:String(q.id)}))}catch{}}
function toast(message){set("toast",message);$("toast").hidden=false;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,4500)}
function mobile(view){$("workspace").dataset.mobileView=view;document.querySelectorAll("[data-mobile]").forEach(b=>b.classList.toggle("active",b.dataset.mobile===view));if(innerWidth<=700)window.scrollTo({top:Math.max(0,$("workspace").offsetTop-57),behavior:"instant"})}
function isSelected(q){return cart.some(x=>key(x)===key(q))}
function statusContent(c){if(!c)return "Carregando";if(contentReady(c))return c.modo==="facsimile"?"Recorte original":c.status==="revisado_professor"?"Revisado":"Texto editável";return "Pendente"}
function imageElement(img,cls){const el=node("img",null,cls);el.src=img.data||img.src;el.alt=img.alt||"Figura da questão";el.loading="lazy";el.onerror=()=>{const msg=node("p","[Figura indisponível — confira a fonte]","muted");el.replaceWith(msg)};return el}
async function hydrate(summary){
 const k=key(summary);if(entries.has(k))return entries.get(k);if(pending.has(k))return pending.get(k);
 const task=(async()=>{const question=await loadQuestion(summary),[content,refs,topicInfo]=await Promise.all([getContent(question,overrides),contentRefs(question),getItemTopics(question)]);question.topicInfo=topicInfo;question.pedagogy={habilidade_texto:skillText(question,pedagogy.matrix),dificuldade:difficulty(question,pedagogy.scale)};const entry={question,content,refs};entries.set(k,entry);return entry})().catch(e=>{const entry={question:summary,content:{...emptyContent(),status:"falha",referencia:"INEP — ENEM "+summary.ano},refs:{links:[],pdf:[],officialPage:PROOFS+"/"+summary.ano},error:String(e.message||e)};entries.set(k,entry);return entry}).finally(()=>pending.delete(k));
 pending.set(k,task);return task
}
async function hydrateCart(){const all=[...cart];for(let i=0;i<all.length;i+=4){await Promise.all(all.slice(i,i+4).map(hydrate));renderCart();if($("format-dialog").open)renderFormat()}}
function cartEntries(){return cart.map(q=>entries.get(key(q))||{question:q,content:overrides[key(q)]||null,refs:null})}
function toggleCart(q){const k=key(q),i=cart.findIndex(x=>key(x)===k);if(i>=0){cart.splice(i,1);toast("Questão removida da prova")}else{cart.push(compactQ(q));toast("Questão adicionada à prova");hydrate(q).then(()=>{renderCart();if($("format-dialog").open)renderFormat()})}persist();renderCart();renderList();if(current)renderAddButton(current.question)}
function removeAt(i){cart.splice(i,1);persist();renderCart();renderList();if(current)renderAddButton(current.question)}
function move(i,j){if(j<0||j>=cart.length||i===j)return;const [q]=cart.splice(i,1);cart.splice(j,0,q);persist();renderCart();if($("format-dialog").open)renderFormat()}
function resetFilters(){aiToken++;aiBusy=false;aiScores=null;aiEmbed=null;$("ai-query").value="";setSearchMode("word");$("search").value="";$("skill").value="";$("difficulty").value="";$("discipline").value="";$("topic").value="";$("only-content").checked=false;$("only-validated").checked=false;$("hide-canceled").checked=true;refreshThemeFilters();renderSelectedSkill();applyFilters()}
function difficultyGroup(q){return difficulty(q,pedagogy.scale)?.level??null}
function areaItems(){const area=$("area").value;return (yearData?.list||[]).filter(q=>area==="all"||q.area===area)}
function countedOptions(select,options,previous){select.replaceChildren(...options.map(([v,label])=>new Option(label,v)));select.value=options.some(([v])=>v===previous)?previous:""}
function refreshThemeFilters(){
 const rows=areaItems(),area=$("area").value,ds=$("discipline"),ts=$("topic"),oldDisc=ds.value,oldTopic=ts.value;
 const count=(arr,field,id)=>arr.reduce((n,q)=>n+Number((q.topicInfo?.[field]||[]).includes(id)),0);
 const disciplines=[["","Todas as disciplinas"]];
 for(const [id,d] of Object.entries(taxonomy.disciplinas||{}).sort((a,b)=>a[1].label.localeCompare(b[1].label,"pt-BR"))){
  if(area!=="all"&&d.area!==area)continue;
  const n=count(rows,"disciplinas",id);if(n||id===oldDisc)disciplines.push([id,d.label+" ("+fmt(n)+")"])
 }
 const unknown=rows.filter(q=>!q.topicInfo?.disciplinas?.length).length;
 if(unknown||oldDisc==="sem_classificacao")disciplines.push(["sem_classificacao","Sem classificação ("+fmt(unknown)+")"]);
 countedOptions(ds,disciplines,oldDisc);
 const scoped=rows.filter(q=>filterTheme(q,ds.value,"")),topics=[["","Todos os assuntos"]];
 for(const [id,t] of Object.entries(taxonomy.assuntos||{}).sort((a,b)=>a[1].label.localeCompare(b[1].label,"pt-BR"))){
  const d=taxonomy.disciplinas[t.disciplina];if(!d||(area!=="all"&&d.area!==area)||(ds.value&&ds.value!==t.disciplina))continue;
  const n=count(scoped,"assuntos",id);if(n||id===oldTopic)topics.push([id,t.label+" ("+fmt(n)+")"]);
 }
 const untagged=scoped.filter(q=>!q.topicInfo?.assuntos?.length).length;
 if(untagged||oldTopic==="sem_assunto")topics.push(["sem_assunto","Sem assunto identificado ("+fmt(untagged)+")"]);
 countedOptions(ts,topics,oldTopic);
 const indexed=rows.filter(q=>q.topicInfo?.tokens?.length).length,tagged=rows.filter(q=>q.topicInfo?.assuntos?.length).length;
 set("topic-status",fmt(indexed)+" de "+fmt(rows.length)+" itens pesquisáveis por texto · "+fmt(tagged)+" com assuntos sugeridos. Classificação aproximada, não oficial do INEP.");
}
function refreshSkills(){
 const sel=$("skill"),prev=sel.value,area=$("area").value;const areas=area==="all"?Object.keys(AREAS):[area];
 const opts=[new Option("Todas as habilidades","")];
 for(const a of areas){for(let i=1;i<=30;i++){
  const t=skillText({area:a,habilidade:i},pedagogy.matrix),v=a+":"+i,label=(area==="all"?a+" · ":"")+"H"+String(i).padStart(2,"0")+(t?" — "+t:"");
  opts.push(new Option(label,v))
 }}
 sel.replaceChildren(...opts);sel.value=opts.some(o=>o.value===prev)?prev:"";renderSelectedSkill()
}
function renderSelectedSkill(){
 const v=$("skill").value,p=$("selected-skill");p.hidden=!v;if(!v)return;
 const [a,n]=v.split(":");p.textContent="H"+String(n).padStart(2,"0")+" · "+(skillText({area:a,habilidade:n},pedagogy.matrix)||"Texto indisponível")
}
function setSearchMode(mode){
 searchMode=mode;for(const [id,m] of [["mode-word","word"],["mode-ai","ai"]]){$(id).classList.toggle("active",mode===m);$(id).setAttribute("aria-pressed",String(mode===m))}
 $("word-search-panel").hidden=mode!=="word";$("ai-search-panel").hidden=mode!=="ai";
 if(mode==="ai"){if(!$("ai-query").value&&$("search").value)$("ai-query").value=$("search").value;$("sort-bank").value="relevance";}
 if(mode==="word"){aiToken++;aiBusy=false;$("ai-go").disabled=false;}
 applyFilters()
}
async function recomputeAI(token,embed){
 if(!yearData||!embed)return;
 set("ai-status","Comparando significado com os itens do acervo…");
 const scores=await rankSemantic(yearData.list,embed,(n,total)=>{if(token===aiToken)set("ai-status","Comparando "+n+"/"+total+" edições…")});
 if(token!==aiToken)return;
 aiScores=scores;applyFilters();set("ai-status",fmt([...areaItems()].filter(q=>scores.has(key(q))).length)+" itens indexados nesta área/edição. Exibindo até 100 resultados por afinidade; confira o conteúdo.");
 if(filtered.length)openQuestion(filtered[0],false);
}
async function runAI(){
 const query=$("ai-query").value.trim();if(!query||query.length<5){set("ai-status","Descreva em algumas palavras o conteúdo que procura.");return}
 if(!yearData){set("ai-status","Aguarde o carregamento do acervo.");return}
 const engine=$("ai-engine").value,token=++aiToken;aiEmbed=null;aiScores=null;aiBusy=true;$("ai-go").disabled=true;applyFilters();
 set("ai-status",engine==="neural"?"Carregando modelo neural pela primeira vez…":"Preparando modelo de busca contextual…");
 try{
  let embed;
  if(engine==="neural")embed=await embedNeural(query,aiInfo.neural,p=>{if(token===aiToken&&p.status==="progress")set("ai-status","Baixando o modelo neural: "+Math.round(p.progress||0)+"% · "+(p.file||""));});
  else embed=await embedLight(query);
  if(token!==aiToken)return;
  aiEmbed=embed;await recomputeAI(token,embed);
 }catch(e){if(token===aiToken){set("ai-status","Busca não concluída: "+String(e.message||e)+(engine==="neural"?" Tente o modelo contextual leve.":""));aiScores=new Map();applyFilters()}}
 finally{if(token===aiToken){aiBusy=false;$("ai-go").disabled=false;renderList()}}
}
function applyFilters(){
 if(!yearData)return;const query=searchMode==="word"?$("search").value.trim():"",skill=$("skill").value,diff=$("difficulty").value,disc=$("discipline").value,topic=$("topic").value;
 const scores=new Map();
 filtered=areaItems().filter(q=>{
  if(!filterTheme(q,disc,topic))return false;
  if(skill&&q.area+":"+q.habilidade!==skill)return false;
  if(diff&&(diff==="unknown"?difficultyGroup(q)!==null:difficultyGroup(q)!==diff))return false;
  if($("only-content").checked&&!q.hasContent&&!q.hasPDF&&!overrides[key(q)])return false;
  if($("only-validated").checked&&q.origem!=="inep_download_integral")return false;
  if($("hide-canceled").checked&&q.anulado_ou_abandonado)return false;
  if(searchMode==="ai"&&aiScores){const score=aiScores.get(key(q));if(score==null||score<=.045)return false;scores.set(key(q),score)}
  if(query){const score=searchScore(q,query,taxonomy,overrides[key(q)],skillText(q,pedagogy.matrix));if(!score)return false;scores.set(key(q),score)}
  return true
 });
 const sort=$("sort-bank").value,b=q=>difficulty(q,pedagogy.scale)?.score,byNumber=(a,c)=>c.ano-a.ano||(a.printed??Number(a.co_item||1e9))-(c.printed??Number(c.co_item||1e9));
 if(searchMode==="ai"&&aiScores)filtered.sort((a,c)=>(scores.get(key(c))||0)-(scores.get(key(a))||0)||byNumber(a,c)),filtered=filtered.slice(0,100);
 filtered.sort((a,c)=>sort==="easy"?(b(a)??Infinity)-(b(c)??Infinity)||byNumber(a,c):sort==="hard"?(b(c)??-Infinity)-(b(a)??-Infinity)||byNumber(a,c):sort==="accuracy"?(c.percentual_acerto??-1)-(a.percentual_acerto??-1)||byNumber(a,c):sort==="relevance"&&(query||searchMode==="ai"&&aiScores)?(scores.get(key(c))||0)-(scores.get(key(a))||0)||byNumber(a,c):byNumber(a,c));
 if(searchMode==="ai"&&aiBusy&&!aiScores)filtered=[];
 page=0;renderList();
}
function renderList(){
 const root=$("question-list");root.replaceChildren();set("result-count",fmt(filtered.length)+(filtered.length===1?" questão":" questões"));
 const nPages=Math.max(1,Math.ceil(filtered.length/PAGE_SIZE));page=Math.min(page,nPages-1);set("page-label",(page+1)+" / "+nPages);$("prev-page").disabled=page<=0;$("next-page").disabled=page>=nPages-1;
 if(!filtered.length){root.append(node("div",searchMode==="ai"&&aiBusy?"Buscando questões relacionadas…":"Nenhuma questão com estes filtros. Experimente todas as edições, outro assunto ou palavras diferentes.","empty"));return}
 for(const q of filtered.slice(page*PAGE_SIZE,(page+1)*PAGE_SIZE)){
  const div=node("div",null,"q-row"+(current&&key(current.question)===key(q)?" active":""));
  const info=node("button",null,"q-main");info.type="button";
  const title=q.printed!=null?"Questão "+q.printed+" · "+(q.co_item??q.id):"Item "+(q.co_item??q.id);
  info.append(node("strong",title));
  const sub=node("div",null,"q-sub");sub.append(node("span",q.area+" · "+q.ano),node("span",q.habilidade!=null?"H"+String(q.habilidade).padStart(2,"0"):"Sem habilidade"),node("span",(difficulty(q,pedagogy.scale)?fmt(difficulty(q,pedagogy.scale).score,1)+"/10 · ":"")+"TRI "+fmt(q.tri?.b_em_pontos_enem,1),"q-difficulty-pair"));info.append(sub);
  if(searchMode==="ai"&&aiScores?.has(key(q)))info.append(node("small","Afinidade semântica "+aiScores.get(key(q)).toFixed(2).replace(".",","),"q-semantic"));
  const d=difficulty(q,pedagogy.scale);if(d){const badge=node("span",d.label,"difficulty-badge");badge.style.setProperty("--difficulty-color",d.color);info.append(badge)}
  const skill=skillText(q,pedagogy.matrix);if(skill){const h=node("span",skill,"q-skill-text");h.title=skill;info.append(h)}
  const themes=topicLabels(q,taxonomy),disc=disciplineLabels(q,taxonomy);if(themes.length||disc.length){const line=node("div",null,"q-theme");if(disc.length)line.append(node("strong",disc[0]));if(themes.length)line.append(node("span",themes.slice(0,2).map(t=>t.label).join(" · ")));info.append(line)}
  const tags=node("div",null,"q-tags");if(q.origem==="inep_download_integral")tags.append(node("span","INEP verificado","pill good"));else tags.append(node("span","Referência","pill"));
  if(q.hasContent||overrides[key(q)])tags.append(node("span","Texto","pill good"));else if(q.hasPDF)tags.append(node("span","PDF","pill"));if(q.anulado_ou_abandonado)tags.append(node("span","Anulada","pill warn"));info.append(tags);
  info.onclick=()=>openQuestion(q,true);
  const add=node("button",isSelected(q)?"✓":"+","q-add"+(isSelected(q)?" on":""));add.type="button";add.setAttribute("aria-label",isSelected(q)?"Remover "+title:"Adicionar "+title);add.onclick=()=>toggleCart(q);
  div.append(info,add);root.append(div);
 }
}
async function changeYear({openFirst=true}={}){
 const scope=$("year").value,token=++yearToken;yearData=null;filtered=[];renderList();set("bank-status",scope==="all"?"Carregando todas as edições…":"Carregando edição "+scope+"…");
 try{
  if(scope==="all"){
   const years=overview.years;let loaded=[],failed=[];
   for(let i=0;i<years.length;i+=4){
    const batch=years.slice(i,i+4),rs=await Promise.allSettled(batch.map(loadYear));if(token!==yearToken)return;
    rs.forEach((r,j)=>r.status==="fulfilled"?loaded.push(r.value):failed.push(batch[j]));
    set("bank-status","Carregando acervo · "+Math.min(i+4,years.length)+"/"+years.length+" edições");
   }
   yearData={year:"all",official:false,list:loaded.flatMap(d=>d.list)};
   $("bank-status").classList.toggle("warn",failed.length>0);
   set("bank-status",loaded.length+" edições carregadas · "+loaded.filter(d=>d.official).length+" validadas"+(failed.length?" · "+failed.length+" indisponíveis":""));
  }else{
   const y=Number(scope),d=await loadYear(y);if(token!==yearToken)return;yearData=d;$("bank-status").classList.toggle("warn",!d.official);
   set("bank-status",d.official?"Microdados integrais validados · "+y:"Catálogo preliminar · estatísticas ainda indisponíveis");
  }
  refreshThemeFilters();refreshSkills();if(searchMode==="ai"&&aiEmbed){const token=++aiToken;aiBusy=true;aiScores=null;$("ai-go").disabled=true;applyFilters();try{await recomputeAI(token,aiEmbed)}finally{if(token===aiToken){aiBusy=false;$("ai-go").disabled=false}}}else{applyFilters();if(openFirst&&filtered.length)openQuestion(filtered[0],false)}
 }catch(e){if(token===yearToken)set("bank-status","Não foi possível carregar esta edição: "+e.message)}
}
function renderAddButton(q){$("detail-add").textContent=isSelected(q)?"✓ Na prova":"＋ Adicionar";$("detail-add").classList.toggle("dark",isSelected(q));$("detail-add").classList.toggle("primary",!isSelected(q))}
async function openQuestion(q,changeView){
 const token=++currentToken;current={question:q,content:null,refs:null};$("detail-empty").hidden=true;$("detail-content").hidden=false;
 renderDetail(current);renderList();if(changeView)mobile("detail");
 const e=await hydrate(q);if(token!==currentToken)return;current=e;renderDetail(e);renderList();
}
function switchTab(tab){currentTab=tab;document.querySelectorAll("[data-detail-tab]").forEach(b=>b.classList.toggle("active",b.dataset.detailTab===tab));for(const t of ["question","stats","source"])$("view-"+t).hidden=t!==tab;if(tab==="stats")renderChart()}
function renderDetail(e){
 const q=e.question,c=e.content,refs=e.refs;
 set("detail-tag",q.ano+" / "+AREAS[q.area]+(q.origem==="inep_download_integral"?" / INEP VALIDADO":" / REFERÊNCIA"));
 set("detail-id",q.printed!=null?"Questão "+q.printed:"Item "+(q.co_item??q.id));
 set("detail-info",["CO_ITEM "+(q.co_item??"—"),q.habilidade!=null?"Habilidade "+q.habilidade:null,q.gabarito?"Gabarito "+q.gabarito:null,q.anulado_ou_abandonado?"Anulado / abandonado":null].filter(Boolean).join(" · "));
 const skill=skillText(q,pedagogy.matrix),d=difficulty(q,pedagogy.scale);
 set("skill-code",q.habilidade!=null?"H"+String(q.habilidade).padStart(2,"0"):"—");set("skill-text",skill||"Texto oficial não disponível para este item.");$("skill-source").href=pedagogy.matrix?.fonte||"https://download.inep.gov.br/enem/outros_documentos/enem_matriz_referencia.pdf";
 set("detail-b",d?fmt(d.score,1)+"/10":"—");set("detail-difficulty-label",d?d.label:"Sem dificuldade válida");set("detail-raw-b",fmt(q.tri?.b_em_pontos_enem,1));
 $("detail-difficulty-meter").style.setProperty("--fill",d?d.score*10+"%":"0%");$("detail-difficulty-meter").style.setProperty("--diff",d?.color||"#bbb");
 set("detail-scale-note",d?"0–10: mínimo "+fmt(d.min)+" e máximo "+fmt(d.max)+" de b em "+AREAS[q.area]+". O nível qualitativo usa os quintis dessa área."+(d.reference?" Parâmetro de referência, ainda não validado.":"")+(d.clamped?" Valor fora do intervalo validado, limitado à escala.":""):"Dificuldade de 0 a 10 indisponível para este item.");
 set("detail-acc",q.percentual_acerto==null?"—":fmt(q.percentual_acerto,1)+"%");set("detail-n",q.total_respondentes!=null?fmt(q.total_respondentes)+" apresentações":"Sem amostra publicada");set("detail-a",fmt(q.tri?.a_discriminacao,3));set("detail-c",pct(q.tri?.c_chute));
 renderThemes(q);renderAddButton(q);renderContent(e);renderSources(e);renderChart();switchTab(currentTab)
}
function renderThemes(q){
 const el=$("themes-detail"),ts=topicLabels(q,taxonomy),ds=disciplineLabels(q,taxonomy);el.replaceChildren();el.hidden=false;
 const label=node("span",ds.length?ds.join(" · "):"Disciplina não identificada","theme-detail-label");el.append(label);
 for(const t of ts){const b=node("button",t.label,"theme-chip");b.type="button";b.title="Filtrar banco por "+t.label;b.onclick=()=>{
  const d=taxonomy.disciplinas[t.disciplina];if(d&&$("area").value!=="all")$("area").value=d.area;
  $("search").value="";refreshSkills();refreshThemeFilters();$("discipline").value=t.disciplina;refreshThemeFilters();$("topic").value=t.id;applyFilters();mobile("bank");
 };el.append(b)}
 el.append(node("small",ts.length?"Assuntos sugeridos automaticamente · não oficiais do INEP":"Sem assunto identificado nesta edição ou item."));
}
function renderContent(e){
 const q=e.question,c=e.content,root=$("question-body");root.replaceChildren();
 const pill=$("content-status");pill.className="pill "+(contentReady(c)?"good":"warn");pill.textContent=c?statusContent(c):"Carregando conteúdo…";
 $("edit-current").disabled=!c;
 if(!c){root.append(node("div","Buscando o enunciado e as alternativas…","empty"))}
 else if(contentReady(c)){
  if(c.modo==="facsimile"){root.append(imageElement(c.facsimile));root.append(node("p","Recorte do original; a forma das alternativas é mantida.","muted"))}
  else{
   if(c.texto_base)root.append(node("p",c.texto_base));
   for(const fig of (c.imagens||[]).filter(x=>x.slot!=="comando"))root.append(imageElement(fig));
   if(c.comando)root.append(node("p",c.comando,"prompt"));
   for(const fig of (c.imagens||[]).filter(x=>x.slot==="comando"))root.append(imageElement(fig));
   const ul=node("ul",null,"alternatives");
   for(const l of LETTERS){const li=node("li",null,q.gabarito===l?"correct":""),body=node("div");li.append(node("span",l,"letter"));if(c.alternativas?.[l])body.append(node("div",c.alternativas[l]));for(const img of c.altImages?.[l]||[])body.append(imageElement(img));li.append(body);ul.append(li)}root.append(ul)
  }
  if(c.referencia)root.append(node("p",c.referencia,"source-ref"));
  if(c.status!=="revisado_professor")root.append(node("p","Conteúdo consultado da fonte indicada. Revise a separação do texto-base, comando, fórmulas e figuras antes de aplicar.","muted"));
 }else{
  const box=node("div",null,"pending-box");box.append(node("h3","Conteúdo ainda não vinculado"),node("p","As estatísticas deste item são independentes do texto. Abra a fonte oficial ou edite o conteúdo para incluí-lo na prova."));
  const a=node("a","Acessar cadernos oficiais ↗");a.href=e.refs?.officialPage||PROOFS+"/"+q.ano;a.target="_blank";a.rel="noopener";box.append(a);root.append(box);
  if(c.status==="falha")root.append(node("p","Uma fonte temporariamente indisponível não é tratada como questão completa.","muted"))
 }
 const ref=e.refs?.pdf?.[0];$("pdf-actions").hidden=!ref;if(ref){$("pdf-link").href=ref.pdf+"#page="+ref.pagina;set("pdf-message","Questão "+ref.numero_caderno+" · página "+ref.pagina+" do PDF oficial.")}
}
function renderSources(e){
 const q=e.question,root=$("source-links");root.replaceChildren();set("source-description",q.origem==="inep_download_integral"?"Parâmetros e frequências calculados dos microdados integrais, vinculados por código de item e caderno.":"Metadados de referência. Frequências não publicadas para esta edição.");
 function link(t,url){if(!url)return;const a=node("a",t);a.href=url;a.target="_blank";a.rel="noopener";root.append(a)}
 link("Cadernos e gabaritos do INEP ↗",PROOFS+"/"+q.ano);
 if(q.origem==="inep_download_integral")link("Manifesto e auditoria da edição ↗",roots.data+"/"+q.ano+"/manifest.json");
 if(e.content?.source)link("Fonte do conteúdo · "+e.content.source.nome+" ↗",e.content.source.url);
 for(const p of e.refs?.pdf||[])link("Questão "+p.numero_caderno+" — caderno "+p.caderno_impresso+", página "+p.pagina+" ↗",p.pdf+"#page="+p.pagina);
 $("position-table").replaceChildren(...(q.posicoes||[]).map(p=>{const tr=node("tr");for(const x of [p.co_prova,p.posicao_inep,p.lingua===0?"Inglês":p.lingua===1?"Espanhol":"—",p.cor??"—"])tr.append(node("td",x));return tr}))
}
const ns="http://www.w3.org/2000/svg";
function svg(tag,attrs={},t){const x=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(t!=null)x.textContent=String(t);return x}
function renderChart(){
 if(!current)return;const q=current.question,w=Number($("curve-width").value),note=Number($("curve-note").value),valid=$("curve-den").value==="valid";
 const rows=(q.proficiencia?.serie?.[String(w)]||[]).map(r=>band(q,r,w,valid));
 const X0=45,X1=706,Y0=15,Y1=266,W=X1-X0,H=Y1-Y0;
 const relevant=rows.filter(r=>r.inicio>=200),min=rows.length?Math.min(300,Math.floor((relevant[0]||rows[0]).inicio/50)*50):250,max=rows.length?Math.max(850,Math.ceil((rows.at(-1).fim)/50)*50):1000;
 const x=n=>X0+(n-min)/(max-min)*W,y=p=>Y1-H*p;chartScale={min,max,X0,W};
 const chart=$("curve-chart");chart.replaceChildren();
 for(let j=0;j<=5;j++){let p=j/5;chart.append(svg("line",{x1:X0,x2:X1,y1:y(p),y2:y(p),stroke:"#deded7"}),svg("text",{x:X0-7,y:y(p)+4,"text-anchor":"end",fill:"#666","font-size":10},Math.round(p*100)+"%"))}
 for(let n=Math.ceil(min/100)*100;n<=max;n+=100)chart.append(svg("line",{x1:x(n),x2:x(n),y1:Y0,y2:Y1,stroke:"#eeeeea"}),svg("text",{x:x(n),y:Y1+20,"text-anchor":"middle",fill:"#555","font-size":10},n));
 chart.append(svg("text",{x:(X0+X1)/2,y:304,"text-anchor":"middle",fill:"#555","font-size":11},"Proficiência na escala ENEM"));
 const clip=svg("clipPath",{id:"plotClip"});clip.append(svg("rect",{x:X0,y:Y0,width:W,height:H}));chart.append(clip);
 const plot=svg("g",{"clip-path":"url(#plotClip)"});chart.append(plot);
 for(let i=0;i<5;i++){let segments=[],part=[],last=null;for(const r of rows){if(r.inicio<min||r.inicio>=max)continue;const p=r.values[i];if(p==null||last!=null&&r.inicio-last!==w){if(part.length)segments.push(part);part=[]}if(p!=null)part.push([x(r.inicio+w/2),y(p)]);last=r.inicio}if(part.length)segments.push(part);for(const segment of segments){if(segment.length===1)plot.append(svg("circle",{cx:segment[0][0],cy:segment[0][1],r:2.5,fill:COLORS[i]}));else plot.append(svg("polyline",{points:segment.map(a=>a.join(",")).join(" "),fill:"none",stroke:COLORS[i],"stroke-width":LETTERS[i]===q.gabarito?3:1.5,"stroke-linejoin":"round"}))}}
 if($("show-cci").checked&&chance(q,600)!=null){let pts=[];for(let n=min;n<=max;n+=5)pts.push(x(n)+","+y(chance(q,n)));plot.append(svg("polyline",{points:pts.join(" "),fill:"none",stroke:"#242424","stroke-dasharray":"5 5","stroke-width":1.8}))}
 if(Number.isFinite(note)&&note>=min&&note<=max)plot.append(svg("line",{x1:x(note),x2:x(note),y1:Y0,y2:Y1,stroke:"#252525","stroke-dasharray":"3 3"}));
 const legend=$("chart-legend");legend.replaceChildren();if(rows.length)LETTERS.forEach((l,i)=>{const sp=node("span"),mark=node("i");mark.style.background=COLORS[i];sp.append(mark,document.createTextNode(l+(q.gabarito===l?" ✓":"")));legend.append(sp)});if($("show-cci").checked&&chance(q,600)!=null)legend.append(node("span","– – CCI teórica"));
 set("chart-caption",rows.length?"Clique no gráfico ou digite uma nota. O gráfico exibe a região principal da escala; faixas publicadas fora dela estão disponíveis no JSON e TSV.":"Sem frequências empíricas publicadas. Uma CCI, quando disponível, é apenas teórica.");
 const start=Number.isFinite(note)?Math.floor(note/w)*w:null,r=rows.find(v=>v.inicio===start);
 set("band-label",start==null?"Faixa selecionada":"Faixa ["+start+", "+(start+w)+")");set("band-n",r?fmt(r.den)+" no denominador":"Sem dado publicado");
 $("band-grid").replaceChildren(...LETTERS.map((l,i)=>{const b=node("div");b.style.setProperty("--clr",COLORS[i]);b.append(node("span",l+(q.gabarito===l?" ✓":"")),node("strong",r?pct(r.values[i]):"—"),node("small",r?fmt(r.counts[l])+" marcas":"sem dado"));return b}));
 set("band-caption",(r?"Apresentações: "+fmt(r.n)+" · Branco: "+fmt(r.counts.em_branco)+" · Dupla: "+fmt(r.counts.multipla)+". ":"")+(chance(q,note)!=null?"CCI na nota "+fmt(note)+": "+pct(chance(q,note)):""));
 const overall=$("overall-bars");overall.replaceChildren();for(let i=0;i<5;i++){const row=node("div",null,"overall-row"),bar=node("div"),fill=node("span"),p=q.proporcao_alternativas?.[LETTERS[i]];fill.style.width=p==null?"0":p*100+"%";fill.style.background=COLORS[i];bar.append(fill);row.append(node("b",LETTERS[i]),bar,node("span",pct(p)));overall.append(row)}
}
function renderCart(){
 const items=cartEntries(),n=cart.length;for(const id of ["top-count","exam-count","mobile-count"])set(id,n);
 $("exam-empty").hidden=n>0;const ready=items.filter(e=>contentReady(e.content)).length,totalStats=items.filter(e=>e.question.origem==="inep_download_integral"&&e.question.total_respondentes!=null).length;
 set("ready-count",n?ready+"/"+n+" com conteúdo":"0 questões");$("open-format").disabled=!n;$("open-data").disabled=!n;$("clear-exam").disabled=!n;
 renderMetrics(items);
 $("exam-list").replaceChildren(...items.map((e,i)=>{
  const q=e.question,c=e.content,li=node("li",null,"exam-row");li.draggable=true;li.dataset.index=i;const handle=node("span","⋮⋮","drag-handle");handle.setAttribute("aria-hidden","true");const b=node("button",null,"exam-row-main");b.type="button";b.append(node("strong",q.ano+" · "+q.area+" · "+(q.printed!=null?"Q"+q.printed:"#"+(q.co_item??q.id))),node("small",(difficulty(q,pedagogy.scale)?fmt(difficulty(q,pedagogy.scale).score,1)+"/10 · ":"")+"TRI "+fmt(q.tri?.b_em_pontos_enem,1),"exam-row-difficulty"),node("small",(difficulty(q,pedagogy.scale)?difficulty(q,pedagogy.scale).label+" · ":"")+statusContent(c)));const diff=node("span",null,"row-diff");const d=difficulty(q,pedagogy.scale);if(d){diff.style.setProperty("--diff",d.color);diff.style.setProperty("--amount",d.score*10+"%");b.append(diff)};b.onclick=()=>openQuestion(q,true);
  const actions=node("div",null,"reorder-actions");for(const [label,fn,dis,aria] of [["↑",()=>move(i,i-1),i===0,"Subir questão"],["↓",()=>move(i,i+1),i===n-1,"Descer questão"],["×",()=>removeAt(i),false,"Remover questão"]]){const a=node("button",label);a.type="button";a.disabled=dis;a.setAttribute("aria-label",aria);a.onclick=fn;actions.append(a)}
  li.append(handle,node("span",String(i+1).padStart(2,"0"),"exam-order"),b,actions);
  li.ondragstart=ev=>{dragging=i;li.classList.add("dragging");ev.dataTransfer.setData("text/plain",String(i));ev.dataTransfer.effectAllowed="move"};
  li.ondragover=ev=>{ev.preventDefault();li.classList.add("dragover")};li.ondragleave=()=>li.classList.remove("dragover");li.ondrop=ev=>{ev.preventDefault();li.classList.remove("dragover");if(dragging!=null)move(dragging,i);dragging=null};li.ondragend=()=>{dragging=null;li.classList.remove("dragging");document.querySelectorAll(".dragover").forEach(x=>x.classList.remove("dragover"))};return li
 }));
 set("data-selection",n?n+" questões selecionadas · "+totalStats+" com estatísticas validadas":"Nenhuma questão selecionada. Adicione itens para gerar um pacote.");
}
function renderMetrics(items=cartEntries()){
 const p=Number($("profile-slider").value),qs=items.map(e=>e.question),m=examMetrics(qs,p),d=examDifficulty(qs,pedagogy.scale);
 set("exam-b",d.mean==null?"—":fmt(d.mean,1)+"/10");
 const eligible=qs.map(q=>({q,d:difficulty(q,pedagogy.scale)})).filter(x=>x.d),areas=new Set(eligible.map(x=>x.q.area));
 const triMean=areas.size===1&&eligible.length?eligible.reduce((sum,x)=>sum+x.d.b,0)/eligible.length:null;
 set("exam-tri-b",fmt(triMean,1));set("exam-tri-area",areas.size===1?AREAS[[...areas][0]]+" · pontos ENEM":areas.size>1?"Áreas diferentes":"");
 set("exam-b-coverage",d.count+" de "+d.total+" itens"+(d.reference?" · "+d.reference+" de referência":""));
 set("exam-scale-note",d.count?"Média das dificuldades normalizadas. Níveis pelo quintil de cada área; não é nota TRI.":"Selecione questões com parâmetro b válido.");
 set("exam-accuracy",m.accuracy==null?"—":fmt(m.accuracy,1)+"%");set("exam-a",fmt(m.aMean,2));set("profile-value",p);set("profile-estimate",m.probability==null?"Sem parâmetros válidos.":pct(m.probability)+" de acerto teórico médio · "+m.probabilityCount+" itens");
 const max=Math.max(1,...d.groups);$("diff-hist").replaceChildren(...d.groups.map((n,i)=>{const el=node("div",null,"hist-col"),bar=node("div");bar.style.setProperty("--clr",LEVELS[i].color);bar.style.height=String(Math.max(2,n/max*36))+"px";el.append(node("b",n),bar,node("span",LEVELS[i].short));return el}));
}
function orderCart(mode){
 if(mode==="random"){for(let i=cart.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[cart[i],cart[j]]=[cart[j],cart[i]]}}
 else if(mode==="area")cart.sort((a,b)=>a.area.localeCompare(b.area)||a.ano-b.ano||String(a.id).localeCompare(String(b.id)));
 else if(mode)cart.sort((a,b)=>mode==="easy"?(difficulty(a,pedagogy.scale)?.score??Infinity)-(difficulty(b,pedagogy.scale)?.score??Infinity):(difficulty(b,pedagogy.scale)?.score??-Infinity)-(difficulty(a,pedagogy.scale)?.score??-Infinity));
 $("sort-exam").value="";persist();renderCart();renderFormat()
}
async function loadSelected(){const snapshot=[...cart];for(let i=0;i<snapshot.length;i+=4)await Promise.all(snapshot.slice(i,i+4).map(hydrate));renderCart();return cartEntries()}
function readSettings(){for(const el of document.querySelectorAll("[data-setting]")){const k=el.dataset.setting;if(el.type==="checkbox")settings[k]=el.checked;else if(["fontSize","margin","columns","spacing","questionGap"].includes(k)){const n=Number(el.value);if(Number.isFinite(n)&&el.value!=="")settings[k]=n}else settings[k]=el.value}settings.fontSize=Math.max(9,Math.min(16,settings.fontSize||11));settings.margin=Math.max(10,Math.min(30,settings.margin||18));settings.columns=settings.columns===2?2:1;$("exam-title").value=settings.title;persist()}
function fillSettings(){for(const e of document.querySelectorAll("[data-setting]")){if(e.type==="checkbox")e.checked=!!settings[e.dataset.setting];else e.value=settings[e.dataset.setting]??""}}
function previewBlocks(root,blocks,s){
 for(const b of blocks){if(b.kind==="pagebreak"){root.append(node("div","", "paper-break"));continue}
  if(b.kind==="image"){root.append(imageElement(b.image));continue}
  const p=node("p",b.text,b.title?"paper-title":b.heading?"heading":"");if(b.bold)p.style.fontWeight="bold";if(b.italic)p.style.fontStyle="italic";if(b.align)p.style.textAlign=b.align;if(b.small)p.style.fontSize=".83em";p.style.marginTop=(b.gapBefore||0)+"pt";if(b.option)p.style.marginLeft="5px";root.append(p)
 }
}
function renderFormat(){
 if(!$("format-dialog").open)return;const items=cartEntries(),missing=missingItems(items),ready=items.length-missing.length,recortes=items.filter(e=>e.content?.modo==="facsimile").length,essential=items.some(e=>e.content?.modo==="facsimile"||LETTERS.some(l=>!e.content?.alternativas?.[l]?.trim()&&e.content?.altImages?.[l]?.length));
 set("format-ready",ready+" de "+items.length+" questões com conteúdo"+(missing.length?" · "+missing.length+" pendente(s)":" · Pronta para personalização"));
 $("custom-marker-wrap").hidden=settings.marker!=="custom";set("label-example",LETTERS.map((l,i)=>marker(l,i,settings)).join("   "));set("preview-columns",settings.columns+" coluna"+(settings.columns===2?"s":""));
 const paper=$("document-preview");paper.replaceChildren();paper.style.fontFamily=settings.font+",sans-serif";paper.style.fontSize=settings.fontSize+"pt";paper.style.lineHeight=settings.spacing;const model=documentModel(items,settings);
 previewBlocks(paper,model.header,settings);const body=node("div",null,"paper-body"+(settings.columns===2?" cols-2":""));previewBlocks(body,model.blocks,settings);paper.append(body);if(model.key.length){paper.append(node("div",null,"paper-break"),node("h3","GABARITO"));previewBlocks(paper,model.key,settings)}
 for(const id of ["export-docx","export-pdf","export-txt","copy-prova"])$(id).disabled=missing.length>0||!items.length||(!settings.includeImages&&essential)||(id==="export-txt"&&recortes>0);
 $("export-outline").hidden=!missing.length;set("export-status",missing.length?"Edite ou importe os itens pendentes para exportar uma prova completa.":!settings.includeImages&&essential?"Há questões que dependem de imagens: ative figuras para exportar.":recortes?recortes+" recorte(s) original(is): DOCX/PDF disponíveis; TXT exige texto editável.":"Prévia editável · DOCX mantém parágrafos e figuras.");}
function openFormat(){if(!cart.length)return;fillSettings();$("format-dialog").showModal();renderFormat();hydrateCart()}
async function exportDoc(type){
 const items=await loadSelected(),missing=missingItems(items);if(missing.length&&type!=="outline"){set("export-status","Há "+missing.length+" questão(ões) sem conteúdo. Complete-as antes de exportar.");return}
 const s={...settings},model=documentModel(items,s,{outline:type==="outline"}),base=filename(s);
 const buttons=["export-docx","export-pdf","export-txt","copy-prova","export-outline"];buttons.forEach(id=>$(id).disabled=true);set("export-status","Gerando "+type.toUpperCase()+"…");
 try{
   if(type==="outline"){saveFile(plainDocument(model),base+"-roteiro.txt","text/plain;charset=utf-8")}
   else if(type==="copy"){const mode=await copyDocument(model);toast(mode==="rich"?"Prova copiada com formatação. Cole no Word ou Google Docs.":"Texto copiado. Para preservar figuras, use DOCX.")}
   else{
    const make=m=>type==="docx"?makeDocx(m):type==="pdf"?makePdf(m):Promise.resolve(plainDocument(m));
    const result=await make(model),ext=type;
    if(s.keyMode==="separate"){const ky=await make(keyModel(items,s)),zip=await makeZip({[base+"."+ext]:result,[base+"-gabarito."+ext]:ky});saveFile(zip,base+"-prova-e-gabarito.zip","application/zip")}
    else saveFile(result,base+"."+ext,type==="pdf"?"application/pdf":type==="txt"?"text/plain;charset=utf-8":"application/vnd.openxmlformats-officedocument.wordprocessingml.document")
   }
   set("export-status","Exportação concluída.");toast("Exportação concluída.")
 }catch(e){set("export-status","Falha: "+String(e.message||e));toast("Não foi possível exportar. "+String(e.message||e))}
 finally{buttons.forEach(id=>$(id).disabled=false);renderFormat()}
}
function openEdit(){
 if(!current?.content)return;editing=current;editDraft=structuredClone(current.content);if(!editDraft.alternativas)editDraft.alternativas=Object.fromEntries(LETTERS.map(l=>[l,""]));editDraft.altImages=editDraft.altImages||{};editDraft.imagens=editDraft.imagens||[];
 $("edit-mode").value=editDraft.modo||"texto";$("edit-mode").querySelector('[value="facsimile"]').disabled=!editDraft.facsimile?.data;
 $("edit-base").value=editDraft.texto_base||"";$("edit-command").value=editDraft.comando||"";$("edit-reference").value=editDraft.referencia||"";$("edit-reviewed").checked=editDraft.status==="revisado_professor";$("edit-figures").value="";
 renderEditAlternatives();renderEditImages();$("edit-dialog").showModal();$("edit-text-fields").hidden=$("edit-mode").value==="facsimile"
}
async function fileImage(file,slot){
 if(!file.type.startsWith("image/")||file.size>12*1024*1024)throw Error("Selecione uma imagem de até 12 MB");
 const bm=await createImageBitmap(file),scale=Math.min(1,1600/Math.max(bm.width,bm.height)),canvas=document.createElement("canvas");canvas.width=Math.round(bm.width*scale);canvas.height=Math.round(bm.height*scale);const ctx=canvas.getContext("2d");ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bm,0,0,canvas.width,canvas.height);bm.close();
 return {data:canvas.toDataURL("image/png"),alt:file.name,slot,width:canvas.width,height:canvas.height}
}
function renderEditImages(){
 const container=$("edit-figure-list");container.replaceChildren();(editDraft.imagens||[]).forEach((img,i)=>{const b=node("button",(img.alt||"Figura")+" ×");b.type="button";b.onclick=()=>{editDraft.imagens.splice(i,1);renderEditImages()};container.append(b)});
 for(const l of LETTERS){const box=$("edit-img-"+l);if(!box)continue;box.replaceChildren();(editDraft.altImages[l]||[]).forEach((img,i)=>{const b=node("button",(img.alt||"Figura")+" ×");b.type="button";b.onclick=()=>{editDraft.altImages[l].splice(i,1);renderEditImages()};box.append(b)})}
}
function renderEditAlternatives(){
 $("edit-alternatives").replaceChildren(...LETTERS.map(l=>{const row=node("div",null,"alt-edit-row"),body=node("div"),ta=node("textarea");ta.rows=2;ta.id="edit-alt-"+l;ta.value=editDraft.alternativas[l]||"";ta.setAttribute("aria-label","Alternativa "+l);const label=node("label","Figura da alternativa "+l),input=node("input");input.type="file";input.accept="image/*";input.multiple=true;input.onchange=async()=>{try{editDraft.altImages[l]=[...(editDraft.altImages[l]||[]),...await Promise.all([...input.files].map(f=>fileImage(f,l)))];renderEditImages()}catch(e){toast(e.message)}input.value=""};label.append(input);const imgs=node("div",null,"file-list");imgs.id="edit-img-"+l;body.append(ta,label,imgs);row.append(node("strong",l),body);return row}))
}
async function saveEdit(){
 if(!editing)return;const c=editDraft;c.modo=$("edit-mode").value;c.texto_base=$("edit-base").value;c.comando=$("edit-command").value;c.referencia=$("edit-reference").value;LETTERS.forEach(l=>c.alternativas[l]=$("edit-alt-"+l).value);
 c.status=contentReady(c)?($("edit-reviewed").checked?"revisado_professor":"edicao_local_revisar"):"pendente";if(!c.source)c.source={nome:"Edição local",url:PROOFS+"/"+editing.question.ano};
 overrides[key(editing.question)]=structuredClone(c);editing.content=structuredClone(c);entries.set(key(editing.question),editing);await persistOverrides();$("edit-dialog").close();if(current&&key(current.question)===key(editing.question)){current=editing;renderDetail(current)}renderCart();renderList();renderFormat();toast(contentReady(c)?"Conteúdo salvo.":"Rascunho salvo; ainda há campos pendentes.")
}
async function restoreContent(){if(!editing||!confirm("Restaurar o conteúdo da fonte? As edições locais deste item serão substituídas."))return;delete overrides[key(editing.question)];entries.delete(key(editing.question));await persistOverrides();$("edit-dialog").close();openQuestion(editing.question,false);renderCart()}
async function doPDF(file){if(!current)return;const e=current,ref=e.refs?.pdf?.[0];if(!ref)return;set("pdf-message","Lendo o caderno e preparando a questão…");$("pdf-auto").disabled=true;try{const c=await importPDF(e.question,ref,file,$("pdf-mode").value);overrides[key(e.question)]=c;e.content=c;entries.set(key(e.question),e);await persistOverrides();if(current===e)renderDetail(e);renderCart();toast(c.modo==="facsimile"?"Recorte original importado.":"Rascunho extraído; revise os campos.")}catch(err){set("pdf-message","Não foi possível importar: "+err.message+" Se a leitura online falhar, abra o PDF oficial e selecione o arquivo baixado.");toast("Confira o arquivo PDF indicado.")}finally{$("pdf-auto").disabled=false;$("pdf-file").value=""}}
function openData(){renderCart();$("data-dialog").showModal()}
async function exportData(type){
 if(!cart.length){set("data-status","Adicione questões à prova para exportar os dados.");return}
 const w=$("data-width").value,widths=w==="all"?WIDTHS:[Number(w)],base=filename(settings);set("data-status","Preparando dados…");
 try{const items=await loadSelected(),files=dataFiles(items,settings,widths);
  if(type==="zip")saveFile(await makeZip(files),base+"-dados.zip","application/zip");
  else if(type==="sqlite")saveFile(await makeSQLite(items,settings,widths),base+"-dados.sqlite","application/x-sqlite3");
  else saveFile(files[type],base+"-"+type,"text/tab-separated-values;charset=utf-8");
  set("data-status","Arquivo gerado. As colunas de estatísticas não publicadas permanecem vazias.");toast("Dados exportados.")
 }catch(e){set("data-status","Não foi possível exportar: "+String(e.message||e))}
}
async function init(){
 restore();overrides=await readOverrides();$("exam-title").value=settings.title;renderCart();set("bank-status","Carregando acervo…");
 try{[overview,taxonomy,pedagogy,aiInfo]=await Promise.all([getOverview(),getTaxonomy(),getPedagogy(),semanticAvailable()]);$("ai-engine").querySelector('option[value="neural"]').disabled=!aiInfo.neural;if(!aiInfo.neural)$("ai-engine").querySelector('option[value="neural"]').textContent="Neural E5 · índice indisponível";$("ai-engine").querySelector('option[value="lite"]').disabled=!aiInfo.lite;if(!aiInfo.lite&&aiInfo.neural)$("ai-engine").value="neural";renderCart();set("edition-progress",overview.official.length+"/17 edições validadas · "+fmt(overview.content.reduce((a,b)=>a+b.n_itens,0))+" conteúdos vinculados");
  if(!overview.years.length)throw Error("Nenhuma edição disponível");
  $("year").replaceChildren(new Option("Todas as edições","all"),...overview.years.map(y=>new Option(y+(overview.official.some(e=>e.ano===y)?" · INEP":" · referência"),String(y))));
  $("year").value=String(overview.years.includes(2023)?2023:overview.official.at(0)?.ano||overview.years[0]);refreshSkills();await changeYear();
 }catch(e){set("bank-status","Acervo indisponível: "+e.message)}
 $("repo-data-link").href="https://github.com/rizomaeducacao/ENEM/tree/data/microdados-v2/dados/v2";$("catalog-link").href=roots.reference+"/catalogo.csv";hydrateCart()
}
$("year").onchange=()=>changeYear();
$("area").onchange=()=>{refreshThemeFilters();refreshSkills();applyFilters()};
$("mode-word").onclick=()=>setSearchMode("word");$("mode-ai").onclick=()=>setSearchMode("ai");$("ai-go").onclick=runAI;$("ai-query").onkeydown=e=>{if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){e.preventDefault();runAI()}};$("ai-engine").onchange=()=>{set("ai-status",$("ai-engine").value==="neural"?"Modelo neural multilíngue: download inicial de cerca de 135 MB. A consulta é processada no dispositivo.":"Modelo leve de associação semântica, treinado no acervo. Não envia tua consulta.");};
$("discipline").onchange=()=>{refreshThemeFilters();applyFilters()};
$("topic").onchange=applyFilters;
$("skill").onchange=()=>{renderSelectedSkill();applyFilters()};for(const id of ["difficulty","only-content","only-validated","hide-canceled","sort-bank"])$(id).onchange=applyFilters;$("search").oninput=applyFilters;$("reset-filters").onclick=resetFilters;
$("prev-page").onclick=()=>{page--;renderList()};$("next-page").onclick=()=>{page++;renderList()};$("detail-add").onclick=()=>{if(current)toggleCart(current.question)};$("edit-current").onclick=openEdit;
for(const b of document.querySelectorAll("[data-detail-tab]"))b.onclick=()=>switchTab(b.dataset.detailTab);
for(const b of document.querySelectorAll("[data-mobile]"))b.onclick=()=>mobile(b.dataset.mobile);
$("jump-exam").onclick=()=>{if(innerWidth<=700)mobile("exam");else $("exam-panel").scrollIntoView({behavior:"smooth",block:"start"})};
$("clear-exam").onclick=()=>{if(cart.length&&confirm("Remover todas as questões da prova? As edições locais serão mantidas.")){cart=[];persist();renderCart();renderList();if(current)renderAddButton(current.question)}};
$("sort-exam").onchange=()=>orderCart($("sort-exam").value);$("exam-title").oninput=()=>{settings.title=$("exam-title").value;persist()};$("profile-slider").oninput=()=>renderMetrics();
for(const id of ["curve-width","curve-den","curve-note","show-cci"])$(id).oninput=renderChart;$("curve-chart").onclick=e=>{if(!chartScale)return;const rect=$("curve-chart").getBoundingClientRect(),v=(e.clientX-rect.left)/rect.width*720,m=chartScale;const n=Math.min(1999,Math.max(-100,Math.round(m.min+(v-m.X0)/m.W*(m.max-m.min))));$("curve-note").value=n;renderChart()};
$("item-json").onclick=()=>{if(current)saveFile(JSON.stringify(current.question,null,2),"enem-"+current.question.ano+"-"+current.question.id+".json","application/json")};
$("pdf-auto").onclick=()=>doPDF(null);$("pdf-file").onchange=()=>{const f=$("pdf-file").files[0];if(f)doPDF(f)};
$("open-format").onclick=openFormat;for(const e of document.querySelectorAll("[data-setting]"))e.oninput=()=>{readSettings();renderFormat()};for(const [id,tp] of [["export-docx","docx"],["export-pdf","pdf"],["export-txt","txt"],["copy-prova","copy"],["export-outline","outline"]])$(id).onclick=()=>exportDoc(tp);
$("edit-mode").onchange=()=>$("edit-text-fields").hidden=$("edit-mode").value==="facsimile";$("edit-figures").onchange=async()=>{try{editDraft.imagens.push(...await Promise.all([...$("edit-figures").files].map(f=>fileImage(f,"base"))));renderEditImages()}catch(e){toast(e.message)}$("edit-figures").value=""};$("save-content").onclick=saveEdit;$("reset-content").onclick=restoreContent;
$("open-data").onclick=openData;$("about-data").onclick=openData;$("download-pack").onclick=()=>exportData("zip");$("download-sqlite").onclick=()=>exportData("sqlite");for(const a of document.querySelectorAll("[data-tsv]"))a.onclick=()=>exportData(a.dataset.tsv);
for(const b of document.querySelectorAll("[data-close]"))b.onclick=()=>$(b.dataset.close).close();
init();
