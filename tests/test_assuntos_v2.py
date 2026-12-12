import importlib.util
import json
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("assuntos",ROOT/"scripts/indexar_assuntos_v2.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
T=json.loads((ROOT/"dados/v2-taxonomia/taxonomia.json").read_text())

class Topics(unittest.TestCase):
    def test_geography(self):
        cases=[
            ("A urbanização e a expansão das metrópoles intensificam a segregação socioespacial nas periferias.","geografia.urbano"),
            ("As ilhas de calor nas cidades são associadas à temperatura do ar e ao microclima urbano.","geografia.clima"),
            ("Os fluxos migratórios dos refugiados atravessam fronteiras internacionais.","geografia.migracoes"),
            ("Como a ONU e os BRICS interferem na ordem mundial e na hegemonia das potências?","geografia.geopolitica"),
            ("A erosão do solo e o intemperismo alteram as encostas e o relevo.","geografia.relevo")]
        for text,topic in cases:
            ds,ts,_=m.classify("CH",text,"",T)
            self.assertIn(topic,ts);self.assertIn("geografia",ds)
    def test_other_areas_and_uncertainty(self):
        self.assertIn("fisica.eletricidade", m.classify("CN","A corrente elétrica em um circuito elétrico depende da resistência elétrica.","",T)[1])
        self.assertEqual(m.classify("CH","A pessoa foi para casa.","climatologia, urbanização, geopolítica",T)[1],[])
        self.assertEqual(m.classify("LC","Some short question.","",T,"ingles")[0],["ingles"])
        self.assertEqual(m.classify("MT","Calcule o valor.","",T)[0],["matematica"])
    def test_normalization(self):
        self.assertEqual(m.terms("Migrações de populações"),{"migracao","populacao"})
        self.assertEqual(m.hash_word("urbanizacao"),5750688)
        self.assertFalse("https" in m.terms("https://exemplo.com.br/a"))
if __name__=="__main__":unittest.main()
