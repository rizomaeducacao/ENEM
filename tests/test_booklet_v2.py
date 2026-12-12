from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import fitz
from enem_v2.booklet import extract_pdf, parse_gabarito, split_content, map_booklet

class BookletTests(unittest.TestCase):
    def test_two_columns_and_labels(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"synthetic.pdf"
            with fitz.open() as doc:
                page=doc.new_page(width=600,height=800)
                for x,n in [(40,46),(330,47)]:
                    for i,s in enumerate([f"QUESTÃO {n}","Enunciado inventado.","Qual opção?","A Um","B Dois","C Três","D Quatro","E Cinco"]):
                        page.insert_text((x,80+i*20),s,fontsize=11)
                doc.save(p)
            results=extract_pdf(p,"https://download.inep.gov.br/teste.pdf",Path(d)/"drafts")
            self.assertEqual([q["numero"] for q in results],[46,47])
            self.assertTrue(all(q["alternativas_detectadas"]==list("ABCDE") for q in results))
            self.assertTrue(all(q["revisao_obrigatoria"] for q in results))
            self.assertEqual(len(list((Path(d)/"drafts").glob("*.png"))),2)
    def test_answer_key_two_tables(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"key.pdf"
            with fitz.open() as doc:
                page=doc.new_page(width=600,height=800)
                for i in range(3):
                    for x,s in [(40,str(i+1)),(110,"A"),(150,"B"),(330,str(i+46)),(390,"C")]:
                        page.insert_text((x,70+i*17),s,fontsize=10)
                doc.save(p)
            r=parse_gabarito(p)
            self.assertEqual(r[1],["A","B"]);self.assertEqual(r[46],["C"])
    def test_complete_key_required(self):
        ref={"colunas":["area","id","gabarito_original","anulado_ou_abandonado","posicoes"],"colunas_posicoes":["co_prova","posicao_inep","lingua","versao_digital"],"itens":[["CH",str(i),"B",False,[[1202,i,None,None]]] for i in range(46,91)]}
        keys={i:["B"] for i in range(46,91)}
        r=map_booklet(ref,keys,"CH",None)
        self.assertEqual(r["status"],"vetor_gabarito_conferido_referencia")
        self.assertEqual(r["itens"]["46"],"46")
        keys[46]=["A"];self.assertEqual(map_booklet(ref,keys,"CH",None)["status"],"sem_correspondencia")
if __name__=="__main__":unittest.main()
