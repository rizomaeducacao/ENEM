import {json,roots,key} from './data.js';
import {terms,hashWord} from './search.js';
const OMIT=new Set(["quero","questao","questoes","fala","fale","gostaria","procuro","procurar","encontre","buscar","assunto","tipo","algo","relacionada","relacionado","enem","prova","texto","questao","sobre","exemplo"]);
export function decodeInt8(s){const b=atob(s);return Int8Array.from(b,c=>c.charCodeAt(0))}
export function norm(v){const n=Math.sqrt(v.reduce((s,x)=>s+x*x,0));return n?Array.from(v,x=>x/n):null}
export function lightEmbedding(text,model){
 const output=new Float32Array(model.dim);let hits=0;
 for(const w of terms(text).filter(w=>!OMIT.has(w))){
  const t=model.vocab[String(hashWord(w))];if(!t)continue;
  const b=decodeInt8(t[0]),scale=t[1];if(b.length!==output.length)continue;hits++;
  for(let i=0;i<b.length;i++)output[i]+=b[i]*scale;
 }
 return {vector:norm(output),hits};
}
export function cosineQuantized(vector,b64){
 const b=decodeInt8(b64);if(b.length!==vector.length)return null;
 let dot=0,mag=0;for(let i=0;i<b.length;i++){dot+=b[i]*vector[i];mag+=b[i]*b[i]}
 return mag?dot/Math.sqrt(mag):null;
}
export async function semanticAvailable(){const [lite,neural]=await Promise.all([json(roots.semanticLite+"/indice.json",{optional:true}),json(roots.semantic+"/indice.json",{optional:true})]);return {lite,neural}}
export async function embedLight(text){
 const model=await json(roots.semanticLite+"/modelo.json");const {vector,hits}=lightEmbedding(text,model);
 if(!vector)throw Error("Nenhum termo reconhecido pelo modelo leve. Tente descrever o conteúdo com outras palavras.");
 return {vector,hits,engine:"lite"};
}
let worker,sequence=0;
export async function embedNeural(text,info,onProgress){
 if(!info)throw Error("Índice neural ainda indisponível.");
 if(typeof Worker==="undefined")throw Error("Este navegador não possui suporte ao modelo neural.");
 if(!worker)worker=new Worker(new URL("./neural-worker.js",import.meta.url),{type:"module"});
 const request=++sequence;
 return new Promise((resolve,reject)=>{
  const onMessage=e=>{const d=e.data;if(d.request!==request)return;if(d.progress){onProgress?.(d.progress);return}clear();if(d.error)reject(Error(d.error));else if(d.vector?.length===info.dim)resolve({vector:d.vector,engine:"neural"});else reject(Error("Dimensão inesperada do modelo neural."))};
  const onError=e=>{clear();worker?.terminate();worker=null;reject(Error(e.message||"Falha no modelo neural do navegador."))};
  const clear=()=>{worker?.removeEventListener("message",onMessage);worker?.removeEventListener("error",onError)};
  worker.addEventListener("message",onMessage);worker.addEventListener("error",onError);worker.postMessage({request,text,info});
 });
}
export async function rankSemantic(questions,embed,onProgress){
 const root=embed.engine==="neural"?roots.semantic:roots.semanticLite,years=[...new Set(questions.map(q=>q.ano))],vectors=new Map();
 for(let i=0;i<years.length;i+=5){const group=years.slice(i,i+5),data=await Promise.all(group.map(y=>json(root+"/"+y+".json",{optional:true})));group.forEach((y,j)=>vectors.set(y,data[j]?.vetores||{}));onProgress?.(Math.min(i+5,years.length),years.length)}
 const scores=new Map();for(const q of questions){const row=vectors.get(q.ano)?.[q.area+"/"+q.id];if(!row)continue;const score=cosineQuantized(embed.vector,row);if(Number.isFinite(score))scores.set(key(q),score)}
 return scores;
}
