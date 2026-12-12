import test from 'node:test';
import assert from 'node:assert/strict';
import {skillText,difficulty,examDifficulty} from '../site/v2/pedagogy.js';
import {lightEmbedding,cosineQuantized} from '../site/v2/semantic.js';
import {hashWord} from '../site/v2/search.js';
const profile={areas:{CH:{min:289.432,max:1614.224,quintis:[527.325,568.086,610.489,665.279],n:758},MT:{min:374.1,max:2262.443,quintis:[598.298,657.96,699.011,741.476]}}};
const q=(b,area="CH")=>({area,habilidade:6,origem:"inep_download_integral",tri:{b_em_pontos_enem:b}});
test("habilidade depende da área e texto ilegível é recusado",()=>{const m={matriz:{CH:{"6":"Interpretar diferentes representações gráficas."},MT:{"6":"Interpretar informações quantitativas."}}};assert(skillText(q(500),m).includes("gráficas"));assert(skillText(q(500,"MT"),m).includes("quantitativas"));assert.equal(skillText(q(500),{matriz:{CH:{"6":"þʍ˵Ʉɲˏ̛̌Ʉ͍ࢫɄ͛ࢫͩʍɲ̛̌˵̛ʳˏɄ͛"}}}),null)});
test("escala min-max por área, quintis e itens inválidos",()=>{assert.equal(difficulty(q(289.432),profile).score,0);assert.equal(difficulty(q(1614.224),profile).score,10);assert.equal(difficulty(q(737.6),profile).label,"Muito difícil");assert(Math.abs(difficulty(q(737.6),profile).score-3.3829)<.001);assert.equal(difficulty(q(550),profile).label,"Fácil");assert.equal(difficulty(q(500,"MT"),profile).label,"Muito fácil");assert.equal(difficulty({...q(600),anulado_ou_abandonado:true},profile),null);assert.equal(examDifficulty([q(289.432),q(1614.224)],profile).mean,5)});
test("projeta uma descrição natural no modelo e compara vetores",()=>{
 const base64=v=>Buffer.from(Int8Array.from(v)).toString("base64");
 const model={dim:3,vocab:{[hashWord("cidade")]:[base64([100,0,0]),.01],[hashWord("periferia")]:[base64([60,20,0]),.01],[hashWord("moradia")]:[base64([100,0,0]),.01]}};
 const res=lightEmbedding("Quero uma questão sobre cidades, periferias e moradia",model);assert.equal(res.hits,3);
 assert(cosineQuantized(res.vector,base64([127,1,0]))>cosineQuantized(res.vector,base64([0,0,127])));
 assert.equal(lightEmbedding("palavra desconhecida",model).vector,null)
});
