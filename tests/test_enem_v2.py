from __future__ import annotations
import csv
import json
import tempfile
import unittest
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from enem_v2 import AREAS, CATEGORIES
from enem_v2.aggregate import Aggregator, SCORE_LO
from enem_v2.catalog import Catalog, Row, selected_key, read_catalog
from enem_v2.publish import export_year, update_index, validate_year, cci_probability
from enem_v2.source import archive_inputs, RESULT_COLUMNS, ITEM_COLUMNS

YEAR = 2023


def row(area, proof, pos, ident, gab, lang=None, digital=None, abandoned=False):
    return Row(area, proof, pos, ident, gab, 1, abandoned, None, 1.6, 0.4, 0.2,
               "AZUL" if proof % 2 else "AMARELA", lang, False, digital)


def rows_for_test():
    rs = []
    # 45 CH cards with two different orders, including different positions.
    for i in range(45):
        rs.append(row("CH", 11, 46 + i, 100 + i, "ABCDE"[i % 5]))
        rs.append(row("CH", 12, 90 - i, 100 + i, "ABCDE"[i % 5]))
    for area, base, proof, offset in (("CN", 200, 21, 90), ("MT", 300, 31, 135)):
        for i in range(45):
            rs.append(row(area, proof, offset + 1 + i, base + i, "ABCDE"[i % 5]))
    for i in range(5):
        rs.append(row("LC", 41, i + 1, 400 + i, "A", 0))
        rs.append(row("LC", 41, i + 1, 405 + i, "B", 1))
    for i in range(5, 45):
        rs.append(row("LC", 41, i + 1, 410 + i, "C"))
    return rs


def results_record(ch_proof=11, note="729.9", language="0",
                   ch_response="A" * 45, ch_key=None, presence="1",
                   lc_response=None):
    p = {}
    for area, proof in (("CH", ch_proof), ("CN", 21), ("MT", 31), ("LC", 41)):
        p[f"TP_PRESENCA_{area}"] = presence
        p[f"CO_PROVA_{area}"] = str(proof)
        p[f"NU_NOTA_{area}"] = note
        p[f"TX_RESPOSTAS_{area}"] = ch_response if area == "CH" else "C" * 45
        letters = "ABCDE" * 9
        if area == "CH":
            letters = ch_key if ch_key is not None else (letters if ch_proof == 11 else letters[::-1])
        elif area == "LC":
            letters = "A" * 5 + "B" * 5 + "C" * 40
            p[f"TX_RESPOSTAS_{area}"] = lc_response or (("A" if language == "0" else "B") * 5 + "C" * 40)
        p[f"TX_GABARITO_{area}"] = letters
    p["TP_LINGUA"] = language
    p["NU_ANO"] = str(YEAR)
    return p


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.cat = Catalog(YEAR, rows_for_test())

    def test_each_color_maps_same_real_item(self):
        a = self.cat.match("CH", 11, None, "ABCDE" * 9)
        b = self.cat.match("CH", 12, None, ("ABCDE" * 9)[::-1])
        self.assertEqual(a.status, "ok")
        self.assertEqual(a.indices, b.indices[::-1])
        self.assertNotEqual(a.indices[0], b.indices[0])

    def test_foreign_languages_are_independent(self):
        key = "A" * 5 + "B" * 5 + "C" * 40
        a = self.cat.match("LC", 41, 0, key)
        b = self.cat.match("LC", 41, 1, key)
        self.assertEqual(a.status, "ok")
        self.assertEqual(a.indices[5:], b.indices[5:])
        self.assertTrue(set(a.indices[:5]).isdisjoint(b.indices[:5]))
        self.assertEqual(selected_key(key, "LC", 0), "A" * 5 + "C" * 40)
        self.assertEqual(selected_key(key, "LC", 1), "B" * 5 + "C" * 40)
        self.assertIsNone(self.cat.match("LC", 41, None, key).indices)

    def test_wrong_key_is_not_inferred(self):
        self.assertEqual(self.cat.match("CH", 11, None, "Z" * 45).status, "gabarito_incompativel")
        self.assertEqual(self.cat.match("CH", 999, None, "ABCDE" * 9).status, "prova_sem_catalogo")

    def test_variant_with_distinct_letter_is_split(self):
        rs = rows_for_test()
        rs = [row(r.area, r.prova, r.pos, r.co_item, "B") if r.area == "CH" and r.prova == 12 and r.co_item == 100
              else r for r in rs]
        cat = Catalog(YEAR, rs)
        selected = [i for i in cat.items if i["co_item"] == 100]
        self.assertEqual(len(selected), 2)
        self.assertEqual({s["gabarito"] for s in selected}, {"A", "B"})

    def test_abandoned_item_does_not_invalidate_entire_key(self):
        rs = rows_for_test()
        rs = [row(r.area,r.prova,r.pos,r.co_item,"X",abandoned=True)
              if r.area == "CH" and r.co_item == 100 else r for r in rs]
        cat = Catalog(YEAR, rs)
        matched = cat.match("CH", 11, None, "ABCDE" * 9)
        self.assertEqual(matched.status, "ok")
        self.assertIsNone(cat.items[matched.indices[0]]["gabarito"])

    def test_ambiguous_slots_not_guessed(self):
        rs = rows_for_test() + [row("CH", 11, 46, 9999, "A")]
        cat = Catalog(YEAR, rs)
        matched = cat.match("CH", 11, None, "ABCDE" * 9)
        self.assertEqual(matched.status, "parcial")
        self.assertEqual(matched.indices[0], -1)
        self.assertNotEqual(matched.indices[1], -1)

    def test_2017_non_contiguous_language_positions(self):
        rs = []
        for i in range(5):
            rs += [row("LC",51,i+1,500+i,"A",0),
                   row("LC",51,i+6,505+i,"B",1)]
        for i in range(40):
            rs.append(row("LC",51,i+11,510+i,"C"))
        cat = Catalog(2017, rs)
        key = "A"*5+"B"*5+"C"*40
        self.assertEqual(cat.match("LC",51,0,key).status,"ok")
        self.assertEqual(cat.match("LC",51,1,key).status,"ok")


