"""Vincula fontes abertas de enunciados aos identificadores oficiais, sem copiar conteúdo.

Cada bloco de 45 respostas precisa corresponder à sequência do catálogo; não se
confia na disciplina informada pelo provedor, na cor isolada ou em um único gabarito.
A saída é uma tabela de referências, não uma republicação de textos/imagens.
"""
from __future__ import annotations
import argparse, json, re, subprocess, urllib.request
from collections import defaultdict, Counter
from pathlib import Path
from enem_v2 import AREAS, LETTERS, INEP_PROOFS
from enem_v2.publish import write_json

LANGS={0:"ingles",1:"espanhol"}
SOURCE="https://github.com/yunger7/enem-api"
HF="https://huggingface.co/datasets/maritaca-ai/enem/resolve/main/2024.jsonl"


def records_enemdev(root:Path,year:int,commit:str):
    records=[]
    for p in (root/"public"/str(year)/"questions").glob("*/details.json"):
        try:
            raw=json.loads(p.read_text(encoding="utf-8"))
            n=int(raw["index"]);key=raw["correctAlternative"]
            if raw["year"]!=year or not 1<=n<=180 or key not in LETTERS:continue
            path=p.relative_to(root).as_posix()
            records.append({"index":n,"gabarito":key,"lingua":raw.get("language"),
                "provider":"enem.dev","url":f"https://raw.githubusercontent.com/yunger7/enem-api/{commit}/{path}",
                "source_url":f"{SOURCE}/blob/{commit}/{path}","commit":commit,"licenca_fonte":"GPL-2.0"})
        except (KeyError,ValueError,TypeError):continue
    return records


def records_maritaca():
    with urllib.request.urlopen(HF,timeout=45) as stream:
        data=stream.read(4*1024*1024).decode("utf-8")
    out=[]
    for line in data.splitlines():
        if not line.strip():continue
        r=json.loads(line);ident=str(r["id"]);nums=[int(x) for x in re.findall(r"\d+",ident) if int(x)!=2024]
        if not nums:continue
        n=nums[-1];key=str(r.get("label","")).strip().upper()
        if not 1<=n<=180 or key not in (*LETTERS,"X","ANULADA"):continue
        lang="ingles" if re.search("ingles|english",ident,re.I) else "espanhol" if re.search("espanhol|spanish",ident,re.I) else None
        out.append({"index":n,"gabarito":key if key in LETTERS else "X","lingua":lang,
            "provider":"maritaca-ai","url":HF,"record_id":ident,"source_url":"https://huggingface.co/datasets/maritaca-ai/enem","licenca_fonte":"Apache-2.0"})
    return out


def match_forms(ref:dict,area:str,lang:int|None,block:list[dict]):
    forms=defaultdict(list)
    for raw in ref["itens"]:
        q=dict(zip(ref["colunas"],raw))
        if q["area"]!=area:continue
        for p0 in q["posicoes"]:
            p=dict(zip(ref["colunas_posicoes"],p0))
            if area=="LC" and p["lingua"] is not None and p["lingua"]!=lang:continue
            forms[(p["co_prova"],p["versao_digital"])].append((p["posicao_inep"],q))
    matched=[]
    for (code,version),rows in forms.items():
        if len(rows)!=45 or len({x[0] for x in rows})!=45:continue
        rows.sort(key=lambda x:x[0])
        if all(q["gabarito_original"]==r["gabarito"] or q["anulado_ou_abandonado"] and (q["gabarito_original"] not in LETTERS or r["gabarito"]=="X")
               for (_,q),r in zip(rows,block)):
            matched.append((code,tuple((q["id"],pos,q["gabarito_original"]) for pos,q in rows)))
    # Positions can be area-local on older tables. Identity is the ordered item vector.
    distinct={tuple(x[0] for x in m) for _,m in matched}
    if len(distinct)!=1:return None
    return matched


