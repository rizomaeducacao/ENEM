"""Estima parâmetros TRI (modelo 3PL) para cada questão do ENEM.

Modelo 3PL: P(theta) = c + (1 - c) / (1 + exp(-a * (theta - b)))
  - a = discriminação
  - b = dificuldade
  - c = acerto casual (chute/guessing)

Usa as notas de proficiência (NU_NOTA_*) já calculadas pelo INEP nos microdados
como proxy de theta, e ajusta o 3PL por máxima verossimilhança (scipy).

Uso:
    python src/tri_analysis.py --ano 2023
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

AREAS = {
    "LC": "NU_NOTA_LC",
    "CH": "NU_NOTA_CH",
    "CN": "NU_NOTA_CN",
    "MT": "NU_NOTA_MT",
}

LETTERS = ["A", "B", "C", "D", "E"]


def encontrar_csv_participantes(ano_dir: Path) -> Path:
    candidatos = list(ano_dir.rglob("*.csv")) + list(ano_dir.rglob("*.CSV"))
    for c in candidatos:
        if "participante" in c.name.lower():
            return c
    if candidatos:
        return candidatos[0]
    raise FileNotFoundError(f"Nenhum CSV em {ano_dir}")


def log_verossimilhanca_3pl(params, theta, y):
    a, b, c = params
    a = np.clip(a, 0.01, 5.0)
    c = np.clip(c, 0.0, 0.9)
    p = c + (1 - c) / (1 + np.exp(-a * (theta - b)))
    p = np.clip(p, 1e-10, 1 - 1e-10)
    return -np.sum(y * np.log(p) + (1 - y) * np.log(1 - p))


def ajustar_3pl(theta, respostas_binarias):
    mask = ~np.isnan(theta) & respostas_binarias.notna()
    t = theta[mask].to_numpy()
    y = respostas_binarias[mask].to_numpy()
    if len(t) < 100:
        return None
    melhor = None
    for chute in [(1.0, 0.0, 0.2), (1.5, 0.5, 0.1), (0.8, -0.5, 0.25)]:
        res = minimize(
            log_verossimilhanca_3pl,
            x0=chute,
            args=(t, y),
            method="L-BFGS-B",
            bounds=[(0.01, 5.0), (-4.0, 4.0), (0.0, 0.9)],
        )
        if melhor is None or res.fun < melhor.fun:
            melhor = res
    a, b, c = melhor.x
    return {"a_discriminacao": float(a), "b_dificuldade": float(b), "c_chute": float(c)}


def analisar_ano(ano: int, data_dir: Path = DATA_DIR, output_dir: Path = OUTPUT_DIR) -> pd.DataFrame:
    ano_dir = data_dir / str(ano)
    csv_path = encontrar_csv_participantes(ano_dir)
    print(f"[{ano}] Lendo {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";", encoding="latin-1", low_memory=False)
    output_dir.mkdir(parents=True, exist_ok=True)

    resultados = []
    for area, col_nota in AREAS.items():
        col_resp = f"TX_RESPOSTAS_{area}"
        col_gab = f"TX_GABARITO_{area}"
        if col_resp not in df.columns or col_gab not in df.columns or col_nota not in df.columns:
            continue
        resp = df[col_resp].astype(str)
        gab = df[col_gab].astype(str)
        theta = pd.to_numeric(df[col_nota], errors="coerce")
        n_questoes = min(len(resp.iloc[0]), len(gab.iloc[0])) if len(resp) else 0
        for i in range(n_questoes):
            r = resp.str[i].str.strip().str.upper()
            g = gab.str[i].str.strip().str.upper()
            y = (r == g).astype(float)
            params = ajustar_3pl(theta, y)
            if params is None:
                continue
            resultados.append({
                "ano": ano,
                "area": area,
                "questao": i + 1,
                "gabarito": g.mode().iloc[0] if len(g) else None,
                **params,
            })

    res = pd.DataFrame(resultados)
    out_csv = output_dir / f"tri_parametros_{ano}.csv"
    res.to_csv(out_csv, index=False, encoding="utf-8")
    print(f"[{ano}] Parâmetros TRI salvos em {out_csv} ({len(res)} questões)")
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, required=True)
    args = ap.parse_args()
    analisar_ano(args.ano)


if __name__ == "__main__":
    main()
