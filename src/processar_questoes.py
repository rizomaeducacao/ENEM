"""Processa as respostas dos microdados do ENEM e calcula,
para cada questão, a proporção de respondentes por alternativa (A-E).

Uso:
    python src/processar_questoes.py --ano 2023
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

AREAS = {
    "LC": "Linguagens e Códigos",
    "CH": "Ciências Humanas",
    "CN": "Ciências da Natureza",
    "MT": "Matemática",
}

LETTERS = ["A", "B", "C", "D", "E"]


def encontrar_csv_participantes(ano_dir: Path) -> Path:
    candidatos = list(ano_dir.rglob("*.csv")) + list(ano_dir.rglob("*.CSV"))
    for c in candidatos:
        nome = c.name.lower()
        if "participante" in nome or "dado" in nome:
            return c
    if candidatos:
        return candidatos[0]
    raise FileNotFoundError(f"Nenhum CSV encontrado em {ano_dir}")


def carregar_respostas(ano: int, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    ano_dir = data_dir / str(ano)
    csv_path = encontrar_csv_participantes(ano_dir)
    print(f"[{ano}] Lendo {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";", encoding="latin-1", low_memory=False)
    return df


def colunas_respostas(df: pd.DataFrame) -> dict[str, list[str]]:
    grupos = {area: [] for area in AREAS}
    for col in df.columns:
        col_u = col.upper()
        for area in AREAS:
            if col_u.startswith(f"TX_RESPOSTAS_{area}") or col_u.startswith(f"TX_GABARITO_{area}"):
                continue
        for area in AREAS:
            if col_u.startswith(f"TX_RESPOSTAS_{area}"):
                grupos[area].append(col)
    return grupos


def processar_ano(ano: int, data_dir: Path = DATA_DIR, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    df = carregar_respostas(ano, data_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    resultados = []
    grupos = colunas_respostas(df)

    for area, cols in grupos.items():
        if not cols:
            continue
        cols = sorted(cols)
        for i, col in enumerate(cols, start=1):
            serie = df[col].astype(str).str.strip().str.upper()
            total = len(serie)
            if total == 0:
                continue
            linha = {
                "ano": ano,
                "area": area,
                "area_nome": AREAS[area],
                "questao": i,
                "coluna": col,
                "total_respondentes": total,
            }
            for letra in LETTERS:
                linha[f"p_{letra}"] = float((serie == letra).mean())
                linha[f"n_{letra}"] = int((serie == letra).sum())
            linha["p_sem_resposta"] = float((~serie.isin(LETTERS)).mean())
            resultados.append(linha)

    res = pd.DataFrame(resultados)
    out_csv = output_dir / f"proporcoes_alternativas_{ano}.csv"
    res.to_csv(out_csv, index=False, encoding="utf-8")
    print(f"[{ano}] Proporções salvas em {out_csv} ({len(res)} questões)")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, required=True)
    args = ap.parse_args()
    processar_ano(args.ano)


if __name__ == "__main__":
    main()
