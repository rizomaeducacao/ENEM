"""Gera gráficos de linha: proporção de cada alternativa (A-E) em faixas
de proficiência (theta), no estilo dos gráficos da AIO.

Para cada questão, divide os respondentes em bins de proficiência (theta)
e plota a proporção de escolha de cada alternativa por bin — revelando como
alunos de baixa vs. alta proficiência se comportam (curvas que se cruzam,
padrão "distractor" etc.).

Uso:
    python src/graficos_proficiencia.py --ano 2023 [--questao 80] [--area CH]
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
OUTPUT_DIR = Path(__file__).resolve().parent.parent / "output"

AREAS = {
    "LC": "NU_NOTA_LC",
    "CH": "NU_NOTA_CH",
    "CN": "NU_NOTA_CN",
    "MT": "NU_NOTA_MT",
}

LETTERS = ["A", "B", "C", "D", "E"]
CORES = {"A": "#e74c3c", "B": "#2ecc71", "C": "#3498db", "D": "#f39c12", "E": "#9b59b6"}

N_BINS = 10


def encontrar_csv_participantes(ano_dir: Path) -> Path:
    candidatos = list(ano_dir.rglob("*.csv")) + list(ano_dir.rglob("*.CSV"))
    for c in candidatos:
        if "participante" in c.name.lower():
            return c
    if candidatos:
        return candidatos[0]
    raise FileNotFoundError(f"Nenhum CSV em {ano_dir}")


def plotar_questao(ano, area, questao_idx, theta, resp, gab, output_dir):
    mask = theta.notna() & resp.notna()
    t = theta[mask]
    r = resp[mask]
    if len(t) < 200:
        return None

    bins = pd.qcut(t, N_BINS, duplicates="drop")
    centros = []
    proporcoes = {letra: [] for letra in LETTERS}
    gabarito = gab.mode().iloc[0] if gab is not None else None

    for intervalo, grupo in r.groupby(bins):
        centros.append(t[grupo.index].mean())
        total = len(grupo)
        for letra in LETTERS:
            proporcoes[letra].append(float((grupo == letra).mean()))

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for letra in LETTERS:
        estilo = "-" if letra == gabarito else "--"
        grossura = 2.5 if letra == gabarito else 1.5
        ax.plot(centros, proporcoes[letra], estilo, color=CORES[letra],
                linewidth=grossura, marker="o", markersize=4,
                label=f"Alternativa {letra}{' (gabarito)' if letra == gabarito else ''}")

    ax.set_xlabel("Proficiência (theta / nota) — média do bin")
    ax.set_ylabel("Proporção de respondentes")
    ax.set_title(f"ENEM {ano} — {area} Q{questao_idx + 1} — Alternativas por proficiência")
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_ylim(0, 1)

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"grafico_{ano}_{area}_Q{questao_idx + 1}.png"
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def gerar_ano(ano: int, area_filtro: str | None = None, questao_filtro: int | None = None,
              data_dir: Path = DATA_DIR, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    ano_dir = data_dir / str(ano)
    csv_path = encontrar_csv_participantes(ano_dir)
    print(f"[{ano}] Lendo {csv_path} ...")
    df = pd.read_csv(csv_path, sep=";", encoding="latin-1", low_memory=False)

    paths = []
    for area, col_nota in AREAS.items():
        if area_filtro and area != area_filtro:
            continue
        col_resp = f"TX_RESPOSTAS_{area}"
        col_gab = f"TX_GABARITO_{area}"
        if col_resp not in df.columns or col_nota not in df.columns:
            continue
        resp = df[col_resp].astype(str)
        gab = df[col_gab].astype(str) if col_gab in df.columns else None
        theta = pd.to_numeric(df[col_nota], errors="coerce")
        n = min(len(resp.iloc[0]), 90) if len(resp) else 0
        for i in range(n):
            if questao_filtro and i + 1 != questao_filtro:
                continue
            r = resp.str[i].str.strip().str.upper()
            g = gab.str[i].str.strip().str.upper() if gab is not None else None
            path = plotar_questao(ano, area, i, theta, r, g, output_dir)
            if path:
                paths.append(path)
                print(f"  -> {path.name}")
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, required=True)
    ap.add_argument("--area", choices=list(AREAS), default=None)
    ap.add_argument("--questao", type=int, default=None, help="Número da questão (1-based)")
    args = ap.parse_args()
    gerar_ano(args.ano, args.area, args.questao)


if __name__ == "__main__":
    main()
