"""Gráficos de linha: proporção de cada alternativa (A-E) em faixas de
proficiência (theta/nota), estilo AIO. Uma linha por alternativa, gabarito
em destaque.

Uso:
    python src/graficos_proficiencia.py --ano 2023 [--area CH] [--questao 80] [--max-questoes 10]
"""

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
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

N_BINS = 8


def encontrar_csv(ano_dir: Path) -> Path:
    candidatos = list(ano_dir.rglob("*.csv")) + list(ano_dir.rglob("*.CSV"))
    for c in candidatos:
        if "resumo" in c.name.lower() or "microdados" in c.name.lower():
            return c
    if candidatos:
        return candidatos[0]
    raise FileNotFoundError(f"Nenhum CSV em {ano_dir}")


def plotar_questao(ano, area, questao_idx, theta, resp, gab, output_dir):
    mask = theta.notna() & resp.notna()
    t = theta[mask]
    r = resp[mask]
    if len(t) < 80:
        return None

    bins = pd.qcut(t, N_BINS, duplicates="drop")
    centros, proporcoes = [], {letra: [] for letra in LETTERS}
    gabarito = gab.mode().iloc[0] if gab is not None and gab.notna().any() else None

    for _, grupo in r.groupby(bins, observed=True):
        centros.append(float(t[grupo.index].mean()))
        for letra in LETTERS:
            proporcoes[letra].append(float((grupo == letra).mean()))

    fig, ax = plt.subplots(figsize=(9, 5.5))
    for letra in LETTERS:
        eh_gab = letra == gabarito
        ax.plot(centros, proporcoes[letra], "-" if eh_gab else "--",
                color=CORES[letra], linewidth=2.5 if eh_gab else 1.5,
                marker="o", markersize=4,
                label=f"{letra}{' (gabarito)' if eh_gab else ''}")

    ax.set_xlabel("Proficiência (nota média do bin)")
    ax.set_ylabel("Proporção de respondentes")
    ax.set_title(f"ENEM {ano} — {area} Q{questao_idx + 1} — Alternativas por proficiência")
    ax.legend(loc="best", fontsize=8, ncol=2)
    ax.grid(alpha=0.3)
    ax.set_ylim(0, 1)

    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"grafico_{ano}_{area}_Q{questao_idx + 1}.png"
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path


def gerar_ano(ano, area_filtro=None, questao_filtro=None, max_questoes=20,
              data_dir: Path = DATA_DIR, output_dir: Path = OUTPUT_DIR):
    ano_dir = data_dir / str(ano)
    csv_path = encontrar_csv(ano_dir)
    print(f"[{ano}] Lendo {csv_path} ...")
    df = None
    for sep in [";", ","]:
        try:
            d = pd.read_csv(csv_path, sep=sep, encoding="latin-1", low_memory=False)
            if any(c.startswith("TX_RESPOSTAS") for c in d.columns):
                df = d
                break
        except Exception:
            continue

    paths = []
    for area, col_nota in AREAS.items():
        if area_filtro and area != area_filtro:
            continue
        col_resp = f"TX_RESPOSTAS_{area}"
        col_gab = f"TX_GABARITO_{area}"
        if col_resp not in df.columns or col_nota not in df.columns:
            continue
        resp = df[col_resp].astype(str).str.strip().str.upper()
        gab = df[col_gab].astype(str).str.strip().str.upper() if col_gab in df.columns else None
        theta = pd.to_numeric(df[col_nota], errors="coerce")
        n = int(resp.str.len().max())
        for i in range(n):
            if questao_filtro and i + 1 != questao_filtro:
                continue
            if not questao_filtro and i >= max_questoes:
                break
            r = resp.str[i]
            r = r.where(r.str.len() == 1)
            g = gab.str[i] if gab is not None else None
            g = g.where(g.str.len() == 1) if g is not None else None
            path = plotar_questao(ano, area, i, theta, r, g, output_dir)
            if path:
                paths.append(path)
    print(f"[{ano}] {len(paths)} gráficos gerados em {output_dir}")
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, required=True)
    ap.add_argument("--area", choices=list(AREAS), default=None)
    ap.add_argument("--questao", type=int, default=None)
    ap.add_argument("--max-questoes", type=int, default=20)
    args = ap.parse_args()
    gerar_ano(args.ano, args.area, args.questao, args.max_questoes)


if __name__ == "__main__":
    main()
