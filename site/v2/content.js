import {LETTERS,contentRefs,PROOFS} from './data.js';
export const emptyContent=()=>({texto_base:"",comando:"",referencia:"",alternativas:Object.fromEntries(LETTERS.map(l=>[l,""])),imagens:[],altImages:{},modo:"texto",status:"pendente",source:null});
const textCache=new Map(),hfCache=new Map();
function safeURL(url){
 try{const u=new URL(url);return u.protocol==="https:"&&["raw.githubusercontent.com","github.com","enem.dev","api.enem.dev","huggingface.co","download.inep.gov.br","www.gov.br"].includes(u.hostname)?u.href:null}catch{return null}
}
function imgURL(value,ref){
 if(!value||typeof value!=="string")return null;
 const input=value.trim();
 if(ref.provider==="enem.dev"){
  try{const u=new URL(input);if(["enem.dev","api.enem.dev"].includes(u.hostname))return "https://raw.githubusercontent.com/yunger7/enem-api/"+ref.commit+"/public"+u.pathname}catch{}
  if(!input.startsWith("http"))return safeURL(new URL(input,ref.url).href)
 }
 return safeURL(input)
}
function markdownImages(text,ref,slot="base"){
 let images=[];
 const s=String(text??"").replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g,(_,alt,url)=>{const src=imgURL(url,ref);if(src)images.push({src,alt:alt||"Figura da questão",slot});return src?"":"[imagem não localizada]"});
 return {text:s.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g,"$1 ($2)").replace(/\*\*([^*]+)\*\*/g,"$1").replace(/__([^_]+)__/g,"$1").replace(/(^|\s)\*([^*\n]+)\*(?=\s|[,.!?;:]|$)/g,"$1$2").trim(),images}
}
function splitOriginal(context,command){
 // The external API does not always separate its context and prompt. Preserve
 // everything, explicitly mark this as an editable provisional segmentation.
 let base,prompt,reference="";
 if(context?.trim()){base=context.trim();prompt=String(command||"").trim()}
 else{
  const all=String(command||"").trim(),parts=all.split(/\n\s*\n/);
  const segments=parts.length>1?parts:all.split(/\r?\n/).filter(x=>x.trim());
  base=segments.length>1?segments.slice(0,-1).join("\n"):"";prompt=segments.at(-1)||all;
 }
 // Separate only likely bibliographical lines at the end of the stimulus.
 // The original citation is retained verbatim in the reference field.
 const lines=base.split(/\r?\n/);
 const isCitation=l=>/^\s*(?:fonte\s*:|dispon[ií]vel em|acesso em|adaptado de|[A-ZÀ-Ú][A-ZÀ-Ú .-]{2,},\s*[A-ZÀ-Ú])/i.test(l)&&(/\b(?:18|19|20)\d\d\b|https?:|fonte\s*:|dispon[ií]vel em|acesso em/i.test(l));
 const bibliography=[];
 while(lines.length>1&&isCitation(lines.at(-1))){bibliography.unshift(lines.pop().trim())}
 base=lines.join("\n").trim();reference=bibliography.join("\n");
 return {base,command:prompt,reference}
}
export function contentReady(c){
 if(!c)return false;
 if(c.modo==="facsimile")return Boolean(c.facsimile?.data);
 return Boolean((c.texto_base?.trim()||c.comando?.trim()||c.imagens?.length)&&LETTERS.every(l=>c.alternativas?.[l]?.trim()||c.altImages?.[l]?.length))
}
export function normalizeEnemDev(doc,ref,q){
 if(Number(doc.year)!==q.ano||Number(doc.index)!==Number(ref.numero_caderno)||(!q.anulado_ou_abandonado&&doc.correctAlternative!==q.gabarito))throw Error("O item da fonte não confere com o gabarito oficial");
 const {base,command,reference}=splitOriginal(doc.context,doc.alternativesIntroduction);
 const b=markdownImages(base,ref,"base"),p=markdownImages(command,ref,"comando"),c=emptyContent();
 c.texto_base=b.text;c.comando=p.text;c.imagens=[...b.images,...p.images];c.referencia=[reference,"INEP — ENEM "+q.ano+", questão "+ref.numero_caderno+" do caderno correspondente."].filter(Boolean).join("\n");
 c.source={nome:"enem.dev",url:ref.source_url,licenca:"GPL-2.0",numero:ref.numero_caderno,ano:q.ano};
 for(const l of LETTERS){const a=doc.alternatives?.find(x=>x.letter===l);if(!a)continue;const parsed=markdownImages(a.text,ref,l);c.alternativas[l]=parsed.text;const file=imgURL(a.file,ref);c.altImages[l]=[...parsed.images,...(file&&!parsed.images.some(x=>x.src===file)?[{src:file,alt:"Alternativa "+l,slot:l}]:[])];}
 // Some datasets list illustrations separately instead of embedding markdown.
 const used=new Set([...c.imagens,...Object.values(c.altImages).flat()].map(x=>x.src));
 for(const file of doc.files||[]){const src=imgURL(file,ref);if(src&&!used.has(src)){c.imagens.push({src,alt:"Figura da questão",slot:"base"});used.add(src)}}
 c.status=contentReady(c)?"fonte_estruturada_revisavel":"revisar_conteudo";
 return c
}
export function normalizeMaritaca(doc,ref,q){
 if(String(doc.id)!==ref.record_id||(!q.anulado_ou_abandonado&&String(doc.label).toUpperCase()!==q.gabarito))throw Error("Gabarito da fonte não confere");
 const c=emptyContent(),split=splitOriginal("",doc.question);c.texto_base=split.base;c.comando=split.command;
 c.referencia=[split.reference,"INEP — ENEM "+q.ano+", questão "+ref.numero_caderno+"."].filter(Boolean).join("\n");c.source={nome:"Maritaca AI / enem",url:ref.source_url,licenca:"Apache-2.0",numero:ref.numero_caderno,ano:q.ano};
 for(let i=0;i<5;i++){const v=doc.alternatives?.[i];c.alternativas[LETTERS[i]]=String(typeof v==="string"?v:v?.text||"").replace(/^\s*[A-E][).:-]\s*/,"")}
 for(const v of doc.figures||[]){const src=imgURL(typeof v==="string"?v:v.url,ref);if(src)c.imagens.push({src,alt:"Figura da questão",slot:"base"})}
 c.status=contentReady(c)?"fonte_estruturada_revisavel":"revisar_conteudo";return c
}
async function fetchSource(ref,q){
 const k=ref.url+"#"+(ref.record_id||"");
 if(!textCache.has(k)){
  const promise=(async()=>{
   if(ref.provider==="maritaca-ai"){
    if(!hfCache.has(ref.url))hfCache.set(ref.url,fetch(ref.url).then(r=>{if(!r.ok)throw Error("Fonte indisponível");return r.text()}).then(s=>s.split(/\r?\n/).filter(Boolean).map(l=>JSON.parse(l))));
    const rows=await hfCache.get(ref.url);const r=rows.find(d=>String(d.id)===ref.record_id);if(!r)throw Error("Item não localizado");return normalizeMaritaca(r,ref,q);
   }
   const res=await fetch(ref.url);if(!res.ok)throw Error("Fonte indisponível ("+res.status+")");
   return normalizeEnemDev(await res.json(),ref,q);
  })().catch(e=>{textCache.delete(k);throw e});
  textCache.set(k,promise)
 }
 return structuredClone(await textCache.get(k))
}
export async function getContent(q,overrides){
 if(overrides?.[q.ano+"/"+q.area+"/"+q.id])return structuredClone(overrides[q.ano+"/"+q.area+"/"+q.id]);
 if(q.conteudo?.status==="publicado"||q.conteudo?.status==="validado"){const c={...emptyContent(),...q.conteudo,status:"validado"};if(contentReady(c))return c}
 const refs=await contentRefs(q);
 for(const r of refs.links){try{return await fetchSource(r,q)}catch(e){}}
 return {...emptyContent(),referencia:"INEP — ENEM "+q.ano+".",source:{nome:"INEP",url:refs.officialPage},status:"pendente",refs};
}
export function parsePDFLines(lines){
 const option=/^\s*([A-EⒶⒷⒸⒹⒺ])(?:[).:\-]\s*|\s+|$)(.*)$/;
 const circle=Object.fromEntries([...("ⒶⒷⒸⒹⒺ")].map((x,i)=>[x,LETTERS[i]])),hits=[];
 lines.forEach((l,i)=>{const m=option.exec(l);if(m)hits.push([i,circle[m[1]]||m[1],m[2]])});
 let chosen=null;
 for(let j=0;j<hits.length;j++){if(hits[j][1]!=="A")continue;const arr=[hits[j]];for(const h of hits.slice(j+1)){if(h[1]===LETTERS[arr.length])arr.push(h);if(arr.length===5)break}if(arr.length===5)chosen=arr}
 if(!chosen)return null;
 const c=emptyContent(),stem=lines.slice(0,chosen[0][0]).filter(t=>!/^QUEST[ÃA]O\s+\d+$/i.test(t));
 c.texto_base=stem.slice(0,-1).join("\n");c.comando=stem.at(-1)||"";
 chosen.forEach(([i,l,first],j)=>{c.alternativas[l]=[first,...lines.slice(i+1,chosen[j+1]?.[0]??lines.length)].join("\n").trim()});
 c.status="rascunho_pdf";return c
}
const pdfFiles=new Map();
export async function importPDF(q,ref,file,mode="facsimile"){
 if(!ref)throw Error("Este item não tem coordenadas de PDF conferidas");
 let bytes;
 if(file){
  bytes=new Uint8Array(await file.arrayBuffer());
  const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))).map(n=>n.toString(16).padStart(2,"0")).join("");
  if(hash!==ref.sha256_pdf)throw Error("Este PDF não é o mesmo caderno conferido. Baixe o caderno indicado e importe novamente.");
  pdfFiles.set(ref.sha256_pdf,bytes);
 }else if(pdfFiles.has(ref.sha256_pdf)){bytes=pdfFiles.get(ref.sha256_pdf)}
 else{const res=await fetch(ref.pdf);if(!res.ok)throw Error("Não foi possível ler o PDF oficial");bytes=new Uint8Array(await res.arrayBuffer());const hash=Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",bytes))).map(n=>n.toString(16).padStart(2,"0")).join("");if(hash!==ref.sha256_pdf)throw Error("PDF original mudou; confira a fonte.");pdfFiles.set(ref.sha256_pdf,bytes)}
 const pdfjs=await import("./vendor/pdf.min.mjs");pdfjs.GlobalWorkerOptions.workerSrc=new URL("./vendor/pdf.worker.min.mjs",import.meta.url).href;
 const doc=await pdfjs.getDocument({data:bytes.slice(),cMapUrl:new URL("./vendor/cmaps/",import.meta.url).href,cMapPacked:true,standardFontDataUrl:new URL("./vendor/standard_fonts/",import.meta.url).href,wasmUrl:new URL("./vendor/wasm/",import.meta.url).href}).promise;
 try{
 const page=await doc.getPage(ref.pagina),v=page.getViewport({scale:2});
 const canvas=document.createElement("canvas");canvas.width=Math.ceil(v.width);canvas.height=Math.ceil(v.height);
 await page.render({canvasContext:canvas.getContext("2d"),viewport:v,canvas}).promise;
 const crop=rect=>{const [x0,y0,x1,y1]=rect.map(x=>x*2),out=document.createElement("canvas");out.width=Math.ceil(x1-x0);out.height=Math.ceil(y1-y0);out.getContext("2d").drawImage(canvas,x0,y0,x1-x0,y1-y0,0,0,out.width,out.height);return {data:out.toDataURL("image/png"),width:out.width,height:out.height}};
 const facsimile=crop(ref.bbox),base=emptyContent();
 base.referencia="INEP — ENEM "+q.ano+", questão "+ref.numero_caderno+", caderno "+ref.caderno_impresso+", página "+ref.pagina+".";
 base.source={nome:"INEP / PDF oficial",url:ref.pdf+"#page="+ref.pagina,numero:ref.numero_caderno,ano:q.ano};base.facsimile=facsimile;base.modo="facsimile";base.status="recorte_pdf_conferido";
 if(mode==="texto"){
  const content=await page.getTextContent(),pv=page.getViewport({scale:1});
  const rows=[];
  for(const i of content.items){if(!i.str)continue;const [x,y]=pv.convertToViewportPoint(i.transform[4],i.transform[5]);if(x>=ref.bbox[0]-2&&x<=ref.bbox[2]&&y>=ref.bbox[1]&&y<=ref.bbox[3])rows.push({x,y,s:i.str})}
  rows.sort((a,b)=>a.y-b.y||a.x-b.x);const grouped=[];
  for(const row of rows){if(!grouped.length||Math.abs(grouped.at(-1).y-row.y)>3)grouped.push({y:row.y,items:[row]});else grouped.at(-1).items.push(row)}
  const parsed=parsePDFLines(grouped.map(r=>r.items.sort((a,b)=>a.x-b.x).map(x=>x.s).join(" ").trim()));
  if(parsed&&contentReady(parsed)){return {...base,...parsed,modo:"texto",source:base.source,referencia:base.referencia,facsimile,imagens:(ref.imagens_embutidas_bbox||[]).map((r,i)=>({...crop(r),alt:"Figura "+(i+1),slot:"base"})),status:"rascunho_pdf_revisar"}}
 }
 return base
 }finally{await doc.destroy()}
}
