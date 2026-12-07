"""Gera um JSON por questão em dados/questoes/{ano}/{area}/{numero}.json,
cruzando microdados de participantes (proporções + proficiência) com
ITENS_PROVA (parâmetros TRI oficiais e gabarito).

Campos de enunciado (comando, texto_base, alternativas, imagem) não existem
nos microdados do INEP — o script lascia eles como null/placeholder para
você alimentar depois (ex.: a partir das provas publicadas ou de outra API).

Uso:
    python src/gerar_questoes.py --ano 2023 [--itens-dir /caminho/itens]
"""

import argparse
import json
from pathlib import Path

import pandas as pd

BASE = Path(__file__).resolve().parent.parent
DATA_DIR = BASE / "data"
ITENS_DIR = BASE / "dados_itens"
OUT_DIR = BASE / "dados" / "questoes"

AREAS = {"LC": "Linguagens e Códigos", "CH": "Ciências Humanas",
         "CN": "Ciências da Natureza", "MT": "Matemática"}
NOTAS = {"LC": "NU_NOTA_LC", "CH": "NU_NOTA_CH", "CN": "NU_NOTA_CN", "MT": "NU_NOTA_MT"}
# posição no caderno = índice no vetor TX_RESPOSTAS + offset da área
OFFSET = {"LC": 0, "CH": 45, "CN": 90, "MT": 135}
LETTERS = ["A", "B", "C", "D", "E"]
N_BINS = 10


def encontrar_csv(ano_dir: Path) -> Path:
    cands = list(ano_dir.rglob("*.csv")) + list(ano_dir.rglob("*.CSV"))
    for c in cands:
        if any(k in c.name.lower() for k in ("resumo", "microdados", "participante")):
            return c
    return cands[0]


def carregar_itens(ano: int, itens_dir: Path) -> pd.DataFrame:
    p = itens_dir / str(ano) / f"ITENS_PROVA_{ano}.csv"
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p, sep=";", encoding="latin-1", dtype=str)
    df = df.rename(columns={"CO_POSICAO": "posicao", "SG_AREA": "area",
                            "CO_ITEM": "co_item", "TX_GABARITO": "gabarito",
                            "NU_PARAM_A": "a", "NU_PARAM_B": "b", "NU_PARAM_C": "c",
                            "CO_PROVA": "co_prova"})
    return df


def gerar_ano(ano: int, n_bins: int = N_BINS):
    ano_dir = DATA_DIR / str(ano)
    csv = encontrar_csv(ano_dir)
    print(f"[{ano}] lendo {csv}")
    df = None
    for sep in [";", ","]:
        try:
            d = pd.read_csv(csv, sep=sep, encoding="latin-1", low_memory=False)
            if any(c.startswith("TX_RESPOSTAS") for c in d.columns):
                df = d
                break
        except Exception:
            pass
    itens = carregar_itens(ano, ITENS_DIR)

    for area, col_nota in NOTAS.items():
        col_resp, col_gab = f"TX_RESPOSTAS_{area}", f"TX_GABARITO_{area}"
        if col_resp not in df.columns or col_nota not in df.columns:
            continue
        resp = df[col_resp].astype(str).str.strip().str.upper()
        gab = df[col_gab].astype(str).str.strip().str.upper() if col_gab in df.columns else None
        theta = pd.to_numeric(df[col_nota], errors="coerce")
        n = int(resp.str.len().max())
        out_area = OUT_DIR / str(ano) / area
        out_area.mkdir(parents=True, exist_ok=True)

        for i in range(n):
            r = resp.str[i]
            r = r.where(r.str.len() == 1)
            g = gab.str[i] if gab is not None else None
            g = g.where(g.str.len() == 1) if g is not None else None
            gabarito = g.mode().iloc[0] if g is not None and g.notna().any() else None
            total = int(r.notna().sum())
            if total == 0:
                continue
            proporcoes = {l: round(float((r == l).sum() / total), 6) for l in LETTERS}

            # bins de proficiência
            mask = theta.notna() & r.notna()
            t, rr = theta[mask], r[mask]
            prof = []
            if len(t) >= 80:
                bins = pd.qcut(t, min(n_bins, max(2, len(t) // 80)), duplicates="drop")
                for _, grupo in rr.groupby(bins, observed=True):
                    prof.append({
                        "nota_media": round(float(t[grupo.index].mean()), 2),
                        **{l: round(float((grupo == l).mean()), 6) for l in LETTERS},
                    })

            tri = {"a_discriminacao": None, "b_dificuldade": None, "c_chute": None}
            co_item = None
            if len(itens):
                sub = itens[itens.area == area]
                col_prova = f"CO_PROVA_{area}"
                if col_prova in df.columns:
                    prova = pd.to_numeric(df[col_prova], errors="coerce").mode()
                    if len(prova):
                        sub = sub[pd.to_numeric(sub.co_prova, errors="coerce") == prova.iloc[0]]
                cand = sub[pd.to_numeric(sub.posicao, errors="coerce") == i + 1 + OFFSET[area]]
                if len(cand):
                    row = cand.iloc[0]
                    tri = {"a_discriminacao": float(row.a), "b_dificuldade": float(row.b),
                           "c_chute": float(row.c)}
                    co_item = int(float(row.co_item))

            questao = {
                "ano": ano,
                "area": area,
                "area_nome": AREAS[area],
                "numero_na_prova": i + 1,
                "co_item": co_item,
                "comando": None,
                "texto_base": None,
                "alternativas": {l: None for l in LETTERS},
                "gabarito": gabarito,
                "imagem": {"url_publica": None, "arquivo_local": f"dados/imagens/{ano}/{area}/q{i+1}.png"},
                "tri": tri,
                "total_respondentes": total,
                "proporcao_alternativas": proporcoes,
                "proficiencia": prof,
            }
            with open(out_area / f"{i+1}.json", "w", encoding="utf-8") as f:
                json.dump(questao, f, ensure_ascii=False, indent=2)
        print(f"[{ano}] {area}: {n} questões em {out_area}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, required=True)
    ap.add_argument("--bins", type=int, default=N_BINS)
    args = ap.parse_args()
    gerar_ano(args.ano, args.bins)


if __name__ == "__main__":
    main()
