"""Preserva inventário oficial e referências de questões sem copiar os PDFs."""
from pathlib import Path
import argparse,json,zipfile
from collections import defaultdict
from enem_v2.publish import write_json

def consolidate(inventory:Path,output:Path,official_archives:dict[int,Path]):
    indexes=[];files={}
    with zipfile.ZipFile(inventory) as z:
        for name in z.namelist():
            if name.endswith("-inventario.json"):
                x=json.loads(z.read(name));files[x["ano"]]=x
        for name in z.namelist():
            if not name.endswith("-piloto.json"):continue
            x=json.loads(z.read(name));y=x["ano"];official={}
            if y in official_archives:
                with zipfile.ZipFile(official_archives[y]) as o:
                    for p in o.namelist():
                        parts=p.split("/")
                        if len(parts)==3 and parts[1] in ("CH","LC","CN","MT") and p.endswith(".json"):
                            item=json.loads(o.read(p));official[(item["area"],item["id"])]=item
            links=defaultdict(list)
            for card in x["cadernos"]:
                for q in card.get("questoes",[]):
                    if not q.get("id"):continue
                    key=(q["area"],q["id"])
                    item=official.get(key)
                    matching=[m for m in card["mapeamentos"] if m["area"]==q["area"] and m.get("itens",{}).get(str(q["numero"]))==q["id"]]
                    codes={c for m in matching for c in m.get("cadernos_compativeis",[])}
                    # For these editions the PDF printed number must equal at
                    # least one official position in an equivalent proof.
                    ok=bool(item and any(p["co_prova"] in codes and p["posicao_inep"]==q["numero"] for p in item["posicoes"]))
                    # 2025 LC has a known updated answer key; don't mark that item verified by the mirror.
                    if y==2025 and q["id"]=="158737":ok=False
                    links[f"{q['area']}/{q['id']}"].append({
                        "pdf":q["pdf_url"],"gabarito_pdf":card["gabarito"],
                        "pagina":q["pagina"],"numero_caderno":q["numero"],"caderno_impresso":card["caderno_impresso"],
                        "dia":card["dia"],"bbox":q["bbox"],"sha256_pdf":q["sha256_pdf"],
                        "status":"posicao_conferida_itens_inep" if ok else "vinculo_provisorio",
                        "status_extracao":q["status_extracao"],"alternativas_detectadas":q["alternativas_detectadas"],
                        "imagens_embutidas_bbox":q["imagens_embutidas_bbox"],"revisao_editorial":True,
                    })
            files[y]["referencias_itens"]=dict(links)
            files[y]["auditoria_piloto"]=[{"dia":c.get("dia"),"n_questoes_detectadas":c.get("n_questoes_detectadas"),
                "n_questoes_com_vinculo":c.get("n_questoes_com_vinculo"),"extracao":c.get("extracao"),
                "erro":c.get("erro")} for c in x["cadernos"]]
    for y,data in sorted(files.items()):
        refs=data.get("referencias_itens",{})
        data["status_conteudo"]="links_oficiais_e_referencias_de_pagina; texto_e_imagens_a_revisar"
        write_json(output/f"{y}.json",data)
        indexes.append({"ano":y,"n_provas":data.get("n_provas",0),"n_gabaritos":data.get("n_gabaritos",0),
                        "n_itens_vinculados":len(refs),"n_itens_posicao_conferida":sum(any(r["status"]=="posicao_conferida_itens_inep" for r in v) for v in refs.values()),
                        "arquivo":f"{y}.json","erro":data.get("erro")})
    result={"anos":indexes,"n_provas":sum(i["n_provas"] for i in indexes),"n_gabaritos":sum(i["n_gabaritos"] for i in indexes),
            "n_itens_vinculados":sum(i["n_itens_vinculados"] for i in indexes)}
    write_json(output/"indice.json",result,pretty=True)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--inventario",type=Path,required=True);p.add_argument("--saida",type=Path,required=True);p.add_argument("--oficial-dir",type=Path,required=True);a=p.parse_args()
    print(consolidate(a.inventario,a.saida,{y:a.oficial_dir/f"{y}.zip" for y in (2023,2025)}))
