"""Índice de palavras e classificação temática interpretativa.

Lê somente itens já vinculados por vetor de gabarito, verifica o localizador,
ano e resposta novamente. Não republica enunciados nem dados individuais.
"""
from __future__ import annotations
import argparse, collections, json, re, unicodedata, urllib.request
from pathlib import Path
from functools import lru_cache

STOP = set("a o e os as de da do das dos em no na nos nas um uma uns umas por para que com como ao aos se sua seu seus suas mais muito muita esse essa este esta isso isto aquele aquela foi ser sao tem ter ha sobre entre pelo pela pelos pelas mesmo ainda qual quais quando onde sem mas ou porque ate apos durante".split())
TOKEN = re.compile(r"[a-z0-9]+")
def fold(text):
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", str(text or ""))
    text = re.sub(r"https?://[^\s)]+", " ", text)
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))

def words(text):
    return TOKEN.findall(fold(text))

def singular(word):
    if len(word)>4 and word.endswith(("oes","aes")): return word[:-3]+"ao"
    if len(word)>3 and word.endswith("s"): return word[:-1]
    return word

def terms(text):
    return {singular(x) for x in words(text) if len(x)>=2 and x not in STOP}

def hash_word(w):
    h=2166136261
    for c in w:
        h=((h^ord(c))*16777619)&0xFFFFFFFF
    return h

@lru_cache(maxsize=4096)
def pattern(s):
    # Treat common singular/plural forms identically; retain prefix wildcards.
    phrase=" ".join(w if w.endswith("*") else singular(w) for w in fold(s).split())
    return re.compile(r"(?<![a-z0-9])"+re.escape(phrase).replace(r"\*",r"[a-z0-9]*")+r"(?![a-z0-9])")

def hits(patterns,text):
    return [p for p in patterns if pattern(p).search(text)]

def classify(area, stem, alternatives, taxonomy, language=None, correct=""):
    if area=="LC" and language in ("ingles","english","espanhol","spanish"):
        disc="ingles" if language in ("ingles","english") else "espanhol"
        return [disc],[disc+".leitura_"+disc],"idioma_da_fonte"
    stem=" ".join(singular(w) for w in words(stem)); choices=" ".join(singular(w) for w in words(alternatives)); correct=" ".join(singular(w) for w in words(correct))
    candidates=[]
    for k,t in taxonomy["assuntos"].items():
        disc=t["disciplina"]
        if taxonomy["disciplinas"][disc]["area"]!=area: continue
        if disc in ("ingles","espanhol"): continue
        strong=hits(t["fortes"],stem)
        weak=hits(t["apoio"],stem)
        correct_strong=hits(t["fortes"],correct)
        correct_weak=hits(t["apoio"],correct)
        score=4*len(strong)+1.35*len(weak)
        # The verified correct alternative can corroborate the subject, but distractors alone cannot.
        score+=min(4,2.3*len(correct_strong)+.6*len(correct_weak))
        if score>=2.7:
            score+=min(2.0,.6*len(hits(t["fortes"],choices))+.2*len(hits(t["apoio"],choices)))
        if score>=4 and (strong or len(weak)>=3 or (correct_strong and (weak or len(correct_strong)>=2))):
            candidates.append((score,k,disc))
    candidates.sort(key=lambda a:(-a[0],a[1]))
    chosen=[]
    if candidates:
        threshold=max(4.0, candidates[0][0]*.57)
        for score,k,disc in candidates:
            if score>=threshold and len(chosen)<4: chosen.append((k,disc))
    ds=list(dict.fromkeys(disc for _,disc in chosen))
    if area=="MT" and not ds:ds=["matematica"]
    return ds,[k for k,_ in chosen],"regras_textuais_v2" if chosen else ("area_oficial" if area=="MT" else "sem_classificacao")

def read_maritaca(url):
    with urllib.request.urlopen(url,timeout=60) as stream:
        return {str(v["id"]):v for v in map(json.loads,stream.read(10*1024*1024).decode("utf-8").splitlines()) if v.get("id") is not None}

