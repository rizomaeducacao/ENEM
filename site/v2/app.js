const OFFICIAL="https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/data/microdados-v2/dados/v2";
const REFERENCE="https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/codex/microdados-v2/dados/v2-referencia";
const ROOT=window.ENEM_V2_CONFIG?.data||OFFICIAL, REF=window.ENEM_V2_CONFIG?.reference||REFERENCE;
const BOOKLETS=window.ENEM_V2_CONFIG?.booklets||"https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/codex/microdados-v2/dados/v2-cadernos";
const pdfCache=new Map();
const PROOFS="https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos";
const LETTERS=["A","B","C","D","E"], COLORS=["#d84a31","#176a99","#5f942b","#8751bc","#bc7900"];
const $=id=>document.getElementById(id), fmt=n=>n==null?"—":Number(n).toLocaleString("pt-BR"), num=(n,d=3)=>n==null?"—":Number(n).toLocaleString("pt-BR",{maximumFractionDigits:d}), pct=n=>Number.isFinite(n)?num(n*100,1)+"%":"—";
let years=[], reference=[], list=[], current=null, requestId=0, currentOfficial=false, domains={min:250,max:1000}, viewMeta=null;
async function get(root,path){const r=await fetch(root+"/"+path);if(!r.ok)throw Error("HTTP "+r.status);return r.json()}
const option=(text,value)=>new Option(text,value);
const set=(id,t)=>$(id).textContent=t;
const node=(tag,t,cls)=>{const el=document.createElement(tag);if(t!=null)el.textContent=t;if(cls)el.className=cls;return el};
function refItem(raw,year,fields,posfields){const x=Object.fromEntries(fields.map((k,i)=>[k,raw[i]]));return {...x,ano:year,tri:{a_discriminacao:x.a,b_dificuldade:x.b,c_chute:x.c,b_em_pontos_enem:x.b_em_pontos_enem},contagens:null,proficiencia:null,total_respondentes:null,percentual_acerto:null,origem:"espelho_publico_nao_verificado",posicoes:(x.posicoes||[]).map(p=>Object.fromEntries(posfields.map((k,i)=>[k,p[i]]))),cci:x.anulado_ou_abandonado?null:(x.a!=null&&x.b!=null&&x.c!=null&&x.a>0&&x.c>=0&&x.c<1?{}:null),conteudo:{status:"pendente_vinculacao_pdf",pagina_oficial:PROOFS+"/"+year}}}
async function init(){
 const [a,b]=await Promise.allSettled([get(ROOT,"indice.json"),get(REF,"indice.json")]);
 years=a.status==="fulfilled"?a.value.anos.filter(y=>y.status==="validado_inep"):[];reference=b.status==="fulfilled"?b.value.anos:[];
 set("progresso",years.length+"/17");$("progress-bar").style.width=years.length/17*100+"%";$("catalog-download").href=REF+"/catalogo.csv";
 const choices=[...new Set([...years,...reference].map(y=>y.ano))].sort((a,b)=>b-a);
 if(!choices.length){set("status","Nenhuma edição carregada. Confira a disponibilidade da fonte.");return}
 $("ano").replaceChildren(...choices.map(y=>option(y+(years.some(x=>x.ano===y)?" · validada":" · referência"),y)));
 if(years.length)$("ano").value=String(Math.max(...years.map(y=>y.ano)));
 await loadYear();
}
async function loadYear(){
 const token=++requestId, y=Number($("ano").value);current=null;list=[];$("detail").hidden=true;set("status","Carregando edição "+y+"…");$("item").replaceChildren();
 try{
 const official=years.some(x=>x.ano===y);
 const index=await get(official?ROOT:REF,official?y+"/indice.json":y+".json");
 if(token!==requestId)return;
 if(official&&index.status!=="validado_inep")throw Error("Edição ainda não validada");
 currentOfficial=official;list=official?Object.entries(index.areas).flatMap(([area,items])=>items.map(x=>({...x,area,ano:y}))):index.itens.map(x=>refItem(x,y,index.colunas,index.colunas_posicoes));
 set("status",official?"BASE INTEGRAL VALIDADA · Frequências calculadas dos microdados do INEP.":"CATÁLOGO DE REFERÊNCIA · Metadados de espelho público ainda não conferidos contra o ZIP oficial. Sem frequências de respostas.");
 filterItems();
 }catch(e){if(token===requestId)set("status","Não foi possível carregar a edição. "+e.message)}
}
function filterItems(){
 const area=$("area").value,q=$("busca").value.trim().toUpperCase();
 const choices=list.filter(x=>x.area===area&&(!q||String(x.co_item??x.id).includes(q)||x.id.toUpperCase().includes(q)||(/^H\d+$/.test(q)&&x.habilidade===Number(q.slice(1)))));
 $("item").replaceChildren(...choices.map(x=>option((x.co_item??x.id)+(x.id!==String(x.co_item)?" · variante":"")+(x.habilidade!=null?" · H"+String(x.habilidade).padStart(2,"0"):""),x.id)));
 if(!choices.length){$("detail").hidden=true;return}loadItem();
}
async function loadItem(){
 const token=++requestId, x=list.find(x=>x.area===$("area").value&&x.id===$("item").value);if(!x)return;
 try {const q=currentOfficial?await get(ROOT,[x.ano,x.area,x.id+".json"].join("/")):x;if(token!==requestId)return;current=q;render(q)}catch(e){if(token===requestId){$("detail").hidden=true;set("status","Falha ao carregar o item: "+e.message)}}
}
function render(q){
 $("detail").hidden=false;set("question-label",q.ano+" / "+q.area+(currentOfficial?" / INEP VALIDADO":" / REFERÊNCIA PROVISÓRIA"));set("qid","Item "+(q.co_item??q.id));
 set("qmeta",[q.habilidade!=null?"Habilidade "+q.habilidade:"Habilidade não definida",q.gabarito?"Gabarito "+q.gabarito:"Sem gabarito ativo",q.anulado_ou_abandonado?"Anulado / abandonado":null].filter(Boolean).join(" · "));
 const t=q.tri;set("a",num(t.a_discriminacao));set("b",num(t.b_dificuldade));set("bnote",t.b_em_pontos_enem==null?"":num(t.b_em_pontos_enem,1)+" pontos na escala ENEM");set("c",pct(t.c_chute));set("n",fmt(q.total_respondentes));set("accuracy",q.percentual_acerto!=null?num(q.percentual_acerto,1)+"% de acertos":"");
 $("source-link").href=q.conteudo?.pagina_oficial||PROOFS+"/"+q.ano;$("source-link").textContent="Provas oficiais ↗";
 $("curves-download").hidden=!currentOfficial;$("curves-download").href=ROOT+"/"+q.ano+"/curvas.csv.gz";
 const content=$("question-content");content.replaceChildren();const c=q.conteudo||{};
 if(c.status==="validado"||c.status==="publicado"){
  if(c.texto_base)content.append(node("p",c.texto_base));if(c.comando)content.append(node("p",c.comando));
  const ul=node("ul");for(const l of LETTERS)ul.append(node("li",l+" · "+(c.alternativas?.[l]||"—")));content.append(ul);
 }else{content.append(node("div","O enunciado completo ainda está em etapa de vinculação ao caderno oficial. Acesse as provas pelo link acima; nenhum texto foi inferido.","pending"))}
 $("positions").replaceChildren(...(q.posicoes||[]).map(p=>{const r=node("tr");for(const v of [p.co_prova+(p.cor?" · "+p.cor:""),p.posicao_inep,p.lingua===0?"Inglês":p.lingua===1?"Espanhol":"—"])r.append(node("td",v));return r}));
 renderChart(); loadPDFReference(q);
}
async function loadPDFReference(q){
 try{
  if(!pdfCache.has(q.ano))pdfCache.set(q.ano,get(BOOKLETS,q.ano+".json").catch(()=>null));
  const doc=await pdfCache.get(q.ano);if(current!==q||!doc)return;
  const refs=doc.referencias_itens?.[q.area+"/"+q.id]||[];
  const chosen=refs.find(x=>x.status==="posicao_conferida_itens_inep");
  if(!chosen)return;
  const url=chosen.pdf+"#page="+chosen.pagina;
  $("source-link").href=url;$("source-link").textContent="Abrir questão no PDF ↗";
  const box=node("p"),a=node("a","Questão "+chosen.numero_caderno+" · caderno "+chosen.caderno_impresso+" · página "+chosen.pagina+" ↗");
  a.href=url;a.target="_blank";a.rel="noopener";box.append(a);$("question-content").prepend(box);
 }catch(e){/* no source reference yet; keep official year page */}
}
function getBand(q,row,width,den){
 const counts=Object.fromEntries(q.proficiencia.colunas.slice(1).map((k,i)=>[k,row[i+1]]));
 const nValid=LETTERS.reduce((s,k)=>s+counts[k],0),total=nValid+counts.em_branco+counts.multipla, n=den==="valid"?nValid:total;return {start:row[0],n,total,nValid,counts,values:LETTERS.map(k=>n?counts[k]/n:null)};
}
function chance(q,n){const t=q.tri;return q.cci?t.c_chute+(1-t.c_chute)/(1+Math.exp(-t.a_discriminacao*((n-500)/100-t.b_dificuldade))):null}
const ns="http://www.w3.org/2000/svg";
function svg(tag,attrs={},label){const x=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))x.setAttribute(k,v);if(label!=null)x.textContent=label;return x}
function renderChart(){
 if(!current)return;const q=current,w=Number($("faixa").value),note=Number($("nota").value),den=$("den").value,rows=(q.proficiencia?.serie?.[String(w)]||[]).map(r=>getBand(q,r,w,den));
 const X0=54,X1=860,Y0=18,Y1=292,W=X1-X0,H=Y1-Y0;
 const min=rows.length?Math.min(300,Math.floor(rows[0].start/50)*50):250,max=rows.length?Math.max(850,Math.ceil((rows.at(-1).start+w)/50)*50):1000;
 domains={min,max};viewMeta={X0,X1,W,min,max};const x=n=>X0+(n-min)/(max-min)*W,y=p=>Y1-H*p;
 const chart=$("chart");chart.replaceChildren();
 for(let i=0;i<=5;i++){let p=i/5;chart.append(svg("line",{x1:X0,x2:X1,y1:y(p),y2:y(p),stroke:"#e0e0d8"}),svg("text",{x:X0-8,y:y(p)+4,"text-anchor":"end",fill:"#686861","font-size":11},Math.round(p*100)+"%"))}
 const step=(max-min)>950?200:100;
 for(let j=Math.ceil(min/step)*step;j<=max;j+=step)chart.append(svg("line",{x1:x(j),x2:x(j),y1:Y0,y2:Y1,stroke:"#efefe9"}),svg("text",{x:x(j),y:Y1+19,"text-anchor":"middle",fill:"#686861","font-size":11},j));
 chart.append(svg("text",{x:(X0+X1)/2,y:333,"text-anchor":"middle",fill:"#454540","font-size":12},"Proficiência na escala ENEM"));
 if(rows.length)for(let i=0;i<5;i++){let paths=[],part=[],last=null;for(const r of rows){let v=r.values[i];if(v==null||last!=null&&r.start-last!==w){if(part.length)paths.push(part);part=[]}if(v!=null)part.push([x(r.start+w/2),y(v)]);last=r.start}if(part.length)paths.push(part);for(const p of paths){if(p.length===1)chart.append(svg("circle",{cx:p[0][0],cy:p[0][1],r:2.5,fill:COLORS[i]}));else chart.append(svg("polyline",{points:p.map(a=>a.join(",")).join(" "),fill:"none",stroke:COLORS[i],"stroke-width":LETTERS[i]===q.gabarito?3:1.6,"stroke-linejoin":"round","stroke-linecap":"round"}))}}
 if(q.cci&&$("cci").checked){const points=[];for(let n=min;n<=max;n+=5)points.push(x(n)+","+y(chance(q,n)));chart.append(svg("polyline",{points:points.join(" "),fill:"none",stroke:"#1c1c1a","stroke-width":2,"stroke-dasharray":"6 5"}))}
 if(Number.isFinite(note)&&note>=min&&note<=max){chart.append(svg("line",{x1:x(note),x2:x(note),y1:Y0,y2:Y1,stroke:"#232322","stroke-width":1,"stroke-dasharray":"3 3"}))}
 const legend=$("legend");legend.replaceChildren();if(rows.length)for(let i=0;i<5;i++){const s=node("span");const k=node("i");k.style.setProperty("--color",COLORS[i]);s.append(k,document.createTextNode(LETTERS[i]+(LETTERS[i]===q.gabarito?" · correta":"")));legend.append(s)}if(q.cci&&$("cci").checked)legend.append(node("span","- - CCI teórica"));
 set("graph-note",rows.length?"Clique no gráfico ou digite uma proficiência. Intervalos sem amostra suficiente não são conectados.":"Sem curva empírica publicada para este item. A CCI, quando presente, é apenas teórica.");
 const start=Number.isFinite(note)?Math.floor(note/w)*w:null,r=rows.find(v=>v.start===start);set("band-title",start!=null?"Faixa ["+start+", "+(start+w)+")":"Faixa selecionada");set("band-n",r?fmt(r.n)+" candidatos no denominador":"Sem frequência publicada");
 $("band").replaceChildren(...LETTERS.map((l,i)=>{const box=node("article");box.style.setProperty("--clr",COLORS[i]);box.append(node("span",l+(l===q.gabarito?" · ✓":"")),node("strong",r?pct(r.values[i]):"—"),node("small",r?fmt(r.counts[l])+" marcas":"sem dado"));return box}));
 set("band-description",(r?"Total apresentado: "+fmt(r.total)+". Branco: "+fmt(r.counts.em_branco)+" · dupla marcação: "+fmt(r.counts.multipla)+". ":"")+(q.cci&&Number.isFinite(note)?"Probabilidade teórica de acerto na nota "+num(note,1)+": "+pct(chance(q,note))+".":""));
}
$("ano").addEventListener("change",loadYear);$("area").addEventListener("change",filterItems);$("busca").addEventListener("input",filterItems);$("item").addEventListener("change",loadItem);for(const i of ["faixa","den","nota","cci"])$(i).addEventListener("input",renderChart);
$("chart").addEventListener("click",e=>{if(!viewMeta)return;const rect=$("chart").getBoundingClientRect(),p=(e.clientX-rect.left)/rect.width*880,m=viewMeta,n=m.min+(p-m.X0)/m.W*(m.max-m.min);$("nota").value=String(Math.min(1999,Math.max(-100,Math.round(n))));renderChart()});
$("json-download").addEventListener("click",()=>{if(!current)return;const u=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:"application/json"})),a=node("a");a.href=u;a.download="enem-"+current.ano+"-"+current.area+"-"+current.id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)});
init();