def map_year(ref:dict,records:list[dict],pdf_refs:dict):
    y=ref["ano"];out=defaultdict(list);audit=[]
    for area in AREAS:
        for lang in ((None,0,1) if area=="LC" else (None,)):
            for start in (1,46,91,136):
                by_n=defaultdict(list)
                lang_name=LANGS.get(lang)
                for r in records:
                    if start<=r["index"]<=start+44 and (r["lingua"] is None or r["lingua"]==lang_name):by_n[r["index"]].append(r)
                if not all(len(by_n[n])==1 for n in range(start,start+45)):continue
                # For foreign language layouts, require the source explicitly identifies it,
                # unless no alternate languages exist (then the None route is sufficient).
                if lang is not None and not any(by_n[n][0]["lingua"]==lang_name for n in range(start,start+45)):continue
                block=[by_n[n][0] for n in range(start,start+45)]
                m=match_forms(ref,area,lang,block)
                if not m:continue
                vectors={tuple(x[0] for x in v) for _,v in m};ids=next(iter(vectors))
                audit.append({"area":area,"lingua":lang,"inicio":start,"cadernos":[x[0] for x in m]})
                for idx,(ident,r) in enumerate(zip(ids,block)):
                    # Official active gabarito must agree; do not publish an unverified answer for an abandoned item.
                    positions=[{"co_prova":code,"posicao_inep":v[idx][1]} for code,v in m]
                    item_key=f"{area}/{ident}"
                    entry={**r,"numero_caderno":r["index"],"posicoes_conferidas":positions,
                           "status":"vetor_completo_conferido_catalogo",
                           "pagina_oficial":f"{INEP_PROOFS}/{y}"}
                    if not any(e["url"]==entry["url"] and e.get("record_id")==entry.get("record_id") for e in out[item_key]):out[item_key].append(entry)
    # If a source locator would point at distinct item IDs in the same snapshot,
    # leave those links pending instead of exposing a false correspondence.
    used=defaultdict(set)
    for key,entries in out.items():
        for e in entries:used[(e["url"],e.get("record_id"))].add(key)
    clean={key:[e for e in ents if len(used[(e["url"],e.get("record_id"))])==1] for key,ents in out.items()}
    clean={k:v for k,v in clean.items() if v}
    return {"ano":y,"status":"referencias_de_conteudo_conferidas_catalogo","itens":clean,
            "n_itens":len(clean),"n_registros_origem":len(records),"formularios_conferidos":audit,
            "nota":"Formas conferidas com a tabela de referência. O portal confere novamente ID, gabarito e posições com o item oficial quando disponível."}


def main():
    p=argparse.ArgumentParser();p.add_argument("--fonte",type=Path,required=True);p.add_argument("--referencia",type=Path,required=True);p.add_argument("--saida",type=Path,required=True);a=p.parse_args()
    commit=subprocess.check_output(["git","-C",str(a.fonte),"rev-parse","HEAD"],text=True).strip()
    indexes=[]
    for y in range(2009,2026):
        ref=json.loads((a.referencia/f"{y}.json").read_text())
        try: records=records_enemdev(a.fonte,y,commit) if y<=2023 else records_maritaca() if y==2024 else []
        except Exception as e:print(y,"fonte complementar indisponível:",str(e)[:200],flush=True);records=[]
        d=map_year(ref,records,{})
        write_json(a.saida/f"{y}.json",d)
        indexes.append({"ano":y,"n_itens":d["n_itens"],"n_registros_origem":d["n_registros_origem"]})
        print(y,"fonte:",len(records),"itens vinculados:",d["n_itens"],flush=True)
    write_json(a.saida/"indice.json",{"anos":indexes,"n_itens":sum(x["n_itens"] for x in indexes),
        "fontes":[{"nome":"enem.dev","url":SOURCE,"licenca":"GPL-2.0","revisao":commit},{"nome":"Maritaca AI","url":"https://huggingface.co/datasets/maritaca-ai/enem","licenca":"Apache-2.0"}],
        "nota":"Referências a fontes abertas, enunciados consultados diretamente no navegador, sem armazenar microdados individuais."},pretty=True)

if __name__=="__main__":main()
