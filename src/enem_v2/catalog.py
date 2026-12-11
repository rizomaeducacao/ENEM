"""Relação entre caderno, posição, língua, gabarito e código oficial CO_ITEM.

Não se presume ordem fixa entre áreas ou entre anos. Não se usa a moda de
gabaritos de cadernos diferentes. Roster e gabarito do próprio registro são
conferidos antes de atribuir o caractere de resposta a um item.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from functools import lru_cache

from . import AREAS, AREA_NAMES, INEP_PROOFS, LETTERS
from .source import CSVInput, ITEM_COLUMNS, normalize_header


def integer(value: str | None) -> int | None:
    s = "" if value is None else str(value).strip()
    if not s:
        return None
    try:
        d = Decimal(s.replace(",", "."))
        return int(d) if d.is_finite() and d == d.to_integral_value() else None
    except (InvalidOperation, OverflowError, ValueError):
        return None


def real(value: str | None) -> float | None:
    try:
        f = float(str(value).strip().replace(",", "."))
        return f if math.isfinite(f) else None
    except (TypeError, ValueError):
        return None


def flag(value: str | None) -> bool | None:
    v = integer(value)
    return bool(v) if v in (0, 1) else None


@dataclass(frozen=True)
class Row:
    area: str
    prova: int
    pos: int
    co_item: int | None
    gabarito: str
    habilidade: int | None
    abandonado: bool | None
    motivo: str | None
    a: float | None
    b: float | None
    c: float | None
    cor: str | None
    lingua: int | None
    adaptado: bool | None
    digital: int | None

    @property
    def annulled(self) -> bool:
        return self.abandonado is True or self.gabarito not in LETTERS

    @property
    def base_id(self) -> str:
        if self.co_item is not None:
            return str(self.co_item)
        # Sem código oficial: não unir itens de cadernos distintos por hipótese.
        return f"sem-codigo-{self.prova}-{self.pos}-{self.lingua if self.lingua is not None else 'x'}-{self.digital if self.digital is not None else 'x'}"

    @property
    def signature(self) -> tuple:
        return self.gabarito, self.annulled, self.a, self.b, self.c

    def position(self) -> dict:
        return {
            "co_prova": self.prova,
            "posicao_inep": self.pos,
            "cor": self.cor,
            "lingua": self.lingua,
            "adaptado": self.adaptado,
            "versao_digital": self.digital,
            "habilidade": self.habilidade,
            "gabarito_original": self.gabarito or None,
            "indicador_abandono": self.abandonado,
        }


@dataclass(frozen=True)
class Layout:
    """45 posições do vetor; cada slot pode ter candidatos ambíguos."""
    slots: tuple[tuple[tuple[int, Row], ...], ...]
    positions: tuple[int, ...]
    digital: int | None


@dataclass(frozen=True)
class Match:
    indices: tuple[int, ...] | None  # -1: slot ambíguo, não contabilizar
    status: str


def selected_key(raw: str, area: str, language: int | None) -> str | None:
    s = str(raw).strip().upper()
    if len(s) == 45:
        return s
    # Dicionário do INEP: cinco de inglês, cinco de espanhol, 40 comuns.
    if area == "LC" and len(s) == 50:
        if language == 0:
            return s[:5] + s[10:]
        if language == 1:
            return s[5:]
    return None


def key_matches(row: Row, char: str) -> bool:
    if row.gabarito == char:
        return True
    # Uma questão excluída da TRI pode manter a letra original no vetor do
    # candidato enquanto ITENS_PROVA informa X (ou o inverso). As demais
    # posições precisam coincidir; a letra de um item ativo nunca é wildcard.
    return row.annulled and (
        char in ("X", "*", ".") or (row.gabarito not in LETTERS and char in LETTERS)
    )


class Catalog:
    def __init__(self, year: int, rows: list[Row]):
        self.year = year
        self.rows = list(dict.fromkeys(rows))
        groups: dict[tuple, list[Row]] = defaultdict(list)
        signatures: dict[tuple[str, str], set] = defaultdict(set)
        for r in self.rows:
            signatures[(r.area, r.base_id)].add(r.signature)
            groups[(r.area, r.base_id, r.signature)].append(r)
        self.items: list[dict] = []
        self.row_index: dict[Row, int] = {}
        for (area, base_id, sig), records in sorted(groups.items(), key=lambda kv: str(kv[0])):
            first = records[0]
            if len(signatures[(area, base_id)]) > 1:
                suffix = hashlib.sha256(json.dumps(sig, separators=(",", ":")).encode()).hexdigest()[:10]
                item_id = f"{base_id}-{first.gabarito if first.gabarito in LETTERS else 'X'}-{suffix}"
            else:
                item_id = base_id
            abilities = sorted({r.habilidade for r in records if r.habilidade is not None})
            langs = sorted({r.lingua for r in records if r.lingua is not None})
            reasons = sorted({r.motivo for r in records if r.motivo})
            positions = sorted((r.position() for r in records), key=lambda p: (
                p["co_prova"], p["posicao_inep"],
                -1 if p["lingua"] is None else p["lingua"],
                -1 if p["versao_digital"] is None else p["versao_digital"]))
            item = {
                "ano": year,
                "area": area,
                "area_nome": AREA_NAMES[area],
                "id": item_id,
                "co_item": first.co_item,
                "codigo_oficial_presente": first.co_item is not None,
                "gabarito": first.gabarito if first.gabarito in LETTERS and not first.annulled else None,
                "gabarito_original": first.gabarito or None,
                "anulado_ou_abandonado": first.annulled,
                "motivos_abandono": reasons,
                "habilidade": abilities[0] if len(abilities) == 1 else None,
                "habilidades_registradas": abilities,
                "linguas_registradas": langs,
                "tri": {
                    "a_discriminacao": first.a,
                    "b_dificuldade": first.b,
                    "c_chute": first.c,
                    "escala_parametros": "theta_0_1",
                    "b_em_pontos_enem": round(first.b * 100 + 500, 6) if first.b is not None else None,
                },
                "posicoes": positions,
                "variantes_mesmo_codigo": len(signatures[(area, base_id)]),
                "conteudo": {
                    "status": "pendente_vinculacao_pdf",
                    "pagina_oficial": f"{INEP_PROOFS}/{year}",
                    "texto_base": None,
                    "comando": None,
                    "alternativas": {l: None for l in LETTERS},
                    "imagens": [],
                    "referencia_pdf": None,
                },
            }
            idx = len(self.items)
            self.items.append(item)
            for r in records:
                self.row_index[r] = idx
        self.layouts: dict[tuple[str, int, int | None], list[Layout]] = defaultdict(list)
        self.layout_issues: list[dict] = []
        self.proof_codes = {(r.area, r.prova) for r in self.rows}
        self._make_layouts()

    def _make_layouts(self):
        grouped: dict[tuple, list[Row]] = defaultdict(list)
        for row in self.rows:
            grouped[(row.area, row.prova)].append(row)
        for (area, code), rows in sorted(grouped.items()):
            versions = sorted({r.digital for r in rows if r.digital is not None}) or [None]
            for version in versions:
                vr = [r for r in rows if r.digital is None or r.digital == version]
                languages = sorted({r.lingua for r in vr if r.lingua is not None}) if area == "LC" else []
                for lang in (languages or [None]):
                    lr = [r for r in vr if area != "LC" or r.lingua is None or r.lingua == lang]
                    by_pos: dict[int, list[tuple[int, Row]]] = defaultdict(list)
                    for r in lr:
                        by_pos[r.pos].append((self.row_index[r], r))
                    positions = tuple(sorted(by_pos))
                    proper = (
                        len(positions) == 45 and
                        positions[-1] - positions[0] <= (49 if area == "LC" and lang is not None else 44)
                    )
                    if not proper:
                        self.layout_issues.append({
                            "area": area, "co_prova": code, "lingua": lang,
                            "versao_digital": version, "problema": "quantidade_ou_posicoes_invalidas",
                            "n_posicoes": len(positions),
                        })
                        continue
                    slots = tuple(tuple(by_pos[p]) for p in positions)
                    ambiguities = sum(len({idx for idx, _ in slot}) > 1 for slot in slots)
                    if ambiguities:
                        self.layout_issues.append({
                            "area": area, "co_prova": code, "lingua": lang,
                            "versao_digital": version, "problema": "posicoes_com_multiplos_itens",
                            "n_posicoes": ambiguities,
                        })
                    self.layouts[(area, code, lang)].append(Layout(slots, positions, version))

    @lru_cache(maxsize=8192)
    def match(self, area: str, code: int | None, language: int | None, key: str) -> Match:
        if code is None or (area, code) not in self.proof_codes:
            return Match(None, "prova_sem_catalogo")
        # Em 2009 e nos demais casos sem língua estrangeira, existe layout None.
        lookup_lang = language if area == "LC" else None
        layouts = self.layouts.get((area, code, lookup_lang))
        if not layouts and area == "LC":
            layouts = self.layouts.get((area, code, None))
        if not layouts:
            return Match(None, "lingua_ou_layout_incompativel")
        g = selected_key(key, area, language)
        if g is None:
            return Match(None, "gabarito_tamanho_invalido")
        compatible: list[list[set[int]]] = []
        for layout in layouts:
            candidates = [
                {idx for idx, r in slot if key_matches(r, g[i])}
                for i, slot in enumerate(layout.slots)
            ]
            # Não usar gabarito aproximado: toda posição precisa ser compatível.
            if all(candidates):
                compatible.append(candidates)
        if not compatible:
            return Match(None, "gabarito_incompativel")
        indices = []
        for i in range(45):
            possible = set().union(*(x[i] for x in compatible))
            indices.append(next(iter(possible)) if len(possible) == 1 else -1)
        # O mesmo código de item não pode ser contado duas vezes no mesmo vetor.
        duplicated = {idx for idx, count in Counter(x for x in indices if x >= 0).items() if count > 1}
        indices = [-1 if i in duplicated else i for i in indices]
        return Match(tuple(indices), "parcial" if -1 in indices else "ok")

    def summary(self) -> dict:
        return {
            "linhas_itens": len(self.rows),
            "itens_variantes": len(self.items),
            "itens_com_codigo_distinto_area": len({(r.area, r.co_item) for r in self.rows if r.co_item is not None}),
            "itens_sem_codigo": sum(i["co_item"] is None for i in self.items),
            "itens_com_tri_completa": sum(all(i["tri"][k] is not None for k in (
                "a_discriminacao", "b_dificuldade", "c_chute")) for i in self.items),
            "por_area": dict(Counter(i["area"] for i in self.items)),
            "codigos_prova_area": len(self.proof_codes),
            "layouts": sum(len(x) for x in self.layouts.values()),
            "alertas_layout": self.layout_issues,
        }


def read_catalog(source: CSVInput, year: int) -> Catalog:
    sep, _ = source.header()
    reader = csv.DictReader(io.StringIO(source.read_small_text()), delimiter=sep)
    rows: list[Row] = []
    if not reader.fieldnames or not ITEM_COLUMNS.issubset({normalize_header(x) for x in reader.fieldnames}):
        raise ValueError("Cabeçalho de ITENS_PROVA inválido")
    for line, raw in enumerate(reader, start=2):
        if not any(raw.values()):
            continue
        r = {normalize_header(k): (str(v).strip() if v is not None else "")
             for k, v in raw.items() if k is not None}
        area = r["SG_AREA"].upper()
        code = integer(r["CO_PROVA"])
        pos = integer(r["CO_POSICAO"])
        if area not in AREAS or code is None or pos is None or pos < 1:
            raise ValueError(f"Identificação inválida em ITENS_PROVA, linha {line}")
        rows.append(Row(
            area=area, prova=code, pos=pos, co_item=integer(r["CO_ITEM"]),
            gabarito=r["TX_GABARITO"].upper(), habilidade=integer(r.get("CO_HABILIDADE")),
            abandonado=flag(r.get("IN_ITEM_ABAN")), motivo=r.get("TX_MOTIVO_ABAN") or None,
            a=real(r.get("NU_PARAM_A")), b=real(r.get("NU_PARAM_B")), c=real(r.get("NU_PARAM_C")),
            cor=r.get("TX_COR") or None, lingua=integer(r.get("TP_LINGUA")),
            adaptado=flag(r.get("IN_ITEM_ADAPTADO")), digital=integer(r.get("TP_VERSAO_DIGITAL")),
        ))
    if not rows:
        raise ValueError("ITENS_PROVA não contém linhas")
    return Catalog(year, rows)
