"""Processa as respostas dos microdados do ENEM e calcula,
para cada questão (cada posição do vetor TX_RESPOSTAS_XX), a proporção
de respondentes por alternativa (A-E).

Uso:
    python src/processar_questoes.py --ano 2023
"""

import argparse
from pathlib import Path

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
        if "participante" in nome or "dado" in nome or "resumo" in nome or "microdados" in nome:
            return c
    if candidatos:
        return candidatos[0]
    raise FileNotFoundError(f"Nenhum CSV encontrado em {ano_dir}")


def carregar_respostas(ano: int, data_dir: Path = DATA_DIR) -> pd.DataFrame:
    ano_dir = data_dir / str(ano)
    csv_path = encontrar_csv_participantes(ano_dir)
    print(f"[{ano}] Lendo {csv_path} ...")
    for sep in [";", ","]:
        try:
            df = pd.read_csv(csv_path, sep=sep, encoding="latin-1", low_memory=False)
            if any(c.startswith("TX_RESPOSTAS") for c in df.columns):
                return df
        except Exception:
            continue
    raise ValueError(f"Não foi possível ler {csv_path}")


def processar_ano(ano: int, data_dir: Path = DATA_DIR, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    df = carregar_respostas(ano, data_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    resultados = []

    for area in AREAS:
        col_resp = f"TX_RESPOSTAS_{area}"
        if col_resp not in df.columns:
            continue
        resp = df[col_resp].astype(str).str.strip().str.upper()
        n_questoes = resp.str.len().max()
        for i in range(int(n_questoes)):
            serie = resp.str[i]
            serie = serie.where(serie.str.len() == 1)
            total = int(serie.notna().sum())
            if total == 0:
                continue
            linha = {
                "ano": ano,
                "area": area,
                "area_nome": AREAS[area],
                "questao": i + 1,
                "total_respondentes": total,
            }
            for letra in LETTERS:
                linha[f"p_{letra}"] = float((serie == letra).sum() / total)
                linha[f"n_{letra}"] = int((serie == letra).sum())
            linha["p_sem_resposta"] = float((~serie.isin(LETTERS)).sum() / total)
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
