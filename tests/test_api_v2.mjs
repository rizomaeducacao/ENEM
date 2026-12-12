import test from 'node:test';
import assert from 'node:assert/strict';
import worker,{binDetails} from '../api/v2-worker.js';
const q={ano:2023,area:"CH",id:"12",co_item:12,origem:"inep_download_integral",gabarito:"B",cci:{modelo:"3pl"},tri:{a_discriminacao:2,b_dificuldade:1,c_chute:.2},proficiencia:{colunas:["inicio","A","B","C","D","E","em_branco","multipla","nao_apresentado","outra"],serie:{"1":[[729,5,18,3,2,1,1,1,1,0]]},minimo_apresentacoes:30,denominador:"A-E e branco/dupla"}};
const real=globalThis.fetch;
globalThis.fetch=async url=>{
 const u=String(url);
 if(u.endsWith("/2023/indice.json"))return Response.json({ano:2023,status:"validado_inep",areas:{CH:[{id:"12",co_item:12,habilidade:7,percentual_acerto:58}]}});
 if(u.endsWith("/2023/CH/12.json"))return Response.json(q);
 return new Response("",{status:404})
};
const get=path=>worker.fetch(new Request("https://local.test"+path));
test("contagem e denominador",()=>{let d=binDetails(q,1,q.proficiencia.serie["1"][0]);assert.equal(d.n_apresentados,31);assert.equal(d.n_validas,29);assert.equal(d.proporcoes.B,18/31);assert.equal(d.proporcoes_validas.B,18/29)});
test("nota 729",async()=>{const r=await get("/v2/curva?ano=2023&area=CH&id=12&faixa=1&nota=729.8");assert.equal(r.status,200);const v=await r.json();assert.equal(v.dados.inicio,729);assert.equal(v.dados.contagens.B,18)});
test("faixa ausente não vira zero",async()=>{const r=await get("/v2/curva?ano=2023&area=CH&id=12&nota=750");const v=await r.json();assert.equal(v.status,"faixa_nao_publicada");assert.equal(v.dados,null)});
test("rota inválida",async()=>{assert.equal((await get("/v2/questao?ano=2023&area=CH&id=..%2F")).status,400)});
test("filtrar por habilidade",async()=>{const r=await get("/v2/questoes?ano=2023&area=CH&habilidade=7");assert.equal((await r.json()).total,1)});
process.on("exit",()=>globalThis.fetch=real);
