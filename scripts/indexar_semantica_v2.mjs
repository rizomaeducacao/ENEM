import fs from 'node:fs';
import path from 'node:path';
import {pipeline,env} from '@huggingface/transformers';
const MODEL='Xenova/multilingual-e5-small',REV='761b726dd34fb83930e26aab4e9ac3899aa1fa78';
const [input,out]=process.argv.slice(2);
fs.mkdirSync(out,{recursive:true});
env.allowLocalModels=false;
const pipe=await pipeline('feature-extraction',MODEL,{dtype:'q8',device:'cpu',revision:REV,progress_callback:p=>{if(p.status==='done')console.log('modelo:',p.file)}});
const rows=fs.readFileSync(input,'utf8').trim().split('\n').map(JSON.parse),byYear=new Map();
const encode=async texts=>(await pipe(texts,{pooling:'mean',normalize:true})).tolist();
const quantize=v=>Buffer.from(Int8Array.from(v,x=>Math.max(-127,Math.min(127,Math.round(x*127))))).toString('base64');
let n=0;for(let i=0;i<rows.length;i+=12){
 const group=rows.slice(i,i+12),vectors=await encode(group.map(r=>'passage: '+r.text));
 for(let j=0;j<group.length;j++){
  const row=group[j];if(!byYear.has(row.ano))byYear.set(row.ano,{ano:row.ano,vetores:{}});byYear.get(row.ano).vetores[row.id]=quantize(vectors[j]);n++;
 }
 if(i%120===0||n===rows.length)console.log(n+'/'+rows.length);
}
const years=[];for(const [y,d] of byYear){fs.writeFileSync(path.join(out,y+'.json'),JSON.stringify(d));years.push({ano:y,n:Object.keys(d.vetores).length})}
const testQuery='query: Uma questão sobre crescimento das cidades, periferias e falta de moradia';
const test=(await encode([testQuery]))[0];
const score=(v,q)=>{const b=new Int8Array(Buffer.from(v,'base64'));let dot=0,n=0;for(let i=0;i<b.length;i++){dot+=q[i]*b[i];n+=b[i]*b[i]}return n?dot/Math.sqrt(n):0};
const top=Array.from(byYear.values()).flatMap(d=>Object.entries(d.vetores).filter(([id])=>id.startsWith('CH/')).map(([id,v])=>({ano:d.ano,id,score:score(v,test)}))).sort((a,b)=>b.score-a.score).slice(0,10);
if(!top.length||!Number.isFinite(top[0].score))throw Error('Índice semântico inválido');
fs.writeFileSync(path.join(out,'indice.json'),JSON.stringify({schema:1,model:MODEL,revision:REV,dtype:'q8',dim:384,encoding:'signed int8 base64; cosine',n,anos:years,teste:{query:testQuery.slice(7),top}}));
console.log('Teste semântico:',top);
