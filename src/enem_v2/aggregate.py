"""Contagens empíricas em lotes: item real x ponto de proficiência x resposta.

Memória independente do número de inscritos. O CSV é lido uma única vez,
com projeção apenas das colunas de prova. Não cria tabela com uma linha por
candidato/questão e não armazena respostas individuais.
"""
from __future__ import annotations

import logging
from collections import Counter
from typing import Iterable

import numpy as np
import pandas as pd

from . import AREAS, CATEGORIES
from .catalog import Catalog, integer
from .source import CSVInput, RESULT_COLUMNS, OPTIONAL_RESULT_COLUMNS

log = logging.getLogger(__name__)
SCORE_LO = -100
SCORE_HI = 2000  # limite técnico amplo, fora dele é sinalizado; não é teto oficial
N_SCORES = SCORE_HI - SCORE_LO
N_CAT = len(CATEGORIES)
PRESENTED = slice(0, 7)  # A-E, branco, dupla; 9 não apresentado; outros à parte
ENCODING = np.full(256, CATEGORIES.index("outra"), dtype=np.uint8)
for index, ch in enumerate("ABCDE.*9"):
    ENCODING[ord(ch)] = index
    ENCODING[ord(ch.lower())] = index


def read_batches(src: CSVInput, chunk_size: int) -> Iterable[pd.DataFrame]:
    sep, cols = src.header()
    required = RESULT_COLUMNS - cols.keys()
    if required:
        raise ValueError(f"Campos faltantes em resultados: {sorted(required)}")
    selected = sorted(RESULT_COLUMNS | (OPTIONAL_RESULT_COLUMNS & cols.keys()))
    rename = {cols[k]: k for k in selected}
    with src.opener() as stream:
        reader = pd.read_csv(
            stream, sep=sep, encoding=src.results_encoding(), dtype=str, usecols=list(rename),
            keep_default_na=False, na_filter=False, chunksize=chunk_size,
            on_bad_lines="error",
        )
        for batch in reader:
            # O BOM em UTF-8 pode surgir como caracteres Latin-1 no primeiro campo.
            yield batch.rename(columns=rename)


def note_numbers(notes: pd.Series) -> np.ndarray:
    numeric = pd.to_numeric(notes.str.strip().str.replace(",", ".", regex=False), errors="coerce")
    return numeric.to_numpy(dtype=np.float64, na_value=np.nan)


class Aggregator:
    def __init__(self, catalog: Catalog):
        self.catalog = catalog
        n = len(catalog.items)
        self.total = np.zeros((n, N_CAT), dtype=np.int64)
        self.bins = np.zeros((n, N_SCORES, N_CAT), dtype=np.int64)
        self.qa = {area: Counter() for area in AREAS}
        self.rows_read = 0

    def add(self, batch: pd.DataFrame):
        self.rows_read += len(batch)
        if "NU_ANO" in batch:
            years = set(batch["NU_ANO"].unique()) - {"", str(self.catalog.year), f"{self.catalog.year}.0"}
            if years:
                raise ValueError("Ano de resultados diferente do ano do catálogo")
        for area in AREAS:
            q = self.qa[area]
            presence = batch[f"TP_PRESENCA_{area}"].str.strip()
            arrived = presence.isin(("1", "1.0"))
            q["presentes"] += int(arrived.sum())
            q["ausentes"] += int(presence.isin(("0", "0.0")).sum())
            q["eliminados"] += int(presence.isin(("2", "2.0")).sum())
            q["presenca_desconhecida"] += int(len(batch) - arrived.sum()
                - presence.isin(("0", "0.0", "2", "2.0")).sum())
            f = pd.DataFrame({
                "prova": batch.loc[arrived, f"CO_PROVA_{area}"].str.strip(),
                "gab": batch.loc[arrived, f"TX_GABARITO_{area}"].str.strip().str.upper(),
                "resposta": batch.loc[arrived, f"TX_RESPOSTAS_{area}"].str.strip(),
                "nota": batch.loc[arrived, f"NU_NOTA_{area}"],
            })
            f["lingua"] = (batch.loc[arrived, "TP_LINGUA"].str.strip()
                           if area == "LC" and "TP_LINGUA" in batch else "")
            length_ok = f["resposta"].str.len() == 45
            q["resposta_tamanho_invalido"] += int((~length_ok).sum())
            f = f.loc[length_ok]
            for (raw_code, raw_lang, raw_key), group in f.groupby(
                    ["prova", "lingua", "gab"], sort=False, dropna=False):
                code = integer(raw_code)
                lang = integer(raw_lang) if area == "LC" else None
                match = self.catalog.match(area, code, lang, raw_key)
                count = len(group)
                q[f"registros_{match.status}"] += count
                if match.indices is None:
                    continue
                selected = [(pos, idx) for pos, idx in enumerate(match.indices) if idx >= 0]
                q["slots_mapeados"] += count * len(selected)
                q["slots_ambiguos"] += count * (45 - len(selected))
                if not selected:
                    continue
                raw = "".join(group["resposta"].tolist()).encode("ascii", errors="replace")
                answers = ENCODING[np.frombuffer(raw, dtype=np.uint8).reshape(count, 45)]
                notes = note_numbers(group["nota"])
                finite = np.isfinite(notes)
                valid = finite & (notes >= SCORE_LO) & (notes < SCORE_HI)
                q["notas_ausentes_ou_invalidas"] += int((~finite).sum())
                q["notas_fora_intervalo_tecnico"] += int((finite & ~valid).sum())
                b = np.floor(notes[valid]).astype(np.int64) - SCORE_LO
                unique, inv = np.unique(b, return_inverse=True)
                offsets = inv * N_CAT
                for pos, idx in selected:
                    v = answers[:, pos]
                    general = np.bincount(v, minlength=N_CAT)
                    self.total[idx] += general
                    if len(unique):
                        hist = np.bincount(offsets + v[valid], minlength=len(unique) * N_CAT)
                        self.bins[idx, unique, :] += hist.reshape(len(unique), N_CAT)
                    q["itens_nao_apresentados"] += int(general[7])
                    q["respostas_codigo_desconhecido"] += int(general[8])
                    q["apresentacoes_contadas"] += int(general[PRESENTED].sum())

    def run(self, source: CSVInput, chunk_size: int = 80_000):
        if chunk_size < 100:
            raise ValueError("Lote muito pequeno")
        for number, batch in enumerate(read_batches(source, chunk_size), start=1):
            self.add(batch)
            if number == 1 or number % 5 == 0:
                log.info("Resultados lidos: %s linhas (lote %d)", f"{self.rows_read:,}", number)
        if self.rows_read == 0:
            raise ValueError("Nenhum registro de resultados")
        log.info("Leitura concluída: %s linhas", f"{self.rows_read:,}")

    def report(self) -> dict:
        areas = {}
        for area, counter in self.qa.items():
            counts = dict(counter)
            expected = counts.get("presentes", 0) * 45
            mapped = counts.get("slots_mapeados", 0)
            counts["slots_esperados"] = expected
            counts["cobertura_mapeamento"] = mapped / expected if expected else None
            areas[area] = counts
        return {
            "registros_resultados_lidos": self.rows_read,
            "areas": areas,
            "mapeamento": "CO_PROVA + área + língua + posições ITENS_PROVA + gabarito conferido",
            "nota": "NU_NOTA da própria área",
            "limites_tecnicos_nota": [SCORE_LO, SCORE_HI],
        }
