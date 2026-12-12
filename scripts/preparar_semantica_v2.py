"""Temporary text for neural embeddings: source references checked once more."""
import argparse,json
from pathlib import Path
from indexar_assuntos_v2 import get_source

def main():
    p=argparse.ArgumentParser();p.add_argument("--fonte",type=Path,required=True);p.add_argument("--conteudo",type=Path,required=True);p.add_argument("--saida",type=Path,required=True);a=p.parse_args();hf={};n=0
    with a.saida.open("w",encoding="utf-8") as f:
        for y in range(2009,2026):
            d=json.loads((a.conteudo/f"{y}.json").read_text())
            for k,refs in d["itens"].items():
                for ref in refs:
                    try:v=get_source(ref,y,a.fonte,hf)
                    except Exception:continue
                    if not v:continue
                    stem,alt,lang,correct=v
                    # Put the verified question and correct idea first; include alternatives
                    # for retrieval, not answer generation. The text is never committed.
                    clean=" ".join((" ".join(str(x or "") for x in (stem,correct,alt))).split())
                    if clean.strip():
                        f.write(json.dumps({"ano":y,"id":k,"text":clean},ensure_ascii=False)+"\n");n+=1;break
    if n<1900:raise RuntimeError(f"Somente {n} fontes disponíveis")
    print(n,"textos temporários")
if __name__=="__main__":main()
