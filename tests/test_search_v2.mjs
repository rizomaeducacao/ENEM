import test from 'node:test';
import assert from 'node:assert/strict';
import {searchScore,filterTheme,hashWord,terms} from '../site/v2/search.js';
const tax={disciplinas:{geografia:{label:"Geografia"}},assuntos:{"geografia.urbano":{label:"Urbanização e geografia urbana",disciplina:"geografia"}}};
const q={id:"141350",co_item:141350,printed:81,habilidade:12,topicInfo:{disciplinas:["geografia"],assuntos:["geografia.urbano"],tokens:terms("Migrações das populações. Moradias e clima.").map(hashWord).sort((a,b)=>a-b)}};
test("termos com acento ou plural e hash equivalente em Python",()=>{assert.deepEqual(terms("Migrações das populações"),["migracao","populacao"]);assert.equal(hashWord("urbanizacao"),5750688);assert(searchScore(q,"migracao populacoes",tax)>0);assert(searchScore(q,"urbanizacao",tax)>0);assert(searchScore(q,"populações vulcânicas",tax)>0);assert(searchScore(q,"migracao populacoes",tax)>searchScore(q,"populações vulcânicas",tax))});
test("código, questão, habilidade e filtro cumulativo",()=>{assert(searchScore(q,"141350",tax)>0);assert(searchScore(q,"Questão 81",tax)>0);assert(searchScore(q,"H12",tax)>0);assert.equal(searchScore(q,"12",tax),0);assert(filterTheme(q,"geografia","geografia.urbano"));assert(!filterTheme(q,"sociologia","geografia.urbano"));assert(filterTheme({},"sem_classificacao","sem_assunto"))});
test("sem índice: busca somente por metadados e edições locais",()=>{assert.equal(searchScore({id:"1"},"urbanização",tax),0);assert(searchScore({id:"1"},"urbanização",tax,{texto_base:"Urbanização e cidades"})>0)});
