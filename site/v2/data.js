export const AREAS = {CH:"Ciências Humanas",LC:"Linguagens",CN:"Ciências da Natureza",MT:"Matemática"};
export const LETTERS = ["A","B","C","D","E"];
export const WIDTHS=[1,5,10,25,50];
const raw="https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/";
const config=globalThis.ENEM_V2_CONFIG||{};
export const roots={
 data:config.data||raw+"data/microdados-v2/dados/v2",
 reference:config.reference||raw+"codex/microdados-v2/dados/v2-referencia",
 booklets:config.booklets||raw+"codex/microdados-v2/dados/v2-cadernos",
 content:config.content||raw+"content/microdados-v2/dados/v2-conteudo",
 topics:config.topics||raw+"content/microdados-v2/dados/v2-assuntos",
 pedagogy:config.pedagogy||raw+"content/microdados-v2/dados/v2-pedagogia",
 semantic:config.semantic||raw+"content/microdados-v2/dados/v2-semantica",
 semanticLite:config.semanticLite||raw+"content/microdados-v2/dados/v2-semantica-leve"
};
export const PROOFS="https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos";
const memo=new Map();
export async function json(url,{optional=false}={}){
 if(!memo.has(url))memo.set(url,fetch(url).then(r=>{if(!r.ok)throw Error("HTTP "+r.status);return r.json()}).catch(e=>{memo.delete(url);throw e}));
 try{return await memo.get(url)}catch(e){if(optional)return null;throw e}
}
export const key=q=>[q.ano,q.area,q.id].join("/");
export function refItem(raw,year,fields,posFields){
 const r=Object.fromEntries(fields.map((k,i)=>[k,raw[i]]));
 return {...r,ano:year,tri:{a_discriminacao:r.a,b_dificuldade:r.b,c_chute:r.c,b_em_pontos_enem:r.b_em_pontos_enem},contagens:null,proficiencia:null,total_respondentes:null,percentual_acerto:null,origem:"espelho_publico_nao_verificado",posicoes:(r.posicoes||[]).map(p=>Object.fromEntries(posFields.map((k,i)=>[k,p[i]]))),cci:validCCI(r.a,r.b,r.c,r.anulado_ou_abandonado)?{modelo:"logistico_3pl"}:null,conteudo:{status:"pendente",pagina_oficial:PROOFS+"/"+year}};
}
export function validCCI(a,b,c,cancel=false){return !cancel&&[a,b,c].every(Number.isFinite)&&a>0&&c>=0&&c<1}
export function chance(q,note){const t=q.tri||{};return validCCI(t.a_discriminacao,t.b_dificuldade,t.c_chute,q.anulado_ou_abandonado)?t.c_chute+(1-t.c_chute)/(1+Math.exp(-t.a_discriminacao*((note-500)/100-t.b_dificuldade))):null}
export function band(q,row,width,validOnly=false){
 const counts=Object.fromEntries(q.proficiencia.colunas.slice(1).map((k,i)=>[k,row[i+1]]));
 const valid=LETTERS.reduce((n,l)=>n+(counts[l]||0),0),n=valid+(counts.em_branco||0)+(counts.multipla||0),den=validOnly?valid:n;
 return {inicio:row[0],fim:row[0]+width,n,valid,den,counts,values:LETTERS.map(l=>den?(counts[l]||0)/den:null)}
}
export function examMetrics(items,nota=600){
 const finite=xs=>xs.filter(Number.isFinite);
 const b=finite(items.map(q=>q.tri?.b_em_pontos_enem)),a=finite(items.map(q=>q.tri?.a_discriminacao)),acc=finite(items.filter(q=>q.origem==="inep_download_integral").map(q=>q.percentual_acerto)),prob=finite(items.map(q=>chance(q,nota)));
 const mean=xs=>xs.length?xs.reduce((t,v)=>t+v,0)/xs.length:null;
 const groups=[0,0,0,0];b.forEach(x=>groups[x<450?0:x<550?1:x<650?2:3]++);
 return {count:items.length,bCount:b.length,bMean:mean(b),bMin:b.length?Math.min(...b):null,bMax:b.length?Math.max(...b):null,aMean:mean(a),accuracy:mean(acc),accuracyCount:acc.length,probability:mean(prob),probabilityCount:prob.length,groups};
}
let overview;
export async function getPedagogy(){const [matrix,scale]=await Promise.all([json(roots.pedagogy+"/habilidades.json?v=2",{optional:true}),json(roots.pedagogy+"/escala.json?v=2",{optional:true})]);return {matrix,scale}}
export async function getTaxonomy(){return await json(roots.topics+"/taxonomia.json",{optional:true})||{disciplinas:{},assuntos:{}}}
async function getYearTopics(year){return json(roots.topics+"/"+year+".json",{optional:true})}
export async function getItemTopics(q){if(q.topicInfo)return q.topicInfo;return (await getYearTopics(q.ano))?.itens?.[q.area+"/"+q.id]||null}
export async function getOverview(){
 if(overview)return overview;
 const [o,r,c]=await Promise.all([json(roots.data+"/indice.json",{optional:true}),json(roots.reference+"/indice.json",{optional:true}),json(roots.content+"/indice.json",{optional:true})]);
 const official=(o?.anos||[]).filter(x=>x.status==="validado_inep"),ref=r?.anos||[],content=c?.anos||[];
 overview={official,reference:ref,content,years:[...new Set([...official,...ref].map(x=>x.ano))].sort((a,b)=>b-a)};
 return overview
}
export async function loadYear(year){
 const o=await getOverview(),official=o.official.some(x=>x.ano===year);
 const [index,pdf,c,topics]=await Promise.all([json((official?roots.data:roots.reference)+"/"+year+(official?"/indice.json":".json")),json(roots.booklets+"/"+year+".json",{optional:true}),json(roots.content+"/"+year+".json",{optional:true}),getYearTopics(year)]);
 const list=official?Object.entries(index.areas).flatMap(([area,items])=>items.map(x=>({...x,area,ano:year,origem:"inep_download_integral"}))):index.itens.map(x=>refItem(x,year,index.colunas,index.colunas_posicoes));
 return {year,official,topicsAvailable:!!topics,list:list.map(q=>({...q,topicInfo:topics?.itens?.[q.area+"/"+q.id]||null,hasContent:!!c?.itens?.[q.area+"/"+q.id]?.length,hasPDF:!!pdf?.referencias_itens?.[q.area+"/"+q.id]?.length,printed:c?.itens?.[q.area+"/"+q.id]?.[0]?.numero_caderno??pdf?.referencias_itens?.[q.area+"/"+q.id]?.[0]?.numero_caderno??null}))};
}
export async function loadQuestion(q){
 const o=await getOverview(),available=o.official.some(x=>x.ano===q.ano);
 if(available&&(!q.posicoes||q.origem!=="inep_download_integral")){
  const full=await json(roots.data+"/"+key(q)+".json",{optional:true});
  if(full)return {...q,...full};
  if(q.origem==="inep_download_integral")throw Error("Item validado temporariamente indisponível");
 }
 if(!q.posicoes){
  const d=await loadYear(q.ano),found=d.list.find(x=>x.area===q.area&&x.id===q.id);
  if(found)return {...q,...found};
 }
 return q;
}
export async function contentRefs(q){
 const [c,pdf]=await Promise.all([json(roots.content+"/"+q.ano+".json",{optional:true}),json(roots.booklets+"/"+q.ano+".json",{optional:true})]);
 const refkey=q.area+"/"+q.id;
 const links=(c?.itens?.[refkey]||[]).filter(r=>{
   if(q.gabarito&&!q.anulado_ou_abandonado&&r.gabarito!==q.gabarito)return false;
   if(!q.posicoes?.length)return false;
   return (r.posicoes_conferidas||[]).some(p=>q.posicoes.some(qp=>qp.co_prova===p.co_prova&&qp.posicao_inep===p.posicao_inep));
 });
 return {links,pdf:(pdf?.referencias_itens?.[refkey]||[]).filter(r=>r.status==="posicao_conferida_itens_inep"),officialPage:PROOFS+"/"+q.ano};
}