class AggregateTests(unittest.TestCase):
    def setUp(self):
        self.cat = Catalog(YEAR, rows_for_test())

    def test_counts_and_score_are_correct(self):
        a = Aggregator(self.cat)
        # Question CO_ITEM 100 occurs first in blue, last in yellow.
        a.add(pd.DataFrame([
            results_record(ch_proof=11, note="729.9", ch_response="A"*45),
            results_record(ch_proof=12, note="729.0", ch_response="E"*44+"B"),
            results_record(ch_proof=11, note="750.0", ch_response="."+"E"*44),
            results_record(ch_proof=11, note="750.1", ch_response="*"+"E"*44),
            results_record(ch_proof=11, note="750.1", ch_response="D"*45, presence="0"),
            results_record(ch_proof=11, note="729.0", ch_response="E"*45, ch_key="Z"*45),
            results_record(ch_proof=11, note="730.0", language="1", lc_response="9"*5+"C"*40),
        ]))
        idx = next(i for i,x in enumerate(self.cat.items) if x["co_item"]==100)
        self.assertEqual(list(a.total[idx]), [2,1,0,0,0,1,1,0,0])
        self.assertEqual(list(a.bins[idx,729-SCORE_LO]), [1,1,0,0,0,0,0,0,0])
        self.assertEqual(list(a.bins[idx,750-SCORE_LO]), [0,0,0,0,0,1,1,0,0])
        self.assertEqual(a.report()["areas"]["CH"]["registros_gabarito_incompativel"],1)
        esp = next(i for i,x in enumerate(self.cat.items) if x["co_item"]==405)
        self.assertEqual(a.total[esp,7],1)
        self.assertEqual(a.total[esp,:7].sum(),0)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            source = {"tipo":"teste_sintetico"}
            export_year(root, self.cat, source, a, min_n=2)
            update_index(root)
            validate_year(root, YEAR)
            item = json.loads((root/str(YEAR)/"CH"/"100.json").read_text())
            self.assertEqual(item["total_respondentes"],5)
            self.assertEqual(item["total_validas"],3)
            self.assertAlmostEqual(item["proporcao_alternativas"]["A"],0.4)
            self.assertEqual([r[0] for r in item["proficiencia"]["serie"]["1"]],[729,750])
            # 730 group < min_n; exact zero is not substituted.
            self.assertNotIn(730,[r[0] for r in item["proficiencia"]["serie"]["1"]])
            with self.assertRaises(ValueError):
                validate_year(root, YEAR, require_official=True)

    def test_cci_uses_enem_scale(self):
        tri={"a_discriminacao":2.0,"b_dificuldade":1.0,"c_chute":0.2}
        self.assertAlmostEqual(cci_probability(tri,600),0.6)
        self.assertLess(cci_probability(tri,500),cci_probability(tri,750))


class SourceTests(unittest.TestCase):
    def test_zip_with_separate_participants(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fake.zip"
            with zipfile.ZipFile(path,"w") as z:
                z.writestr("DADOS/PARTICIPANTES_2025.csv","NU_INSCRICAO;TP_FAIXA_ETARIA\n1;2\n")
                z.writestr("DADOS/ITENS_PROVA_2025.csv",";".join(sorted(ITEM_COLUMNS))+"\n")
                z.writestr("DADOS/RESULTADOS_2025.csv",";".join(sorted(RESULT_COLUMNS))+"\n")
            with archive_inputs(path,2025) as (items,results):
                self.assertIn("ITENS_PROVA",items.name)
                self.assertIn("RESULTADOS",results.name)


if __name__ == "__main__":
    unittest.main()
