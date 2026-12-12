#!/usr/bin/env python3
"""Copia somente edições integralmente validadas de artefatos para a branch de dados."""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from enem_v2.publish import get_json, update_index, validate_year


def merge(artifacts: Path, destination: Path) -> list[int]:
    destination.mkdir(parents=True, exist_ok=True)
    published = []
    for manifest_path in sorted(artifacts.rglob("manifest.json")):
        md = get_json(manifest_path)
        if md.get("status") != "validado_inep":
            print(f"Não promover {md.get('ano')}: {md.get('status')}")
            continue
        year = md["ano"]
        if not isinstance(year, int) or not 2009 <= year <= 2025:
            raise ValueError("Ano inesperado no artefato")
        source = manifest_path.parent
        validate_year(source.parent, year, require_official=True)
        if year in published:
            raise ValueError(f"Mais de um artefato validado para {year}")
        # Somente os arquivos da estrutura conhecida de dados agregados.
        for f in source.rglob("*"):
            if f.is_symlink():
                raise ValueError("Link simbólico não permitido")
            if f.is_file() and f.suffix not in {".json", ".csv", ".gz"}:
                raise ValueError(f"Tipo de arquivo inesperado: {f.name}")
        target = destination / str(year)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(source, target)
        validate_year(destination, year, require_official=True)
        published.append(year)
    if not published:
        raise RuntimeError("Nenhuma edição validada pôde ser promovida. Ver relatórios dos jobs.")
    update_index(destination)
    return published


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--artefatos",type=Path,required=True)
    parser.add_argument("--destino",type=Path,required=True)
    args=parser.parse_args()
    print("Edições validadas e preservadas:",merge(args.artefatos,args.destino))
