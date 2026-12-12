export const LEVELS=[
 {id:"0",label:"Muito fácil",short:"M. fácil",color:"#62a56d"},
 {id:"1",label:"Fácil",short:"Fácil",color:"#88b48c"},
 {id:"2",label:"Média",short:"Média",color:"#d6b04f"},
 {id:"3",label:"Difícil",short:"Difícil",color:"#e68b43"},
 {id:"4",label:"Muito difícil",short:"M. difícil",color:"#dc5944"}
];
export function skillText(q,mat){const v=mat?.matriz?.[q.area]?.[String(q.habilidade)];return typeof v==="string"&&v.length>10&&!/[\u0000-\u001f\u007f-\u009f]/u.test(v)&&([...v].filter(c=>/[\u0020-\u007eáàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ–—º°“”]/u.test(c)).length/v.length)>.97?v:null}
export function difficulty(q,scale){
 const r=scale?.areas?.[q.area],b=q.tri?.b_em_pontos_enem;
 if(!r||!Number.isFinite(b)||!Number.isFinite(r.min)||!Number.isFinite(r.max)||r.max<=r.min||q.anulado_ou_abandonado)return null;
 const raw=10*(b-r.min)/(r.max-r.min),score=Math.max(0,Math.min(10,raw)),levelIndex=r.quintis?.length===4?r.quintis.filter(v=>b>=v).length:Math.min(4,Math.floor(score/2)),level=LEVELS[levelIndex];
 return {score,label:level.label,level:level.id,color:level.color,b,min:r.min,max:r.max,n:r.n,clamped:raw<0||raw>10,reference:q.origem!=="inep_download_integral"}
}
export function examDifficulty(questions,scale){
 const vals=questions.map(q=>difficulty(q,scale)).filter(Boolean),groups=LEVELS.map(l=>vals.filter(v=>v.level===l.id).length),mean=vals.length?vals.reduce((s,v)=>s+v.score,0)/vals.length:null;
 return {mean,groups,count:vals.length,total:questions.length,label:mean==null?null:LEVELS[Math.min(4,Math.round(vals.reduce((s,v)=>s+Number(v.level),0)/vals.length))].label,reference:vals.filter(v=>v.reference).length};
}
