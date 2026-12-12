"""Extract the public ENEM matrix verbatim and compute an area-specific min/max b scale."""
import argparse, json, re, subprocess, tempfile, urllib.request
from pathlib import Path
import math, time
from enem_v2.source import inep_tls_context
URL="https://download.inep.gov.br/enem/outros_documentos/enem_matriz_referencia.pdf"
AREAS=["LC","MT","CN","CH"]
REPORT="https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/relatorio_pedagogico_enem_2009_2010.pdf"

def parse_matrix(text):
    # The four ordered H1–H30 sequences occur before the objects of knowledge.
    # Trim each skill before the next competence/heading.
    matches=list(re.finditer(r"(?m)^\s*H\s*(\d{1,2})\s*[-–—]\s*",text))
    result={}
    for i in range(len(matches)-29):
        seq=matches[i:i+30]
        if [int(m.group(1)) for m in seq]!=list(range(1,31)):continue
        if len(result)>=4:break
        area=AREAS[len(result)];skills={}
        for j,m in enumerate(seq):
            end=matches[i+j+1].start() if i+j+1<len(matches) else len(text)
            raw=text[m.end():end]
            raw=re.split(r"(?im)^\s*(?:Competência\s+de\s+área|MATRIZ\s+DE\s+REFER[ÊE]NCIA|ANEXO|Objetos\s+de\s+conhecimento|Ciências\s+(?:Humanas|da Natureza)|Matemática\s+e\s+suas\s+Tecnologias|Linguagens,\s+Códigos)",raw,maxsplit=1)[0]
            # Skills end with a full stop; strip following line headings and page numbers.
            raw=re.sub(r"(?m)^\s*\d{1,3}\s*$"," ",raw)
            clean=" ".join(raw.split())
            # Each published skill is one sentence. Avoid unrelated paragraphs/footers.
            stop=re.search(r"\.(?=\s|$)",clean)
            if stop:clean=clean[:stop.end()]
            # PDF with scrambled font maps can appear to have H1..H30 while
            # producing unreadable text. Never publish gibberish.
            ratio=sum(c.isascii() or c in "áàâãéêíóôõúüçÁÀÂÃÉÊÍÓÔÕÚÜÇ–—º°“”" for c in clean)/max(1,len(clean))
            if len(clean)<15 or len(clean)>650 or ratio<.98 or any(ord(c)<32 for c in clean):raise ValueError(f"Texto suspeito {area} H{j+1}: {len(clean)}")
            skills[str(j+1)]=clean
        result[area]=skills
    if set(result)!=set(AREAS) or any(len(x)!=30 for x in result.values()):raise ValueError("Matriz não contém as 120 habilidades esperadas")
    return result

def ranges(root):
    overview=json.loads((root/"indice.json").read_text())
    result={}
    years=[]
    for y in overview["anos"]:
        if y["status"]!="validado_inep":continue
        year=y["ano"];years.append(year)
        doc=json.loads((root/str(year)/"indice.json").read_text())
        for a,items in doc["areas"].items():
            dst=result.setdefault(a,[])
            for q in items:
                b=(q.get("tri") or {}).get("b_em_pontos_enem")
                if not q.get("anulado_ou_abandonado") and isinstance(b,(int,float)) and math.isfinite(b):dst.append(b)
    def summary(v):
        v=sorted(v)
        def q(p):
            i=(len(v)-1)*p;lo=int(i);hi=min(lo+1,len(v)-1)
            return round(v[lo]+(v[hi]-v[lo])*(i-lo),3)
        return {"min":v[0],"max":v[-1],"n":len(v),"quintis":[q(.2),q(.4),q(.6),q(.8)]}
    return {"schema":2,"metodo":"minmax_b_por_area_e_quintis","anos_validados":sorted(years),"areas":{a:summary(v) for a,v in result.items() if v},"nota":"Escala pedagógica de 0 a 10 por área, usando mínimo e máximo dos parâmetros b em pontos ENEM de itens não anulados das edições validadas. As categorias qualitativas usam quintis de b da mesma área. Não é uma escala oficial de notas, nem percentual de acertos."}

def main():
    p=argparse.ArgumentParser();p.add_argument("--data",type=Path,required=True);p.add_argument("--saida",type=Path,required=True);p.add_argument("--pdf",type=Path);a=p.parse_args()
    a.saida.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        pdf=a.pdf or Path(t)/"matriz.pdf"
        if not a.pdf:
            for attempt in range(5):
                try:
                    req=urllib.request.Request(REPORT,headers={"User-Agent":"Banco ENEM - educacao; pesquisa"})
                    with urllib.request.urlopen(req,context=inep_tls_context(),timeout=90) as resp:pdf.write_bytes(resp.read())
                    if pdf.read_bytes()[:4]!=b"%PDF":raise ValueError("Resposta não é PDF")
                    break
                except Exception as e:
                    print("Tentativa",attempt+1,str(e)[:150],flush=True)
                    if attempt==4:raise
                    time.sleep(3+attempt*3)
        text=subprocess.check_output(["pdftotext","-layout",str(pdf),"-"],text=True)
        mat=parse_matrix(text)
        (a.saida/"habilidades.json").write_text(json.dumps({"fonte":URL,"fonte_transcricao":REPORT,"matriz":mat},ensure_ascii=False,indent=2)+"\n")
        for area,h in mat.items(): print(area,"H1:",h["1"][:70],"H30:",h["30"][:70])
    r=ranges(a.data);(a.saida/"escala.json").write_text(json.dumps(r,ensure_ascii=False,indent=2)+"\n");print(r)
if __name__=="__main__":main()
