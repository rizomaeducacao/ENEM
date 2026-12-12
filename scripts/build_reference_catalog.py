#!/usr/bin/env python3
"""Gera catálogo compacto de referência a partir de cópias públicas de ITENS_PROVA.

Este material NÃO tem respostas de candidatos, e NÃO recebe selo de download
integral do INEP. Os hashes permitem conferir cada cópia com a fonte oficial.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
from pathlib import Path

from enem_v2.catalog import read_catalog
from enem_v2.publish import write_json
from enem_v2.source import file_input, sha256_file

FIELDS = ["area", "id", "co_item", "gabarito", "gabarito_original",
          "anulado_ou_abandonado", "habilidade", "habilidades_registradas",
          "linguas_registradas", "a", "b", "c", "b_em_pontos_enem",
          "n_posicoes", "posicoes"]
POS_FIELDS = ["co_prova", "posicao_inep", "lingua", "versao_digital"]
SOURCE_TEMPLATE = (
    "https://github.com/HenriqueLindemann/analise-enem/blob/main/"
    "src/tri_enem/data/itens/{ano}/ITENS_PROVA_{ano}.csv"
)


def build(root: Path, output: Path, source_template: str):
    output.mkdir(parents=True, exist_ok=True)
    years = []
    csv_fields = ["ano", *FIELDS[:-1], "origem"]
    with (output / "catalogo.csv").open("w", encoding="utf-8", newline="") as stream:
        wr = csv.writer(stream)
        wr.writerow(csv_fields)
        for path in sorted(root.glob("ITENS_PROVA_*.csv")):
            y = int(path.stem.rsplit("_", 1)[1])
            cat = read_catalog(file_input(path), y)
            data = path.read_bytes()
            blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
            source = {
                "tipo": "espelho_publico_nao_verificado",
                "url": source_template.format(ano=y),
                "git_blob_sha": blob,
                "sha256": sha256_file(path),
                "fonte_primaria": "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem",
            }
            records = []
            for item in cat.items:
                tri = item["tri"]
                item_record = {
                    **item,
                    "a": tri["a_discriminacao"], "b": tri["b_dificuldade"],
                    "c": tri["c_chute"], "b_em_pontos_enem": tri["b_em_pontos_enem"],
                    "n_posicoes": len(item["posicoes"]),
                    "posicoes": [[pos[k] for k in POS_FIELDS] for pos in item["posicoes"]],
                }
                records.append([item_record[k] for k in FIELDS])
                values = [item_record[k] for k in FIELDS[:-1]]
                wr.writerow([y, *["|".join(map(str,v)) if isinstance(v,list) else v for v in values], source["tipo"]])
            summary = cat.summary()
            write_json(output / f"{y}.json", {
                "schema_version": "2.0.0",
                "ano": y, "status": "referencia_provisoria", "origem": source,
                "catalogo": summary, "colunas": FIELDS, "colunas_posicoes": POS_FIELDS,
                "itens": records,
            })
            years.append({
                "ano": y, "status": "referencia_provisoria",
                "n_itens": summary["itens_variantes"],
                "n_itens_com_codigo": summary["itens_com_codigo_distinto_area"],
                "n_itens_com_tri": summary["itens_com_tri_completa"],
                "n_posicoes": summary["linhas_itens"],
                "n_itens_com_estatisticas": 0,
                "por_area": summary["por_area"],
                "origem": source,
                "arquivo": f"{y}.json",
            })
    out = {
        "schema_version": "2.0.0", "status": "referencia_provisoria",
        "alerta": "Catálogo de espelho público, ainda não conferido contra o ZIP oficial. Não contém estatísticas de resposta.",
        "anos": years,
        "totais": {k: sum(x[k] for x in years) for k in
            ("n_itens", "n_itens_com_codigo", "n_itens_com_tri", "n_posicoes")},
    }
    write_json(output / "indice.json", out, pretty=True)
    print(out["totais"])


if __name__ == "__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--itens-dir",type=Path,required=True)
    p.add_argument("--saida",type=Path,default=Path("dados/v2-referencia"))
    p.add_argument("--url-template",default=SOURCE_TEMPLATE)
    a=p.parse_args()
    build(a.itens_dir,a.saida,a.url_template)
