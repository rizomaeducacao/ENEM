"""Exportação de JSON por item, índices, CSV/GZIP e auditoria.

Não publica ZIPs brutos nem linhas individuais. Amostra pequena, item sem
dados e faixa suprimida são estados explícitos, nunca confundidos com zero.
"""
from __future__ import annotations

import csv
import gzip
import json
import math
import os
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from . import AREAS, CATEGORIES, INEP_PAGE, LETTERS, SCHEMA_VERSION, WIDTHS
from .aggregate import Aggregator, PRESENTED, SCORE_LO, N_SCORES
from .catalog import Catalog

TRI_SOURCE = "https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/enem_procedimentos_de_analise.pdf"


def write_json(path: Path, data, *, pretty: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, allow_nan=False,
                   indent=2 if pretty else None, separators=None if pretty else (",", ":")) + "\n",
        encoding="utf-8",
    )


def get_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def counts_dict(values) -> dict:
    return {key: int(n) for key, n in zip(CATEGORIES, values)}


def fractions(values, denominator: int) -> dict:
    return {l: round(int(values[i]) / denominator, 8) if denominator else None
            for i, l in enumerate(LETTERS)}


def cci(tri: dict, annulled: bool) -> dict | None:
    a, b, c = (tri[k] for k in ("a_discriminacao", "b_dificuldade", "c_chute"))
    if annulled or a is None or b is None or c is None or not a > 0 or not 0 <= c < 1:
        return None
    return {
        "modelo": "logistico_3pl",
        "theta": "(nota_enem-500)/100",
        "formula": "c+(1-c)/(1+exp(-a*(theta-b)))",
        "fonte_metodologica": TRI_SOURCE,
        "natureza": "teorica; não é frequência empírica",
    }


def cci_probability(tri: dict, note: float) -> float:
    a, b, c = (float(tri[k]) for k in ("a_discriminacao", "b_dificuldade", "c_chute"))
    z = max(-700.0, min(700.0, a * ((note - 500.0) / 100.0 - b)))
    return c + (1 - c) / (1 + math.exp(-z))


