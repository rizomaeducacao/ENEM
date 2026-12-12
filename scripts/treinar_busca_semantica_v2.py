"""Compact, locally executable latent-semantic model (TF-IDF + truncated SVD).
Learns term associations from linked question texts and curated taxonomy anchors.
No question text or answers are exported from training.
"""
import argparse, base64, json, collections
from pathlib import Path
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from indexar_assuntos_v2 import terms, hash_word

def pack(v):
    maximum=float(np.max(np.abs(v))) if len(v) else 0
    scale=maximum/127 if maximum else 1
    q=np.clip(np.rint(v/scale),-127,127).astype(np.int8)
    return [base64.b64encode(q.tobytes()).decode("ascii"),round(scale,8)]

def write(p,obj):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n")

def text_for_topic(taxonomy,k):
    t=taxonomy["assuntos"].get(k)
    if not t:return ""
    return " ".join([taxonomy["disciplinas"][t["disciplina"]]["label"],t["label"],*t["fortes"],*t["apoio"]]).replace("*","")

def main():
    p=argparse.ArgumentParser();p.add_argument("--textos",type=Path,required=True);p.add_argument("--taxonomia",type=Path,required=True);p.add_argument("--assuntos",type=Path,required=True);p.add_argument("--saida",type=Path,required=True);a=p.parse_args()
    rows=[json.loads(x) for x in a.textos.read_text().splitlines() if x.strip()]
    tax=json.loads(a.taxonomia.read_text());tags={}
    for y in range(2009,2026):
        f=a.assuntos/f"{y}.json"
        if f.exists(): tags[y]=json.loads(f.read_text())["itens"]
    docs=[]
    for r in rows:
        topics=tags.get(r["ano"],{}).get(r["id"],{}).get("assuntos",[])
        # Use labels and discriminative topic vocabulary as pedagogical context,
        # not a copy of the original source metadata.
        docs.append(r["text"]+" "+" ".join(text_for_topic(tax,k) for k in topics))
    training=docs+[text_for_topic(tax,k) for k in tax["assuntos"]]
    vec=TfidfVectorizer(analyzer=lambda s:sorted(terms(s)),binary=True,min_df=2,max_features=10000,dtype=np.float32)
    x=vec.fit_transform(training)
    svd=TruncatedSVD(n_components=min(96,x.shape[0]-1,x.shape[1]-1),n_iter=8,random_state=42)
    projected=normalize(svd.fit_transform(x)[:len(rows)])
    vocab={}
    for term,i in vec.vocabulary_.items():vocab[str(hash_word(term))]=pack(svd.components_[:,i]*vec.idf_[i])
    years=collections.defaultdict(dict)
    for r,v in zip(rows,projected):years[r["ano"]][r["id"]]=pack(v)[0]
    for y,vs in years.items():write(a.saida/f"{y}.json",{"ano":y,"vetores":vs})
    # Use the actual model to verify naturally worded query retrieval.
    test="Quero uma questão de geografia sobre crescimento das cidades, moradia, periferias e desigualdade no espaço urbano"
    v=normalize(svd.transform(vec.transform([test])))[0];scores=projected@v
    top=[{"ano":rows[i]["ano"],"id":rows[i]["id"],"score":round(float(scores[i]),4),"assuntos":tags.get(rows[i]["ano"],{}).get(rows[i]["id"],{}).get("assuntos",[])} for i in np.argsort(-scores)[:12]]
    if not np.isfinite(scores).all() or not len(vocab):raise RuntimeError("Modelo inválido")
    write(a.saida/"modelo.json",{"schema":1,"model":"LSA-ENEM-96","dim":svd.n_components,"vocab":vocab,"nota":"Modelo semântico leve treinado sobre o acervo e a taxonomia; não utiliza modelo generativo."})
    write(a.saida/"indice.json",{"schema":1,"model":"LSA-ENEM-96","dim":svd.n_components,"n":len(rows),"n_terms":len(vocab),"anos":[{"ano":y,"n":len(vs)} for y,vs in sorted(years.items())],"teste":{"query":test,"top":top}})
    print("Modelo:",len(rows),"itens;",len(vocab),"termos;",svd.n_components,"dimensões. Teste:",top)
if __name__=="__main__":main()