def get_source(ref,year,root,hf):
    if ref["provider"]=="enem.dev":
        path=ref["url"].split("/public/",1)[-1]
        # Restrict the local source to details JSON files in the expected year.
        if not re.fullmatch(rf"{year}/questions/[^/]+/details\.json",path): return None
        d=json.loads((root/"public"/path).read_text(encoding="utf-8"))
        if int(d.get("year",-1))!=year or int(d.get("index",-1))!=int(ref["numero_caderno"]) or d.get("correctAlternative")!=ref["gabarito"]: return None
        stem="\n".join(str(d.get(k) or "") for k in ("context","alternativesIntroduction"))
        alt="\n".join(str(a.get("text") or "") for a in d.get("alternatives",[]))
        correct=next((a.get("text","") for a in d.get("alternatives",[]) if a.get("letter")==ref["gabarito"]),"")
        return stem,alt,d.get("language") or ref.get("lingua"),correct
    if ref["provider"]=="maritaca-ai":
        url=ref["url"]
        if url not in hf:hf[url]=read_maritaca(url)
        row=hf[url].get(str(ref["record_id"]))
        if not row or str(row.get("label","")).strip().upper()!=ref["gabarito"]:return None
        alt="\n".join(str(a.get("text","") if isinstance(a,dict) else a) for a in row.get("alternatives",[]))
        alternatives=row.get("alternatives",[]);idx="ABCDE".find(ref["gabarito"]);correct=alternatives[idx] if 0<=idx<len(alternatives) else ""
        if isinstance(correct,dict):correct=correct.get("text","")
        return str(row.get("question","")),alt,ref.get("lingua"),str(correct)
    return None

def build_year(content,taxonomy,root,hf):
    y=int(content["ano"]); items={}; errors=0; counts=collections.Counter(); topic_counts=collections.Counter()
    for k,refs in sorted(content["itens"].items()):
        area=k.split("/",1)[0]
        if area not in ("CH","CN","LC","MT"): continue
        source=None
        for ref in refs:
            try:
                source=get_source(ref,y,root,hf)
                if source:break
            except Exception:
                continue
        if not source:
            errors+=1;continue
        stem,alt,lang,correct=source
        ds,ts,method=classify(area,stem,alt,taxonomy,lang,correct)
        tokens=sorted({hash_word(w) for w in terms(stem+" "+alt)})
        items[k]={"disciplinas":ds,"assuntos":ts,"metodo":method,"tokens":tokens}
        counts.update(ds);topic_counts.update(ts)
    return {"ano":y,"schema":1,"taxonomia":taxonomy["versao"],"itens":items,"n_indexados":len(items),"n_vinculados":len(content["itens"]),"n_classificados":sum(bool(v["assuntos"]) for v in items.values()),"falhas":errors,"disciplinas":dict(counts),"assuntos":dict(topic_counts)}

def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fonte",type=Path,required=True);p.add_argument("--conteudo",type=Path,required=True);p.add_argument("--taxonomia",type=Path,required=True);p.add_argument("--saida",type=Path,required=True)
    a=p.parse_args();taxonomy=json.loads(a.taxonomia.read_text());hf={};years=[]
    # Publish labels, identifiers, and methods; keep raw keyword rules in source branch.
    write(a.saida/"taxonomia.json",{"schema":1,"versao":taxonomy["versao"],"disciplinas":taxonomy["disciplinas"],"assuntos":{k:{"label":v["label"],"disciplina":v["disciplina"]} for k,v in taxonomy["assuntos"].items()},"nota":"Classificação pedagógica automática, aproximada e não oficial do INEP. Um item pode pertencer a vários temas. Índice léxico normalizado, sem armazenar texto."})
    for y in range(2009,2026):
        c=json.loads((a.conteudo/f"{y}.json").read_text())
        d=build_year(c,taxonomy,a.fonte,hf)
        write(a.saida/f"{y}.json",d)
        summary={k:v for k,v in d.items() if k!="itens"};years.append(summary)
        print(y,d["n_indexados"],"indexados;",d["n_classificados"],"com assuntos;",d["falhas"],"falhas",flush=True)
    total=sum(x["n_indexados"] for x in years);linked=sum(x["n_vinculados"] for x in years)
    if not total or total<.95*linked: raise RuntimeError(f"Cobertura insuficiente: {total}/{linked}")
    write(a.saida/"indice.json",{"schema":1,"taxonomia":taxonomy["versao"],"anos":years,"n_indexados":total,"n_vinculados":linked,"n_classificados":sum(x["n_classificados"] for x in years),"nota":"Busca lexical sem texto reproduzido; classificação inferida e não oficial."})
if __name__=="__main__":main()
