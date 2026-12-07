"""Baixa os microdados do ENEM do INEP para um ano específico.

Uso:
    python src/download_microdados.py --ano 2023
    python src/download_microdados.py --anos 2009 2010 2023 2025
"""

import argparse
import zipfile
from pathlib import Path

import requests

BASE_URL = "https://download.inep.gov.br/microdados"

MICRODADOS_ENEM = {
    ano: f"{BASE_URL}/microdados_enem{ano}.zip"
    for ano in range(2009, 2026)
}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def baixar_ano(ano: int, data_dir: Path = DATA_DIR) -> Path:
    url = MICRODADOS_ENEM[ano]
    data_dir.mkdir(parents=True, exist_ok=True)
    zip_path = data_dir / f"microdados_enem{ano}.zip"
    if zip_path.exists():
        print(f"[{ano}] Zip já existe: {zip_path}")
    else:
        print(f"[{ano}] Baixando {url} ...")
        resp = requests.get(url, stream=True, timeout=120)
        resp.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                if chunk:
                    f.write(chunk)
        print(f"[{ano}] Download concluído: {zip_path}")

    destino = data_dir / str(ano)
    destino.mkdir(exist_ok=True)
    with zipfile.ZipFile(zip_path, "r") as zf:
        zf.extractall(destino)
    print(f"[{ano}] Extraído em {destino}")
    return destino


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ano", type=int, help="Ano único (ex: 2023)")
    ap.add_argument("--anos", type=int, nargs="+", help="Vários anos")
    args = ap.parse_args()

    anos = args.anos or ([args.ano] if args.ano else list(range(2009, 2026)))
    for ano in anos:
        if ano not in MICRODADOS_ENEM:
            print(f"[{ano}] Ano fora do intervalo 2009-2025, ignorando.")
            continue
        baixar_ano(ano)


if __name__ == "__main__":
    main()
