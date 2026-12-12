// Shared deterministic lexical normalization. Topics are pedagogical suggestions;
// this is not an official discipline taxonomy issued by INEP.
const STOP=new Set("a o e os as de da do das dos em no na nos nas um uma uns umas por para que com como ao aos se sua seu seus suas mais muito muita esse essa este esta isso isto aquele aquela foi ser sao tem ter ha sobre entre pelo pela pelos pelas mesmo ainda qual quais quando onde sem mas ou porque ate apos durante".split(" "));
export const fold=v=>String(v??"").toLowerCase().normalize("NFKD").replace(/\p{M}/gu,"");
const singular=w=>w.length>4&&/(oes|aes)$/.test(w)?w.slice(0,-3)+"ao":w.length>3&&w.endsWith("s")?w.slice(0,-1):w;
export function terms(v){return [...new Set((fold(v).match(/[a-z0-9]+/g)||[]).filter(w=>w.length>=2&&!STOP.has(w)).map(singular))]}
export function hashWord(w){let h=2166136261;for(let i=0;i<w.length;i++)h=Math.imul(h^w.charCodeAt(i),16777619);return h>>>0}
function includesSorted(a,n){let l=0,r=a.length;while(l<r){const m=(l+r)>>>1;if(a[m]<n)l=m+1;else r=m}return a[l]===n}
export function topicLabels(q,tax){return (q.topicInfo?.assuntos||[]).map(k=>({id:k,...tax?.assuntos?.[k]})).filter(t=>t.label)}
export function disciplineLabels(q,tax){return (q.topicInfo?.disciplinas||[]).map(k=>tax?.disciplinas?.[k]?.label).filter(Boolean)}
export function searchScore(q,query,tax,localContent,skillDescription){
 const t=fold(query).trim();if(!t)return 1;
 const h=/^h(?:abilidade\s*)?0*(\d+)$/.exec(t);
 if(h)return Number(h[1])===q.habilidade?100:0;
 const numeric=/^(?:(?:questao|item|co_item|q)\s*#?\s*)?(\d+)$/.exec(t);
 if(numeric){const n=Number(numeric[1]);return String(q.id)===String(n)||Number(q.co_item)===n?110:Number(q.printed)===n?90:0}
 const tokens=terms(t);if(!tokens.length)return 1;
 const thematic=new Set(terms([...disciplineLabels(q,tax),...topicLabels(q,tax).map(x=>x.label)].join(" ")));
 const local=localContent?new Set(terms([localContent.texto_base,localContent.comando,...Object.values(localContent.alternativas||{})].join(" "))):null;
 const indexed=q.topicInfo?.tokens||[];let score=0,matched=0;
 for(const w of tokens){const inTheme=thematic.has(w),inText=(local?.has(w)||includesSorted(indexed,hashWord(w)));if(inTheme||inText){matched++;score+=(inTheme?5:0)+(inText?3:0)}}
 const skill=new Set(terms(skillDescription));const skillMatches=tokens.filter(w=>skill.has(w)).length;
 return matched?100*matched/tokens.length+score+(skillMatches===tokens.length?2:0):skillMatches===tokens.length?25+skillMatches:0;
}
export function filterTheme(q,discipline,topic){
 const ds=q.topicInfo?.disciplinas||[],ts=q.topicInfo?.assuntos||[];
 return (!discipline||(discipline==="sem_classificacao"?!ds.length:ds.includes(discipline)))&&(!topic||(topic==="sem_assunto"?!ts.length:ts.includes(topic)));
}
