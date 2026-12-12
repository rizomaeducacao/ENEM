import {LETTERS,band,examMetrics,WIDTHS,key} from './data.js';
import {contentReady} from './content.js';
export const DEFAULTS={title:"Avaliação",school:"",teacher:"",className:"",date:"",instructions:"Leia atentamente as questões e marque apenas uma alternativa.",studentLine:true,letterCase:"upper",marker:"{L})",customMarker:"{L})",numberStyle:"Questão {n}",includeBase:true,includeReference:true,referencePosition:"after-base",includeImages:true,keyMode:"none",font:"Arial",fontSize:11,margin:18,columns:1,spacing:1.15,questionGap:10,pageQuestion:false};
export function marker(letter,i,s){
 const L=s.letterCase==="lower"?letter.toLowerCase():letter.toUpperCase(),pattern=s.marker==="custom"?s.customMarker:s.marker;
 return String(pattern||"{L})").replaceAll("{L}",L).replaceAll("{l}",letter.toLowerCase()).replaceAll("{n}",String(i+1));
}
export function numberLabel(n,s){return (s.numberStyle||"Questão {n}").replaceAll("{n}",String(n)).replaceAll("{00}",String(n).padStart(2,"0"))}
export function filename(s){return (String(s.title||"avaliacao").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")||"avaliacao").slice(0,80)}
export function missingItems(items){return items.filter(x=>!contentReady(x.content))}
const text=(value,style={})=>({kind:"text",text:String(value??""),...style});
const image=(img,style={})=>({kind:"image",image:img,...style});
function addText(blocks,t,opts={}){if(String(t??"").trim())blocks.push(text(t,opts))}
export function keyModel(items,s){
 return {header:[text((s.title||"Avaliação")+" — Gabarito",{title:true,bold:true,align:"center"}),text("Professor: "+(s.teacher||"___________________"),{small:true})],
 blocks:items.map((x,i)=>text(numberLabel(i+1,s)+"  "+(x.question.gabarito?marker(x.question.gabarito,LETTERS.indexOf(x.question.gabarito),s):"Anulada / sem gabarito ativo"),{bold:true})),key:[],settings:{...s,columns:1,keyMode:"none"}};
}
export function documentModel(items,settings=DEFAULTS,{outline=false}={}){
 const s={...DEFAULTS,...settings},header=[],blocks=[];
 addText(header,s.school,{bold:true,align:"center",small:true});addText(header,s.title,{title:true,bold:true,align:"center"});
 const meta=[s.teacher&&"Professor(a): "+s.teacher,s.className&&"Turma: "+s.className,s.date&&"Data: "+s.date].filter(Boolean).join("  |  ");
 addText(header,meta,{small:true});if(s.studentLine)header.push(text("Nome: _______________________________________________     Nº: ______",{small:true}));
 addText(header,s.instructions,{gap:10});
 items.forEach(({question:q,content:c},index)=>{
  if(index>0&&s.pageQuestion)blocks.push({kind:"pagebreak"});
  blocks.push(text(numberLabel(index+1,s),{bold:true,heading:true,gapBefore:index?Number(s.questionGap):2,keepNext:true}));
  const ref=c?.referencia||"INEP — ENEM "+q.ano+" · Item "+(q.co_item??q.id);
  if(s.includeReference&&s.referencePosition==="before")addText(blocks,ref,{small:true,italic:true});
  if(outline||!contentReady(c)){
   addText(blocks,"[Conteúdo pendente — consultar fonte e completar antes de aplicar.] "+(c?.source?.url||"ENEM "+q.ano+" — INEP"),{italic:true});
  }else if(c.modo==="facsimile"){
   if(s.includeImages)blocks.push(image(c.facsimile,{label:"Recorte original do caderno — alternativas conservam a grafia original"}));
   else blocks.push(text("[Recorte original omitido por opção de formatação]",{italic:true}));
  }else{
   if(s.includeBase){
    addText(blocks,c.texto_base);
    if(s.includeImages)for(const img of (c.imagens||[]).filter(x=>x.slot!=="comando"))blocks.push(image(img,{label:img.alt||"Figura"}));
   }
   if(s.includeReference&&s.referencePosition==="after-base")addText(blocks,ref,{small:true,italic:true});
   addText(blocks,c.comando);
   if(s.includeImages)for(const img of (c.imagens||[]).filter(x=>x.slot==="comando"))blocks.push(image(img,{label:img.alt||"Figura"}));
   LETTERS.forEach((l,i)=>{
    const figs=c.altImages?.[l]||[],val=c.alternativas?.[l]||"";
    blocks.push(text(marker(l,i,s)+" "+(val||(!s.includeImages&&figs.length?"[Figura omitida]":"")),{option:true,keepNext:s.includeImages&&figs.length>0}));
    if(s.includeImages)figs.forEach(img=>blocks.push(image(img,{label:"Figura da alternativa "+l,option:true})));
   });
  }
  if(s.includeReference&&(s.referencePosition==="after"||(s.referencePosition==="after-base"&&(outline||!contentReady(c)||c.modo==="facsimile"))))addText(blocks,ref,{small:true,italic:true});
 });
 const ky=s.keyMode==="end"?keyModel(items,s).blocks:[];
 return {header,blocks,key:ky,settings:s}
}
export function plainDocument(model){
 const lines=[];for(const b of [...model.header,...model.blocks,...(model.key.length?[{kind:"pagebreak"},text("GABARITO"),...model.key]:[])]){
  if(b.kind==="pagebreak"){lines.push("\f");continue}
  if(b.kind==="image"){lines.push("[Imagem: "+(b.label||b.image?.alt||"figura")+(b.image?.src?" — "+b.image.src:"")+"]");continue}
  if(b.heading)lines.push("");lines.push(b.text);
 }return lines.join("\n");
}
let scriptMap=new Map();
function loadScript(name,test){
 if(test())return Promise.resolve(test());
 if(!scriptMap.has(name))scriptMap.set(name,new Promise((resolve,reject)=>{
  const s=document.createElement("script");s.src=new URL("./vendor/"+name,import.meta.url).href;s.onload=()=>test()?resolve(test()):reject(Error("Biblioteca não carregada: "+name));s.onerror=()=>reject(Error("Biblioteca indisponível: "+name));document.head.append(s)
 }).catch(e=>{scriptMap.delete(name);throw e}));
 return scriptMap.get(name)
}
const imageMemo=new Map();
export async function resolveImage(img){
 const src=img?.data||img?.src;if(!src)throw Error("Figura sem arquivo");
 if(!imageMemo.has(src))imageMemo.set(src,(async()=>{
  const res=await fetch(src);if(!res.ok)throw Error("Não foi possível carregar uma figura. Confira a fonte ou desative imagens explicitamente.");
  const blob=await res.blob(),bitmap=await createImageBitmap(blob);
  const scale=Math.min(1,2400/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement("canvas");canvas.width=Math.round(bitmap.width*scale);canvas.height=Math.round(bitmap.height*scale);
  const ctx=canvas.getContext("2d");ctx.fillStyle="#fff";ctx.fillRect(0,0,canvas.width,canvas.height);ctx.drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close();
  const png=await new Promise(resolve=>canvas.toBlob(resolve,"image/png"));
  return {bytes:new Uint8Array(await png.arrayBuffer()),width:canvas.width,height:canvas.height,type:"png"};
 })().catch(e=>{imageMemo.delete(src);throw e}));
 return imageMemo.get(src);
}
export async function makeDocx(model,D=null,resolver=resolveImage){
 D=D||await import("./vendor/docx.mjs");
 const s=model.settings,twip=mm=>Math.round(mm*1440/25.4),margin=twip(s.margin),gap=twip(7),page={size:{width:11906,height:16838},margin:{top:margin,bottom:margin,left:margin,right:margin}},colW=(11906-margin*2-(s.columns===2?gap:0))/s.columns;
 const para=async(b,width=colW)=>{
  if(b.kind==="pagebreak")return new D.Paragraph({children:[new D.PageBreak()]});
  if(b.kind==="image"){
   const i=await resolver(b.image),maxW=width/15,maxH=(16838-margin*2)/15-80,scale=Math.min(maxW/i.width,maxH/i.height,1);
   const im=new D.ImageRun({data:i.bytes,type:i.type||"png",transformation:{width:Math.max(1,Math.round(i.width*scale)),height:Math.max(1,Math.round(i.height*scale))},altText:{title:b.label||"Figura",description:b.label||"Figura",name:"Figura"}});
   return new D.Paragraph({children:[im],alignment:D.AlignmentType.CENTER,spacing:{after:100}});
  }
  const fs=b.title?s.fontSize+5:b.small?Math.max(8,s.fontSize-2):s.fontSize;
  const children=String(b.text).split("\n").map((line,i)=>new D.TextRun({text:line,break:i?1:0,bold:!!b.bold,italics:!!b.italic,font:s.font,size:Math.round(fs*2)}));
  return new D.Paragraph({children,alignment:b.align==="center"?D.AlignmentType.CENTER:D.AlignmentType.LEFT,
   spacing:{before:Math.round((b.gapBefore||0)*20),after:Math.round((b.gap??(b.option?3:5))*20),line:Math.round(s.spacing*240)},
   keepNext:!!b.keepNext,keepLines:!!b.heading,indent:b.option?{left:100}:undefined});
 };
 const sections=[];const full=11906-margin*2;
 if(s.columns===2){
  sections.push({properties:{page,type:D.SectionType.CONTINUOUS,column:{count:1}},children:await Promise.all(model.header.map(b=>para(b,full)))});
  sections.push({properties:{page,type:D.SectionType.CONTINUOUS,column:{count:2,space:gap}},children:await Promise.all(model.blocks.map(b=>para(b,colW)))});
 }else sections.push({properties:{page},children:await Promise.all([...model.header,...model.blocks].map(b=>para(b,full)))});
 if(model.key.length)sections.push({properties:{page,type:D.SectionType.NEXT_PAGE,column:{count:1}},children:await Promise.all([text("GABARITO",{title:true,bold:true}),...model.key].map(b=>para(b,full)))});
 const document=new D.Document({creator:"Banco ENEM",title:s.title,sections,styles:{default:{document:{run:{font:s.font,size:s.fontSize*2}}}}});
 return D.Packer.toBlob(document)
}
function wrap(font,s,size,width){
 const lines=[];
 for(const para of String(s).split("\n")){
  if(!para){lines.push("");continue}
  let line="";
  for(let word of para.split(/\s+/)){
   if(font.widthOfTextAtSize((line?line+" ":"")+word,size)<=width){line+=(line?" ":"")+word;continue}
   if(line){lines.push(line);line=""}
   for(const char of word){if(line&&font.widthOfTextAtSize(line+char,size)>width){lines.push(line);line=""}line+=char}
  }
  lines.push(line)
 }return lines
}
async function pdfFonts(pdf,P,s,options){
 if(options?.fonts)return options.fonts(pdf,P,s);
 try{
  const fk=await loadScript("fontkit.umd.min.js",()=>globalThis.fontkit);
  pdf.registerFontkit(fk);const family=s.font==="Times New Roman"?"serif":"sans";
  const [normal,bold]=await Promise.all(["regular","bold"].map(t=>fetch(new URL("./vendor/"+family+"-"+t+".ttf",import.meta.url)).then(r=>{if(!r.ok)throw Error("Fonte ausente");return r.arrayBuffer()})));
  return {regular:await pdf.embedFont(normal,{subset:true}),bold:await pdf.embedFont(bold,{subset:true}),unicode:true};
 }catch(e){return {regular:await pdf.embedFont(s.font==="Times New Roman"?P.StandardFonts.TimesRoman:P.StandardFonts.Helvetica),bold:await pdf.embedFont(s.font==="Times New Roman"?P.StandardFonts.TimesRomanBold:P.StandardFonts.HelveticaBold),unicode:false}}
}
export async function makePdf(model,P=null,resolver=resolveImage,options={}){
 P=P||await loadScript("pdf-lib.min.js",()=>globalThis.PDFLib);
 const s=model.settings,pdf=await P.PDFDocument.create();pdf.setTitle(s.title);const fonts=await pdfFonts(pdf,P,s,options);
 const PW=595.28,PH=841.89,M=s.margin*72/25.4,G=18,usable=PW-2*M;
 let page,col=0,y,columns=1,top=PH-M,baseY=top;
 const newPage=()=>{page=pdf.addPage([PW,PH]);col=0;y=top;baseY=top};newPage();
 const colW=()=> (usable-G*(columns-1))/columns,x0=()=>M+col*(colW()+G);
 const next=()=>{if(col+1<columns){col++;y=baseY}else newPage()};
 const room=height=>{if(y-height<M)next()};
 const write=async(b)=>{
  if(b.kind==="pagebreak"){newPage();return}
  if(b.kind==="image"){
   const i=await resolver(b.image),im=i.type==="jpg"?await pdf.embedJpg(i.bytes):await pdf.embedPng(i.bytes),maxH=PH-M*2-25;
   const scale=Math.min(colW()/i.width,maxH/i.height,1);const w=i.width*scale,h=i.height*scale;
   room(h+8);page.drawImage(im,{x:x0()+(colW()-w)/2,y:y-h,width:w,height:h});y-=h+8;return
  }
  const fs=b.title?s.fontSize+5:b.small?Math.max(8,s.fontSize-2):s.fontSize,step=fs*s.spacing+1,font=b.bold?fonts.bold:fonts.regular,indent=b.option?6:0;
  let value=b.text;
  try{value.split("\n").forEach(line=>font.encodeText(line))}catch(e){throw Error("O PDF possui símbolos que a fonte não suporta. Use DOCX ou o recorte original da questão.")}
  const ls=wrap(font,value,fs,colW()-indent);
  if(b.heading)room(step*3+(b.gapBefore||0));y-=b.gapBefore||0;
  for(const line of ls){room(step);if(line)page.drawText(line,{x:b.align==="center"?x0()+(colW()-font.widthOfTextAtSize(line,fs))/2:x0()+indent,y:y-fs,size:fs,font,color:P.rgb(.07,.07,.07)});y-=step}
  y-=b.gap??(b.option?3:5);
 };
 for(const b of model.header)await write(b);
 columns=s.columns===2?2:1;baseY=y;if(y<M+75)newPage();
 for(const b of model.blocks)await write(b);
 if(model.key.length){columns=1;newPage();await write(text("GABARITO",{title:true,bold:true}));for(const b of model.key)await write(b)}
 const pages=pdf.getPages();pages.forEach((p,i)=>p.drawText(String(i+1)+"/"+pages.length,{x:PW-M-28,y:M/2,size:8,font:fonts.regular,color:P.rgb(.35,.35,.35)}));
 return pdf.save()
}
export function tsv(rows){
 const one=v=>{
  if(v==null)return "";
  let s=String(v);if(typeof v==="string"&&/^[=+\-@]/.test(s))s="'"+s;
  return /[\t\n\r"]/.test(s)?'"'+s.replaceAll('"','""')+'"':s
 };
 return "\ufeff"+rows.map(r=>r.map(one).join("\t")).join("\r\n")+"\r\n";
}
export function dataset(items,s,profileWidths=WIDTHS){
 const qFields=["ordem","ano","area","id","co_item","habilidade","gabarito","a","b","c","b_pontos_enem","n_apresentados","acerto_pct","origem","status_conteudo","fonte","modo_conteudo","texto_base","comando","referencia",...LETTERS.map(l=>"alternativa_"+l),"figuras_referencias","figuras_alternativas_referencias","disciplinas_sugeridas","assuntos_sugeridos","metodo_classificacao","habilidade_texto","dificuldade_0_10","nivel_dificuldade","escala_b_min","escala_b_max"];
 const curveFields=["ordem","ano","area","id","faixa","inicio","fim_exclusivo","n_apresentados","n_validas",...LETTERS,"em_branco","multipla","nao_apresentado","outra",...LETTERS.map(l=>"proporcao_"+l)];
 const questoes=[],curvas=[],answers=[],headers=["ordem","ano","area","id","gabarito"];
 items.forEach(({question:q,content:c},i)=>{
  const t=q.tri||{};
  questoes.push([i+1,q.ano,q.area,q.id,q.co_item,q.habilidade,q.gabarito,t.a_discriminacao,t.b_dificuldade,t.c_chute,t.b_em_pontos_enem,q.total_respondentes,q.percentual_acerto,q.origem,c?.status,c?.source?.url,c?.modo,c?.texto_base,c?.comando,c?.referencia,...LETTERS.map(l=>c?.alternativas?.[l]),JSON.stringify((c?.imagens||[]).map(x=>({url:x.src||null,alt:x.alt||null,local:!!x.data}))),JSON.stringify(Object.fromEntries(LETTERS.map(l=>[l,(c?.altImages?.[l]||[]).map(x=>({url:x.src||null,alt:x.alt||null,local:!!x.data}))]))),q.topicInfo?.disciplinas?.join(";")||"",q.topicInfo?.assuntos?.join(";")||"",q.topicInfo?.metodo||"sem_classificacao",q.pedagogy?.habilidade_texto??null,q.pedagogy?.dificuldade?.score??null,q.pedagogy?.dificuldade?.label??null,q.pedagogy?.dificuldade?.min??null,q.pedagogy?.dificuldade?.max??null ]);
  answers.push([i+1,q.ano,q.area,q.id,q.gabarito]);
  if(q.origem==="inep_download_integral"&&q.proficiencia)for(const w of profileWidths)for(const row of q.proficiencia.serie?.[String(w)]||[]){
   const d=band(q,row,w),cc=d.counts;curvas.push([i+1,q.ano,q.area,q.id,w,d.inicio,d.fim,d.n,d.valid,...LETTERS.map(l=>cc[l]),cc.em_branco,cc.multipla,cc.nao_apresentado,cc.outra,...d.values])
  }
 });
 return {qFields,questoes,curveFields,curvas,answerFields:headers,answers,responseFields:["id_aluno",...items.map((_,i)=>"Q"+String(i+1).padStart(2,"0"))],metrics:examMetrics(items.map(x=>x.question))}
}
export function dataFiles(items,s,widths=WIDTHS){
 const d=dataset(items,s,widths);
 const readme="BANCO ENEM — arquivos desta prova\n\nquestoes.tsv: ordem, identidade, parâmetros TRI, estatísticas e fonte.\ncurvas.tsv: contagens por faixa; proporções em 0–1. Célula vazia significa dado indisponível.\ngabarito.tsv: use como chave da prova.\nrespostas-modelo.tsv: preencha um identificador de aluno e A-E por questão (branco = vazio). Não coloque dados pessoais desnecessários.\nA nota ENEM não pode ser obtida por média de b ou de % de acerto.\nDashboard de resultados: integração futura. Os dados podem ser usados hoje em Excel, LibreOffice ou Google Planilhas.\nDisciplinas e assuntos sugeridos são identificadores pedagógicos inferidos, não campos do INEP. A dificuldade 0–10 é uma transformação min-max de b por área; níveis relativos usam quintis e não são notas TRI.\nNenhuma resposta de aluno é enviada ao site.\n";
 return {"questoes.tsv":tsv([d.qFields,...d.questoes]),"curvas.tsv":tsv([d.curveFields,...d.curvas]),"gabarito.tsv":tsv([d.answerFields,...d.answers]),"respostas-modelo.tsv":tsv([d.responseFields]),"metadados.json":JSON.stringify({titulo:s.title,config:s,metricas:d.metrics,prova:items.map(x=>({ordem:items.indexOf(x)+1,ano:x.question.ano,area:x.question.area,id:x.question.id,fonte:x.content?.source}))},null,2),"LEIA-ME.txt":readme}
}
export async function makeZip(files,Z=null){
 Z=Z||await loadScript("jszip.min.js",()=>globalThis.JSZip);
 const zip=new Z();for(const [name,value] of Object.entries(files))zip.file(name,value);return zip.generateAsync({type:"blob",compression:"DEFLATE"})
}
export async function makeSQLite(items,s,widths=WIDTHS,SQL=null){
 if(!SQL){const init=await loadScript("sql-wasm.js",()=>globalThis.initSqlJs);SQL=await init({locateFile:f=>new URL("./vendor/"+f,import.meta.url).href})}
 const db=new SQL.Database(),d=dataset(items,s,widths);
 function makeTable(name,fields,rows,types={}){
  db.run('CREATE TABLE "'+name+'" ('+fields.map(f=>'"'+f+'" '+(types[f]||"TEXT")).join(",")+")");
  if(rows.length){const st=db.prepare('INSERT INTO "'+name+'" VALUES ('+fields.map(()=>"?").join(",")+")");try{db.run("BEGIN");rows.forEach(r=>st.run(r.map(x=>x==null?null:typeof x==="number"?x:String(x))));db.run("COMMIT")}finally{st.free()}}
 }
 try{
  const types=Object.fromEntries(["ordem","ano","co_item","habilidade","n_apresentados","n_validas","faixa","inicio","fim_exclusivo",...LETTERS,"em_branco","multipla","nao_apresentado","outra"].map(k=>[k,"INTEGER"]));
  for(const k of ["a","b","c","b_pontos_enem","acerto_pct","dificuldade_0_10","escala_b_min","escala_b_max",...LETTERS.map(l=>"proporcao_"+l)])types[k]="REAL";
  makeTable("questoes",d.qFields,d.questoes,types);makeTable("curvas",d.curveFields,d.curvas,types);makeTable("gabarito",d.answerFields,d.answers,types);
  makeTable("respostas",d.responseFields,[]);makeTable("metadados",["chave","valor"],[["titulo",s.title],["config",JSON.stringify(s)],["metrica",JSON.stringify(d.metrics)]]);
  db.run("CREATE INDEX curva_item ON curvas(ano,area,id,faixa,inicio)");return db.export()
 }finally{db.close()}
}
export function saveFile(value,name,mime){
 const blob=value instanceof Blob?value:new Blob([value],{type:mime||"application/octet-stream"}),url=URL.createObjectURL(blob),a=document.createElement("a");a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),4000)
}
export async function copyDocument(model){
 const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;");
 const parts=[];
 for(const b of [...model.header,...model.blocks,...(model.key.length?[text("GABARITO",{bold:true,title:true}),...model.key]:[])]){
  if(b.kind==="image"){parts.push(b.image?.data?'<p><img src="'+esc(b.image.data)+'" style="max-width:420px"></p>':b.image?.src?'<p><img src="'+esc(b.image.src)+'" style="max-width:420px"></p>':"<p>[Figura]</p>");continue}
  if(b.kind==="pagebreak"){parts.push("<p style='page-break-before:always'></p>");continue}
  parts.push('<p style="margin:0 0 6pt;font-family:'+esc(model.settings.font)+';font-size:'+model.settings.fontSize+'pt;'+(b.bold?'font-weight:bold;':'')+(b.italic?'font-style:italic;':'')+'">'+esc(b.text).replaceAll("\n","<br>")+'</p>')
 }
 const html=parts.join(""),plain=plainDocument(model);
 if(globalThis.ClipboardItem&&navigator.clipboard?.write){try{await navigator.clipboard.write([new ClipboardItem({"text/html":new Blob([html],{type:"text/html"}),"text/plain":new Blob([plain],{type:"text/plain"})})]);return "rich"}catch{}}
 await navigator.clipboard.writeText(plain);return "text"
}
