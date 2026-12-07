"""Consolida os arquivos ITENS_PROVA_*.csv (parâmetros TRI oficiais do INEP)
de vários anos em uma tabela única: ano, área, posição, item, gabarito, a, b, c.

Uso:
    python src/consolidar_itens.py --dir /caminho/para/itens
"""

import argparse
from pathlib import Path

import pandas as pd

OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

COL_MAP = {
    "CO_POSICAO": "posicao",
    "SG_AREA": "area",
    "CO_ITEM": "co_item",
    "TX_GABARITO": "gabarito",
    "NU_PARAM_A": "a",
    "NU_PARAM_B": "b",
    "NU_PARAM_C": "c",
}


def consolidar(itens_dir: Path, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    frames = []
    for ano_dir in sorted(itens_dir.iterdir()):
        if not (ano_dir.is_dir() and ano_dir.name.isdigit()):
            continue
        ano = int(ano_dir.name)
        csv = ano_dir / f"ITENS_PROVA_{ano}.csv"
        if not csv.exists():
            continue
        df = pd.read_csv(csv, sep=";", encoding="latin-1", dtype=str)
        df["ano"] = ano
        frames.append(df)

    all_itens = pd.concat(frames, ignore_index=True).rename(columns=COL_MAP)
    itens = (
        all_itens.dropna(subset=["co_item"])
        .assign(
            a=pd.to_numeric(all_itens.get("a"), errors="coerce"),
            b=pd.to_numeric(all_itens.get("b"), errors="coerce"),
            c=pd.to_numeric(all_itens.get("c"), errors="coerce"),
        )
        .drop_duplicates(subset=["ano", "area", "co_item"])
        [["ano", "area", "posicao", "co_item", "gabarito", "a", "b", "c"]]
        .sort_values(["ano", "area", "posicao"])
        .reset_index(drop=True)
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "itens_tri_oficial_2009-2025.csv"
    itens.to_csv(out, index=False, encoding="utf-8")
    print(f"{len(itens)} itens únicos salvos em {out}")
    return itens


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", type=Path, required=True)
    args = ap.parse_args()
    consolidar(args.dir)


if __name__ == "__main__":
    main()
