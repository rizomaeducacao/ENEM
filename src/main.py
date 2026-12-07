"""Orquestra o pipeline completo para um ano do ENEM:
download -> proporções por alternativa -> TRI -> gráficos de proficiência.

Uso:
    python src/main.py --ano 2023
    python src/main.py --anos 2009 2015 2020 2023 2025
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from download_microdados import baixar_ano
from processar_questoes import processar_ano
from tri_analysis import analisar_ano
from graficos_proficiencia import gerar_ano


def pipeline_ano(ano: int):
    print(f"\n{'=' * 60}\nANO {ano}\n{'=' * 60}")
    baixar_ano(ano)
    processar_ano(ano)
    analisar_ano(ano)
    gerar_ano(ano)
    print(f"\n[{ano}] Pipeline concluído. Resultados em output/")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int)
    ap.add_argument("--anos", type=int, nargs="+")
    args = ap.parse_args()
    anos = args.anos or ([args.ano] if args.ano else list(range(2009, 2026)))
    for ano in anos:
        pipeline_ano(ano)


if __name__ == "__main__":
    main()