def profile_series(hist: np.ndarray, min_n: int) -> dict:
    series = {}
    for width in WIDTHS:
        blocks = hist.reshape(N_SCORES // width, width, len(CATEGORIES)).sum(axis=1)
        eligible = np.flatnonzero(blocks[:, PRESENTED].sum(axis=1) >= min_n)
        series[str(width)] = [
            [int(SCORE_LO + i * width), *map(int, blocks[i])]
            for i in eligible
        ]
    return {
        "colunas": ["inicio", *CATEGORIES],
        "faixas": list(WIDTHS),
        "intervalo": "[inicio, inicio+faixa); por exemplo 729 representa [729,730)",
        "denominador": "A+B+C+D+E+em_branco+multipla",
        "alternativas_validas": "A+B+C+D+E",
        "minimo_apresentacoes": min_n,
        "serie": series,
    }


def make_item(item: dict, source_kind: str, aggregator: Aggregator | None, index: int, min_n: int) -> dict:
    output = {**item, "schema_version": SCHEMA_VERSION, "origem": source_kind}
    output["cci"] = cci(item["tri"], item["anulado_ou_abandonado"])
    empty = {
        "total_respondentes": None, "total_validas": None,
        "contagens": None, "proporcao_alternativas": None,
        "proporcao_validas": None, "percentual_acerto": None,
        "respondentes_com_nota": None, "proficiencia": None,
    }
    if aggregator is None:
        return {**output, "status_estatisticas": "sem_resultados", **empty}
    overall = aggregator.total[index]
    n = int(overall[PRESENTED].sum())
    valid = int(overall[:5].sum())
    if n < min_n:
        return {**output, "status_estatisticas": "amostra_insuficiente_ou_sem_resultados", **empty}
    p = fractions(overall, n)
    hist = aggregator.bins[index]
    return {
        **output, "status_estatisticas": "calculadas",
        "total_respondentes": n,
        "total_validas": valid,
        "contagens": counts_dict(overall),
        "proporcao_alternativas": p,
        "proporcao_validas": fractions(overall, valid),
        "percentual_acerto": round(100 * p[item["gabarito"]], 6) if item["gabarito"] in LETTERS else None,
        "respondentes_com_nota": int(hist[:, PRESENTED].sum()),
        "proficiencia": profile_series(hist, min_n),
    }


def _summary_row(item: dict) -> dict:
    return {
        "id": item["id"],
        "co_item": item["co_item"],
        "gabarito": item["gabarito"],
        "anulado_ou_abandonado": item["anulado_ou_abandonado"],
        "habilidade": item["habilidade"],
        "linguas": item["linguas_registradas"],
        "tri": item["tri"],
        "total_respondentes": item["total_respondentes"],
        "percentual_acerto": item["percentual_acerto"],
        "status_estatisticas": item["status_estatisticas"],
        "status_conteudo": item["conteudo"]["status"],
        "n_posicoes": len(item["posicoes"]),
    }


def export_year(root: Path, catalog: Catalog, source: dict,
                aggregator: Aggregator | None = None, min_n: int = 30,
                replace: bool = False) -> dict:
    if min_n < 1:
        raise ValueError("Amostra mínima deve ser positiva")
    # Só a origem diretamente baixada é elegível para a base oficial.
    official = source.get("tipo") == "inep_download_integral"
    if official and min_n < 30:
        raise ValueError("A base pública exige n mínimo de 30")
    root.mkdir(parents=True, exist_ok=True)
    target = root / str(catalog.year)
    if target.exists() and not replace:
        raise FileExistsError(f"Saída já existe: {target}; use --substituir para regenerar esta edição")
    temp = Path(tempfile.mkdtemp(prefix=f".{catalog.year}-", dir=root))
    try:
        qa = aggregator.report() if aggregator is not None else None
        coverage_ok = bool(qa and qa["registros_resultados_lidos"] >= 100_000 and all(
            (qa["areas"][a]["cobertura_mapeamento"] or 0) >= 0.99
            and qa["areas"][a].get("respostas_codigo_desconhecido", 0) == 0
            for a in AREAS))
        status = ("validado_inep" if official and coverage_ok else
                  "requer_revisao" if official else
                  "referencia_provisoria" if aggregator is None else "amostra_nao_oficial")
        index_by_area = {area: [] for area in AREAS}
        stat_items = 0
        fields = [
            "ano", "area", "id", "co_item", "habilidade", "gabarito_original", "anulado",
            "a", "b", "c", "n", "n_validas", "acerto_pct", "status_estatisticas",
        ]
        with (temp / "itens.csv").open("w", encoding="utf-8", newline="") as f, \
             gzip.open(temp / "curvas.csv.gz", "wt", encoding="utf-8", newline="") as g, \
             gzip.open(temp / "posicoes.csv.gz", "wt", encoding="utf-8", newline="") as k:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            curves = csv.writer(g)
            curves.writerow(["ano", "area", "id", "faixa", "inicio", *CATEGORIES])
            placements = csv.writer(k)
            placements.writerow(["ano", "area", "id", "co_item", "co_prova", "posicao_inep",
                                 "cor", "lingua", "adaptado", "versao_digital",
                                 "habilidade", "gabarito_original", "indicador_abandono"])
            for idx, record in enumerate(catalog.items):
                item = make_item(record, source["tipo"], aggregator, idx, min_n)
                area, ident = item["area"], item["id"]
                write_json(temp / area / f"{ident}.json", item)
                index_by_area[area].append(_summary_row(item))
                tri = item["tri"]
                writer.writerow({
                    "ano": item["ano"], "area": area, "id": ident, "co_item": item["co_item"],
                    "habilidade": item["habilidade"], "gabarito_original": item["gabarito_original"],
                    "anulado": item["anulado_ou_abandonado"], "a": tri["a_discriminacao"],
                    "b": tri["b_dificuldade"], "c": tri["c_chute"],
                    "n": item["total_respondentes"], "n_validas": item["total_validas"],
                    "acerto_pct": item["percentual_acerto"], "status_estatisticas": item["status_estatisticas"],
                })
                for pos in item["posicoes"]:
                    placements.writerow([item["ano"], area, ident, item["co_item"],
                        *[pos[n] for n in ("co_prova", "posicao_inep", "cor", "lingua",
                          "adaptado", "versao_digital", "habilidade", "gabarito_original", "indicador_abandono")]])
                if item["proficiencia"] is not None:
                    stat_items += 1
                    for width, series in item["proficiencia"]["serie"].items():
                        curves.writerows([item["ano"], area, ident, width, *row] for row in series)
        for rows in index_by_area.values():
            rows.sort(key=lambda row: (row["co_item"] is None, row["co_item"] or 0, row["id"]))
        manifest = {
            "schema_version": SCHEMA_VERSION,
            "ano": catalog.year,
            "status": status,
            "origem": source,
            "data_processamento_utc": datetime.now(timezone.utc).isoformat(),
            "commit_pipeline": os.environ.get("GITHUB_SHA"),
            "catalogo": catalog.summary(),
            "auditoria_resultados": qa,
            "itens_com_estatisticas_publicadas": stat_items,
            "amostra_minima": min_n,
            "arquivos": ["indice.json", "itens.csv", "curvas.csv.gz", "posicoes.csv.gz"],
            "notas_metodologicas": [
                "CO_ITEM pode ter variantes: gabarito, abandono ou parâmetros diferentes não são misturados.",
                "As letras são agregadas entre apresentações com mesmo código/variante; a equivalência textual ainda deve ser conferida no PDF.",
                "Contagens de respostas A-E, branco e dupla formam o denominador; não apresentado e códigos desconhecidos são separados.",
                "As faixas de proficiência são calculadas sobre a nota oficial da área, que inclui o desempenho no próprio item.",
                "Faixas com poucas observações não são publicadas; faixas mais largas são recalculadas sobre as contagens originais.",
                "Nenhum registro individual é exportado.",
            ],
        }
        write_json(temp / "manifest.json", manifest, pretty=True)
        write_json(temp / "indice.json", {
            "schema_version": SCHEMA_VERSION, "ano": catalog.year,
            "status": status, "areas": index_by_area,
            "n_itens": len(catalog.items),
        })
        if target.exists():
            shutil.rmtree(target)
        temp.rename(target)
        return manifest
    finally:
        if temp.exists():
            shutil.rmtree(temp)


def update_index(root: Path) -> dict:
    years = []
    for directory in sorted(root.iterdir()):
        path = directory / "manifest.json"
        if directory.is_dir() and directory.name.isdigit() and path.is_file():
            data = get_json(path)
            years.append({
                "ano": data["ano"],
                "status": data["status"],
                "n_itens": data["catalogo"]["itens_variantes"],
                "n_itens_com_tri": data["catalogo"]["itens_com_tri_completa"],
                "n_itens_com_estatisticas": data["itens_com_estatisticas_publicadas"],
                "origem_tipo": data["origem"]["tipo"],
                "manifest": f"{data['ano']}/manifest.json",
                "indice": f"{data['ano']}/indice.json",
            })
    out = {"schema_version": SCHEMA_VERSION, "anos": years, "fonte": INEP_PAGE}
    write_json(root / "indice.json", out, pretty=True)
    return out


def validate_year(root: Path, year: int, require_official: bool = False) -> dict:
    """Validação de integridade referencial, contagens e cobertura antes de publicar."""
    directory = root / str(year)
    manifest = get_json(directory / "manifest.json")
    index = get_json(directory / "indice.json")
    if require_official and manifest["status"] != "validado_inep":
        raise ValueError(f"Edição {year} ainda não validada como integral: {manifest['status']}")
    n = 0
    computed = 0
    for area, records in index["areas"].items():
        seen = set()
        for record in records:
            ident = record["id"]
            if ident in seen:
                raise ValueError(f"ID duplicado: {area}/{ident}")
            seen.add(ident)
            item = get_json(directory / area / f"{ident}.json")
            n += 1
            assert (item["ano"], item["area"], item["id"]) == (year, area, ident)
            if item["proficiencia"] is None:
                assert item["total_respondentes"] is None
                assert item["contagens"] is None
                continue
            computed += 1
            total = item["total_respondentes"]
            counts = item["contagens"]
            assert all(isinstance(v, int) and v >= 0 for v in counts.values())
            assert total == sum(counts[k] for k in CATEGORIES[:7])
            assert item["total_validas"] == sum(counts[k] for k in LETTERS)
            assert item["respondentes_com_nota"] <= total
            assert total >= manifest["amostra_minima"]
            for width, rows in item["proficiencia"]["serie"].items():
                last = -10_000
                sums = np.zeros(len(CATEGORIES), dtype=np.int64)
                for row in rows:
                    assert len(row) == len(CATEGORIES) + 1
                    assert all(isinstance(v, int) and v >= 0 for v in row[1:])
                    assert row[0] % int(width) == 0 and row[0] >= last + int(width)
                    last = row[0]
                    assert sum(row[1:8]) >= manifest["amostra_minima"]
                    sums += row[1:]
                assert int(sums[:7].sum()) <= item["respondentes_com_nota"]
                assert all(int(v) <= counts[k] for k, v in zip(CATEGORIES, sums))
    assert n == index["n_itens"] == manifest["catalogo"]["itens_variantes"]
    assert computed == manifest["itens_com_estatisticas_publicadas"]
    return {"ano": year, "itens": n, "itens_com_estatisticas": computed,
            "status": manifest["status"], "integridade": "ok"}
