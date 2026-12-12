"""Cadernos do INEP: inventário oficial, extração de rascunhos e vínculo conferido.

Não promove automaticamente texto/imagens de terceiros à API pública.
O modo de auditoria registra apenas referências de página, recortes,
códigos, gabaritos e indicadores de qualidade. --rascunhos guarda localmente
a extração literal e os recortes para revisão; nenhuma IA inventa conteúdo.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import tempfile
import time
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import fitz

from . import INEP_PROOFS, LETTERS
from .source import inep_tls_context
from .publish import write_json

PDF_BASE = "https://download.inep.gov.br/enem/provas_e_gabaritos"
HEADER = re.compile(r"^\s*Q\s*U\s*E\s*S\s*T\s*[ÃA]\s*O\s*0*(\d{1,3})\b", re.I)
# Some PDFs draw a circle around the option while the character is plain A-E.
OPTION = re.compile(r"^\s*([A-EⒶⒷⒸⒹⒺ])(?:[).:\-]\s*|\s+|$)(.*)$")
CIRCLED = dict(zip("ⒶⒷⒸⒹⒺ","ABCDE"))
OFFSETS = {"LC":1,"CH":46,"CN":91,"MT":136}


def norm(s: str) -> str:
    return unicodedata.normalize("NFC",s).strip()


def plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD",s.lower()) if unicodedata.category(c)!="Mn")


def trusted(url: str) -> bool:
    p=urlparse(url)
    host=p.hostname or ""
    return p.scheme=="https" and (host=="www.gov.br" or host=="gov.br" or host=="inep.gov.br" or host.endswith(".inep.gov.br"))


def get(url: str,max_bytes: int=128*1024*1024) -> bytes:
    if not trusted(url):
        raise ValueError("URL não oficial: "+url)
    for attempt in range(3):
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"ENEM acervo educacional/2.0"})
            with urllib.request.urlopen(req,context=inep_tls_context(),timeout=100) as r:
                if not trusted(r.geturl()):
                    raise ValueError("Redirecionamento fora do domínio oficial")
                data=r.read(max_bytes+1)
                if len(data)>max_bytes:
                    raise ValueError("Arquivo excede o limite técnico")
                return data
        except (OSError,ValueError):
            if attempt==2: raise
            time.sleep(3*(attempt+1))
    raise AssertionError()


class ProofLinks(HTMLParser):
    def __init__(self,url):
        super().__init__(convert_charrefs=True)
        self.url=url;self.href=None;self.text=[];self.context="";self.block=None;self.buffer=[];self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("p","h2","h3","h4"):
            self.block=tag;self.buffer=[]
        if tag=="a":
            self.href=dict(attrs).get("href");self.text=[]
    def handle_data(self,data):
        if self.block:self.buffer.append(data)
        if self.href:self.text.append(data)
    def handle_endtag(self,tag):
        if tag==self.block:
            s=" ".join(" ".join(self.buffer).split())
            if "caderno" in plain(s) and len(s)<300:self.context=s
            self.block=None
        if tag=="a" and self.href:
            url=urljoin(self.url,self.href);label=" ".join(" ".join(self.text).split())
            if trusted(url) and urlparse(url).path.lower().endswith(".pdf"):
                candidate=plain(label+" "+url.rsplit("/",1)[-1])
                kind="gabarito" if "gabarito" in plain(label) or re.search(r"(^|_)gb_",candidate) else "prova" if re.search(r"\bprova\b|_pv_",candidate) else "outro"
                if kind!="outro": self.links.append({"url":url,"tipo":kind,"rotulo":label,"contexto":self.context})
            self.href=None;self.text=[]


def inventory(year:int) -> dict:
    url=f"{INEP_PROOFS}/{year}"
    parser=ProofLinks(url)
    parser.feed(get(url,8*1024*1024).decode("utf-8",errors="replace"))
    links=list({x["url"]:x for x in parser.links}.values())
    return {"ano":year,"fonte":url,"arquivos":links,"n_provas":sum(x["tipo"]=="prova" for x in links),"n_gabaritos":sum(x["tipo"]=="gabarito" for x in links)}


def is_footer(s):
    x=plain(s)
    return bool(re.fullmatch(r"\d{1,3}",s) or re.search(r"\b(?:enem\s*20\d\d|caderno\s+\d+.*dia|\d.*dia.*caderno\s+\d+)\b",x) or
                ("suas tecnologias" in x and ("caderno" in x or "dia" in x)))


def lines(page,clip=None):
    out=[]
    for b in page.get_text("dict",clip=clip)["blocks"]:
        if b.get("type")!=0:continue
        for l in b.get("lines",[]):
            text=norm("".join(s["text"] for s in l["spans"]))
            if text:out.append((fitz.Rect(l["bbox"]),text))
    return sorted(out,key=lambda x:(round(x[0].y0,1),x[0].x0))


def split_content(seq):
    hits=[]
    for i,line in enumerate(seq):
        m=OPTION.match(line)
        if m:hits.append((i,CIRCLED.get(m.group(1),m.group(1)),m.group(2)))
    # Choose the final complete ordered sequence to avoid treating prose as option A.
    last=None
    for j,(i,l,v) in enumerate(hits):
        if l!="A":continue
        chosen=[(i,l,v)]
        for hit in hits[j+1:]:
            if hit[1]==LETTERS[len(chosen)]:chosen.append(hit)
            if len(chosen)==5:break
        if len(chosen)==5:last=chosen
    if not last:
        return {"enunciado_integral":"\n".join(seq),"texto_base":None,"comando":None,"alternativas":{}, "status_extracao":"revisar_alternativas"}
    stem=seq[:last[0][0]]
    options={}
    for j,(i,l,first) in enumerate(last):
        end=last[j+1][0] if j+1<5 else len(seq)
        options[l]="\n".join([first,*seq[i+1:end]]).strip() or None
    return {"enunciado_integral":"\n".join(stem),"texto_base":"\n".join(stem[:-1]) or None,
            "comando":stem[-1] if stem else None,"alternativas":options,"status_extracao":"rascunho_revisar_comando"}


def extract_pdf(path: Path,url: str,drafts: Path|None=None) -> list[dict]:
    if drafts:drafts.mkdir(parents=True,exist_ok=True)
    results=[];sha=hashlib.sha256(path.read_bytes()).hexdigest()
    with fitz.open(path) as doc:
        for page in doc:
            records=lines(page)
            anchors=[(r,int(m.group(1))) for r,s in records if (m:=HEADER.match(s)) and 1<=int(m.group(1))<=180]
            # Question numbers are deliberately not inferred from surrounding text.
            if not anchors:continue
            mid=page.rect.width/2
            two=any(r.x0>=mid-8 for r,_ in anchors) and any(r.x0<mid-8 for r,_ in anchors)
            groups=defaultdict(list)
            for r,n in anchors:groups[int(r.x0>=mid-8) if two else 0].append((r,n))
            for col,group in sorted(groups.items()):
                group.sort(key=lambda x:x[0].y0)
                left=mid-6 if two and col else 0;right=mid+6 if two and col==0 else page.rect.width
                for i,(r,n) in enumerate(group):
                    bottom=group[i+1][0].y0-1 if i+1<len(group) else page.rect.height-24
                    rect=fitz.Rect(left,max(0,r.y0-2),right,max(r.y1+2,bottom))
                    seq=[s for box,s in lines(page,rect) if not HEADER.match(s) and not (is_footer(s) and box.y0>page.rect.height*.88)]
                    draft=split_content(seq)
                    images=[]
                    for info in page.get_image_info():
                        box=fitz.Rect(info["bbox"]);inter=rect&box
                        if not inter.is_empty and inter.get_area()>0.60*box.get_area() and box.width>12 and box.height>12:
                            images.append([round(x,2) for x in box])
                    row={"numero":n,"pagina":page.number+1,"bbox":[round(x,2) for x in rect],
                         "pdf_url":url,"sha256_pdf":sha,"status_extracao":draft["status_extracao"],
                         "alternativas_detectadas":sorted(draft["alternativas"]),
                         "imagens_embutidas_bbox":images,"linhas_extraidas":len(seq),
                         "revisao_obrigatoria":True}
                    if drafts:
                        name=f"q{n:03d}-p{page.number+1:02d}-{len(results):03d}"
                        crop=drafts/(name+".png");page.get_pixmap(clip=rect,dpi=140).save(crop)
                        # Recorte preserva mapas, equações, vetores e alternativas gráficas.
                        draft["recorte"]=crop.name;write_json(drafts/(name+".json"),{**row,**draft},pretty=True)
                    results.append(row)
    occurrence=Counter()
    for r in results:
        occurrence[r["numero"]]+=1;r["ocorrencia"]=occurrence[r["numero"]]
    return results


def parse_gabarito(path: Path) -> dict[int,list[str]]:
    # Locate rows using the geometric y-coordinate, then read each independent
    # question-number and its adjacent letters across the answer-key tables.
    result={}
    with fitz.open(path) as doc:
        for page in doc:
            groups=[]
            for w in sorted(page.get_text("words"),key=lambda z:((z[1]+z[3])/2,z[0])):
                y=(w[1]+w[3])/2
                if not groups or abs(groups[-1][0]-y)>3.2:groups.append((y,[w]))
                else:groups[-1][1].append(w)
            for _,ws in groups:
                ws.sort(key=lambda z:z[0])
                for i,w in enumerate(ws):
                    if not re.fullmatch(r"\d{1,3}",w[4]):continue
                    n=int(w[4])
                    if not 1<=n<=180:continue
                    ls=[]
                    for nxt in ws[i+1:]:
                        s=plain(nxt[4]).upper()
                        if re.fullmatch(r"\d{1,3}",s):break
                        if s in LETTERS or s in ("X","*","ANULADA","ANULADO"):
                            ls.append("X" if s not in LETTERS else s)
                        elif ls:break
                    if ls and len(ls)<=2:
                        if n in result and result[n]!=ls:continue
                        result[n]=ls
    return result


def map_booklet(ref:dict,keys:dict,area:str,language:int|None) -> dict:
    start=OFFSETS[area]
    try:
        expected=[keys[n][language if area=="LC" and n<=5 and language is not None else 0] for n in range(start,start+45)]
    except (KeyError,IndexError):
        return {"area":area,"lingua":language,"status":"gabarito_incompleto","itens":{}}
    forms=defaultdict(list)
    for raw in ref["itens"]:
        q=dict(zip(ref["colunas"],raw))
        if q["area"]!=area:continue
        for pos in q["posicoes"]:
            p=dict(zip(ref["colunas_posicoes"],pos))
            if area=="LC" and p["lingua"] is not None and p["lingua"]!=language:continue
            forms[(p["co_prova"],p["versao_digital"])].append((p["posicao_inep"],q))
    matched=[]
    for (code,version),entries in forms.items():
        if len(entries)!=45 or len({x[0] for x in entries})!=45:continue
        entries.sort(key=lambda x:x[0]);questions=[x[1] for x in entries]
        if all(q["gabarito_original"]==k or (q["anulado_ou_abandonado"] and (k=="X" or q["gabarito_original"] not in LETTERS)) for q,k in zip(questions,expected)):
            matched.append((code,version,tuple(q["id"] for q in questions)))
    distinct={x[2] for x in matched}
    if len(distinct)!=1:
        return {"area":area,"lingua":language,"status":"vinculo_ambiguo" if distinct else "sem_correspondencia","n_cadernos_compativeis":len(matched),"itens":{}}
    ids=next(iter(distinct))
    return {"area":area,"lingua":language,"status":"vetor_gabarito_conferido_referencia",
            "cadernos_compativeis":sorted({x[0] for x in matched}),
            "itens":{str(start+i):ident for i,ident in enumerate(ids)}}


def pilot(year:int,ref_path:Path,out:Path,drafts:Path|None):
    ref=json.loads(ref_path.read_text(encoding="utf-8"))
    reports=[]
    for day,card,areas in ((1,1,("LC","CH")),(2,7,("CN","MT"))):
        url=f"{PDF_BASE}/{year}_PV_impresso_D{day}_CD{card}.pdf"
        keyurl=f"{PDF_BASE}/{year}_GB_impresso_D{day}_CD{card}.pdf"
        try:
            with tempfile.TemporaryDirectory(prefix="enem-caderno-") as tmp:
                pdf=Path(tmp)/"prova.pdf";key=Path(tmp)/"gabarito.pdf"
                raw=get(url);k=get(keyurl)
                if not raw.startswith(b"%PDF") or not k.startswith(b"%PDF"):raise ValueError("Resposta não é PDF")
                pdf.write_bytes(raw);key.write_bytes(k)
                questions=extract_pdf(pdf,url,drafts/f"D{day}" if drafts else None)
                keys=parse_gabarito(key)
                mappings=[map_booklet(ref,keys,a,l) for a in areas for l in ((0,1) if a=="LC" else (None,))]
                for q in questions:
                    number=q["numero"];area=next((a for a in areas if OFFSETS[a]<=number<OFFSETS[a]+45),None)
                    # Foreign language occurrences are not assigned without verifying
                    # the language heading. The rest use a complete answer-key vector.
                    if area=="LC" and number<=5:q["vinculo_status"]="revisar_lingua";continue
                    found=[m["itens"].get(str(number)) for m in mappings if m["area"]==area and m["itens"].get(str(number))]
                    if len(set(found))==1:
                        q["area"]=area;q["id"]=found[0];q["vinculo_status"]="gabarito_conferido_referencia"
                    else:q["vinculo_status"]="pendente"
                counts=Counter(q["status_extracao"] for q in questions)
                reports.append({"dia":day,"caderno_impresso":card,"pdf":url,"gabarito":keyurl,
                    "sha256_gabarito":hashlib.sha256(k).hexdigest(),"n_questoes_detectadas":len(questions),
                    "n_questoes_com_vinculo":sum("id" in q for q in questions),"extracao":dict(counts),
                    "mapeamentos":mappings,"questoes":questions})
        except Exception as e:
            reports.append({"dia":day,"pdf":url,"gabarito":keyurl,"erro":str(e)})
    write_json(out/f"{year}-piloto.json",{"ano":year,"status":"auditoria_de_cadernos_nao_publicar_conteudo", "cadernos":reports},pretty=True)
    print(year,[(x.get("dia"),x.get("n_questoes_detectadas"),x.get("n_questoes_com_vinculo"),x.get("erro")) for x in reports])


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--anos",nargs="+",type=int,required=True);p.add_argument("--saida",type=Path,required=True)
    p.add_argument("--referencia",type=Path,default=Path("dados/v2-referencia"))
    p.add_argument("--piloto",action="store_true");p.add_argument("--rascunhos",type=Path)
    a=p.parse_args();a.saida.mkdir(parents=True,exist_ok=True)
    for year in a.anos:
        try:
            d=inventory(year);write_json(a.saida/f"{year}-inventario.json",d,pretty=True)
            print(year,d["n_provas"],d["n_gabaritos"])
        except Exception as e:
            write_json(a.saida/f"{year}-inventario.json",{"ano":year,"erro":str(e)},pretty=True)
        if a.piloto:pilot(year,a.referencia/f"{year}.json",a.saida,a.rascunhos/str(year) if a.rascunhos else None)


if __name__=="__main__":main()
