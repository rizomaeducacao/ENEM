"""CLI: execução reproduzível sem serviço pago nem credenciais do INEP."""
from __future__ import annotations

import argparse
import json
import logging
import tempfile
from pathlib import Path

from . import MIN_N
from .aggregate import Aggregator
from .catalog import read_catalog
from .publish import export_year, update_index, validate_year
from .source import archive_inputs, download_official, item_input_from_path, result_input_from_path, sha256_file

log = logging.getLogger("enem_v2")


def extract(args):
    if bool(args.itens) != bool(args.resultados):
        raise ValueError("--itens e --resultados devem ser informados juntos")
    if args.zip and args.itens:
        raise ValueError("Escolha --zip ou os dois CSVs, não ambos")
    if args.itens:
        items = item_input_from_path(args.itens)
        results = result_input_from_path(args.resultados)
        source = {"tipo": "arquivos_locais_nao_verificados",
                  "sha256_itens": sha256_file(args.itens),
                  "sha256_resultados": sha256_file(args.resultados)}
        return process(args, items, results, source)
    with tempfile.TemporaryDirectory(prefix=f"enem-{args.ano}-", dir=args.temporario) as tmp:
        if args.zip:
            archive = args.zip
            source = {"tipo": "zip_local_nao_verificado",
                      "arquivo": archive.name, "sha256_zip": sha256_file(archive),
                      "bytes_zip": archive.stat().st_size}
        else:
            archive, source = download_official(args.ano, Path(tmp))
        with archive_inputs(archive, args.ano) as (items, results):
            return process(args, items, results, source)


def process(args, items, results, source):
    source = {**source, "itens": items.provenance(), "resultados": results.provenance()}
    cat = read_catalog(items, args.ano)
    log.info("Catálogo: %d itens/variantes, %d códigos área/prova", len(cat.items), len(cat.proof_codes))
    agg = Aggregator(cat)
    agg.run(results, args.lote)
    manifest = export_year(args.saida, cat, source, agg, args.min_n, args.substituir)
    update_index(args.saida)
    validation = validate_year(args.saida, args.ano)
    log.info("Status: %s; itens com estatísticas: %d", manifest["status"], manifest["itens_com_estatisticas_publicadas"])
    log.info("Cobertura por área: %s", {
        k: v["cobertura_mapeamento"] for k, v in manifest["auditoria_resultados"]["areas"].items()})
    return validation


def catalog_only(args):
    items = item_input_from_path(args.itens)
    cat = read_catalog(items, args.ano)
    source = {
        "tipo": "catalogo_local_ou_espelho_nao_verificado",
        "itens": items.provenance(),
        "sha256_itens": sha256_file(args.itens),
        "url_espelho": args.origem,
    }
    manifest = export_year(args.saida, cat, source, None, MIN_N, args.substituir)
    update_index(args.saida)
    validate_year(args.saida, args.ano)
    return manifest


def main():
    p = argparse.ArgumentParser(prog="python -m enem_v2",
        description="Estatísticas por item real do ENEM, com validação de gabaritos e fonte.")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("extrair", help="Baixar edição oficial ou processar arquivos locais em lotes")
    a.add_argument("--ano", required=True, type=int, choices=range(2009, 2026), metavar="2009..2025")
    a.add_argument("--saida", type=Path, default=Path("output/v2"))
    a.add_argument("--zip", type=Path)
    a.add_argument("--itens", type=Path)
    a.add_argument("--resultados", type=Path)
    a.add_argument("--lote", type=int, default=80_000)
    a.add_argument("--min-n", type=int, default=MIN_N)
    a.add_argument("--temporario", type=Path, default=None)
    a.add_argument("--substituir", action="store_true")
    a.set_defaults(func=extract)
    c = sub.add_parser("catalogo", help="Importar exclusivamente a tabela de metadados/parametrização")
    c.add_argument("--ano", type=int, required=True, choices=range(2009, 2026), metavar="2009..2025")
    c.add_argument("--itens", type=Path, required=True)
    c.add_argument("--saida", type=Path, default=Path("output/referencia"))
    c.add_argument("--origem", help="URL pública da cópia de referência")
    c.add_argument("--substituir", action="store_true")
    c.set_defaults(func=catalog_only)
    v = sub.add_parser("validar", help="Verificar índice, contagens, faixas e proveniência")
    v.add_argument("--ano", type=int, required=True)
    v.add_argument("--saida", type=Path, default=Path("output/v2"))
    v.add_argument("--exigir-inep", action="store_true")
    v.set_defaults(func=lambda args: validate_year(args.saida, args.ano, args.exigir_inep))
    i = sub.add_parser("indice", help="Regenerar índice de edições já exportadas")
    i.add_argument("--saida", type=Path, default=Path("output/v2"))
    i.set_defaults(func=lambda args: update_index(args.saida))
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    print(json.dumps(args.func(args), ensure_ascii=False, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
