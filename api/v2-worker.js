// API v2, independente da API legada. GET e dados agregados exclusivamente.
const VALID = "validado_inep";
const DEFAULT_DATA = "https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/data/microdados-v2/dados/v2";
const DEFAULT_REF = "https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/codex/microdados-v2/dados/v2-referencia";
const DEFAULT_BOOKLETS="https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/codex/microdados-v2/dados/v2-cadernos";
const AREAS = ["CH","LC","CN","MT"], LETTERS = ["A","B","C","D","E"], WIDTHS = [1,5,10,25,50];
const CORS = {"access-control-allow-origin":"*","access-control-allow-methods":"GET, OPTIONS","access-control-allow-headers":"Content-Type","content-type":"application/json; charset=utf-8"};
const json = (body,status=200) => new Response(JSON.stringify(body), {status,headers:{...CORS,"cache-control":status===200?"public,max-age=300":"no-store"}});
class APIError extends Error {constructor(status,message){super(message);this.status=status}}
function integer(value,lo,hi,label,defaultValue) {
  if(value===null && defaultValue!==undefined)return defaultValue;
  if(value===null || !/^\d+$/.test(value)||!Number.isSafeInteger(Number(value))||Number(value)<lo||Number(value)>hi)
    throw new APIError(400,label+" inválido");
  return Number(value);
}
function year(p){return integer(p.get("ano"),2009,2025,"ano")}
function area(p,required=true){const s=(p.get("area")||"").toUpperCase();if(!s&&!required)return null;if(!AREAS.includes(s))throw new APIError(400,"area deve ser CH, LC, CN ou MT");return s}
function id(p){const s=p.get("id")||p.get("co_item")||"";if(!/^[0-9a-zA-Z-]{1,80}$/.test(s))throw new APIError(400,"id de item inválido");return s}
function base(value){return value.replace(/\/$/,"")}
async function load(root,path){
  const r=await fetch(root+"/"+path,{headers:{"accept":"application/json"}});
  if(r.status===404)throw new APIError(404,"Dados indisponíveis ou item não encontrado");
  if(!r.ok)throw new APIError(502,"Fonte temporariamente indisponível");
  return r.json();
}
async function index(root,y){
  const v=await load(root,y+"/indice.json");
  if(v.status!==VALID)throw new APIError(503,"Edição ainda não validada");
  return v
}
async function item(root,p){
  const y=year(p),a=area(p),ident=id(p),v=await index(root,y);
  let matches=v.areas[a].filter(x=>x.id===ident);
  if(!matches.length && p.has("co_item"))matches=v.areas[a].filter(x=>String(x.co_item)===ident);
  if(matches.length>1)throw new APIError(409,"CO_ITEM tem variantes; consulte /v2/questoes e use o id");
  if(!matches.length)throw new APIError(404,"Item não encontrado nesta edição/área");
  const q=await load(root,[y,a,matches[0].id+".json"].join("/"));
  if(q.origem!=="inep_download_integral")throw new APIError(503,"Origem ainda não validada");
  return q;
}
export function binDetails(q, width, row) {
  const [inicio,...values]=row, cols=q.proficiencia.colunas.slice(1);
  const counts=Object.fromEntries(cols.map((k,i)=>[k,values[i]]));
  const nValid=LETTERS.reduce((s,k)=>s+counts[k],0), n=nValid+counts.em_branco+counts.multipla;
  const proportions=Object.fromEntries(LETTERS.map(k=>[k,n?counts[k]/n:null]));
  const valid=Object.fromEntries(LETTERS.map(k=>[k,nValid?counts[k]/nValid:null]));
  return {inicio,fim_exclusivo:inicio+width,n_apresentados:n,n_validas:nValid,contagens:counts,proporcoes:proportions,proporcoes_validas:valid};
}
function cci(q,note){
  if(!q.cci)return null;
  const {a_discriminacao:a,b_dificuldade:b,c_chute:c}=q.tri;
  return c+(1-c)/(1+Math.exp(-a*((note-500)/100-b)));
}
export default {async fetch(request,env={}){
  if(request.method==="OPTIONS")return new Response(null,{status:204,headers:CORS});
  if(request.method!=="GET")return json({erro:"Método não permitido"},405);
  const u=new URL(request.url),p=u.searchParams,root=base(env.DATA_BASE||DEFAULT_DATA),ref=base(env.REFERENCE_BASE||DEFAULT_REF),booklets=base(env.BOOKLETS_BASE||DEFAULT_BOOKLETS);
  try{
    switch(u.pathname.replace(/\/$/,"")){
      case "":case "/v2":case "/v2/indice":{
        const v=await load(root,"indice.json");return json({...v,anos:v.anos.filter(x=>x.status===VALID)});
      }
      case "/v2/edicao":{const y=year(p);await index(root,y);return json(await load(root,y+"/manifest.json"))}
      case "/v2/questoes":{
        const y=year(p),a=area(p,false),v=await index(root,y);
        let rows=(a?[a]:AREAS).flatMap(k=>(v.areas[k]||[]).map(x=>({...x,area:k,ano:y})));
        if(p.has("co_item"))rows=rows.filter(x=>String(x.co_item)===p.get("co_item"));
        if(p.has("habilidade")){const h=integer(p.get("habilidade"),1,30,"habilidade");rows=rows.filter(x=>x.habilidade===h)}
        for(const [key,field,op] of [["acerto_min","percentual_acerto","min"],["acerto_max","percentual_acerto","max"]]){
          if(p.has(key)){const n=Number(p.get(key));if(p.get(key)===""||!Number.isFinite(n)||n<0||n>100)throw new APIError(400,key+" inválido");rows=rows.filter(x=>x[field]!=null&&(op==="min"?x[field]>=n:x[field]<=n))}
        }
        const page=integer(p.get("pagina"),1,10000,"pagina",1),limit=integer(p.get("limite"),1,100,"limite",50);
        return json({ano:y,total:rows.length,pagina:page,limite:limit,questoes:rows.slice((page-1)*limit,page*limit)})
      }
      case "/v2/questao":return json(await item(root,p));
      case "/v2/curva":{
        const q=await item(root,p),width=integer(p.get("faixa"),1,50,"faixa",1);
        if(!WIDTHS.includes(width))throw new APIError(400,"faixa deve ser 1, 5, 10, 25 ou 50");
        if(!q.proficiencia)return json({id:q.id,status:q.status_estatisticas,serie:null});
        const rows=q.proficiencia.serie[String(width)]||[];
        const result={ano:q.ano,area:q.area,id:q.id,gabarito:q.gabarito,faixa:width,minimo_apresentacoes:q.proficiencia.minimo_apresentacoes,denominador:q.proficiencia.denominador};
        if(p.has("nota")){
          const n=Number(p.get("nota"));if(p.get("nota")===""||!Number.isFinite(n)||n< -100||n>=2000)throw new APIError(400,"nota inválida");
          const start=Math.floor(n/width)*width,row=rows.find(r=>r[0]===start);
          return json({...result,nota:n,status:row?"calculada":"faixa_nao_publicada",dados:row?binDetails(q,width,row):null,probabilidade_teorica_3pl:cci(q,n)})
        }
        return json({...result,serie:rows.map(r=>binDetails(q,width,r))});
      }
      case "/v2/cadernos":return json(await load(booklets,p.has("ano")?integer(p.get("ano"),2009,2026,"ano")+".json":"indice.json"));
      case "/v2/conteudo":{
        const y=year(p),a=area(p),ident=id(p),v=await load(booklets,y+".json");
        const refs=v.referencias_itens?.[a+"/"+ident]||[];
        return json({ano:y,area:a,id:ident,status:refs.length?"referencias_de_pdf; texto_aguarda_revisao":"pendente",referencias:refs});
      }
      case "/v2/referencia":return json(await load(ref,p.has("ano")?year(p)+".json":"indice.json"));
      default:throw new APIError(404,"Rota não encontrada");
    }
  }catch(e){return json({erro:e instanceof APIError?e.message:"Falha ao consultar a fonte"},e instanceof APIError?e.status:502)}
}};
