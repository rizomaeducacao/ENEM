"""Investiga códigos de prova sem correspondência, sem publicar microdados individuais."""
from __future__ import annotations
import argparse, json, collections, tempfile, zipfile
from pathlib import Path
import fitz
import pandas as pd
from enem_v2 import AREAS
from enem_v2.aggregate import read_batches
from enem_v2.catalog import read_catalog, integer
from enem_v2.publish import write_json
from enem_v2.source import download_official, archive_inputs, _extract_member


def review(archive:Path,catalog, results, out:Path):
    groups=collections.Counter();total=0
    for batch in read_batches(results,80_000):
        total+=len(batch)
        for a in AREAS:
            p=batch["TP_PRESENCA_"+a].isin(["1","1.0"])
            f=pd.DataFrame({"prova":batch.loc[p,"CO_PROVA_"+a],"gab":batch.loc[p,"TX_GABARITO_"+a]})
            f["lingua"]=batch.loc[p,"TP_LINGUA"] if a=="LC" and "TP_LINGUA" in batch else ""
            for vals,n in f.groupby(["prova","gab","lingua"],dropna=False).size().items():
                code,key,lang=vals;c=integer(code);l=integer(lang)
                m=catalog.match(a,c,l,key)
                if m.indices is None:groups[(a,c,l,key,m.status)]+=int(n)
        if total%400000==0:print("Lidas:",total,flush=True)
    entries=[]
    for (area,code,lang,key,status),n in groups.most_common():
        if n<30:continue
        possible=[]
        for a,c in sorted(catalog.proof_codes):
            if a!=area:continue
            m=catalog.match(a,c,lang,key)
            if m.status=="ok":possible.append((c,tuple(m.indices)))
        maps={m for _,m in possible}
        entries.append({"area":area,"co_prova":code,"lingua":lang,"n":n,"motivo":status,
                        "gabarito_publico":key,"cadernos_com_gabarito_compativel":[c for c,_ in possible],
                        "n_mapeamentos_distintos":len(maps),"mapeamento_automatico":"nao_realizado"})
    unknown={x["co_prova"] for x in entries if x["co_prova"] is not None}
    docs=[];dictionary=[]
    with zipfile.ZipFile(archive) as z,tempfile.TemporaryDirectory() as d:
        for info in z.infolist():
            name=info.filename.lower()
            if info.is_dir():continue
            if not ((name.endswith(".pdf") and any(s in name for s in ("leia-me","leia_me","leiame"))) or (name.endswith(".xlsx") and ("dicion" in name))):continue
            target=Path(d)/Path(info.filename).name
            if info.compress_type==9:_extract_member(archive,info,target)
            else:target.write_bytes(z.read(info))
            if target.suffix.lower()==".pdf":
                with fitz.open(target) as document:
                    for page in document:
                        lines=page.get_text().splitlines()
                        for i,line in enumerate(lines):
                            if any(w in line.lower() for w in ("itens_prova","provas exclu","aplicação","reaplicação","código da prova","cadernos","parâmetros")):
                                docs.append({"arquivo":info.filename,"pagina":page.number+1,"referencia":line.strip()[:240]})
            elif target.suffix.lower()==".xlsx":
                from openpyxl import load_workbook
                wb=load_workbook(target,read_only=True,data_only=True)
                for sheet in wb:
                    for i,row in enumerate(sheet.iter_rows(values_only=True),1):
                        codes=[integer(str(x)) for x in row if x is not None and isinstance(x,(int,float,str)) and len(str(x))<20]
                        found=sorted({c for c in codes if c in unknown})
                        if found:dictionary.append({"arquivo":info.filename,"aba":sheet.title,"linha":i,"codigos":found,"campos":[str(x)[:170] for x in row if x is not None]})
                wb.close()
    write_json(out,{"ano":2025,"registros_lidos":total,"grupos_com_n_minimo_30":entries,
                    "n_registros_area_nao_mapeados":sum(groups.values()),"documentos":docs,"dicionario":dictionary,"status":"diagnostico_nao_altera_apuracao"},pretty=True)
    print("Grupos auditados:",len(entries),"linhas de dicionário:",len(dictionary))


def main():
    p=argparse.ArgumentParser();p.add_argument("--saida",type=Path,required=True);a=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="enem2025-") as tmp:
        zip_path,source=download_official(2025,Path(tmp))
        with archive_inputs(zip_path,2025) as (items,results):
            catalog=read_catalog(items,2025);review(zip_path,catalog,results,a.saida)
if __name__=="__main__":main()
