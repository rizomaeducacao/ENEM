# ENEM — base aberta de questões e psicometria

> **Branch de desenvolvimento v2 (`codex/microdados-v2`)**. Os JSONs antigos em `dados/questoes/2023` são **dados de exemplo de uma amostra**, não estimativas nacionais. Não os utilizar para conclusões psicométricas; preservados apenas para compatibilidade com o protótipo anterior. A v2 usa o código oficial do item, a versão do caderno e o gabarito conferido por registro.

## Pipeline v2

```bash
python -m pip install -r requirements-data.txt
export PYTHONPATH=src

# Testes automatizados (fixtures sintéticas, sem dados pessoais)
python -m unittest discover -s tests -v

# Download, processamento integral e validação por edição
python -m enem_v2 extrair --ano 2023 --saida output/v2
python -m enem_v2 validar --ano 2023 --saida output/v2 --exigir-inep

# Alternativa: pacote local já baixado (proveniência local, requer validação)
python -m enem_v2 extrair --ano 2025 --zip /caminho/microdados_enem_2025.zip
```

O workflow **ENEM v2 - Extrair microdados oficiais** usa máquinas do GitHub Actions. Na branch de desenvolvimento roda inicialmente 2023 e 2025 (esquemas antes/depois da separação dos resultados). Se ambos os pilotos forem aprovados, as demais edições começam automaticamente (até três em paralelo). A opção `historico` no disparo manual também permite todas as 17 edições. Cada job usa apenas um pacote, lê CSV em lotes e conserva somente resultados agregados; nenhum microdado individual vai para o repositório. Os artefatos são mantidos por 14 dias; as edições que passam pela validação são preservadas na branch `data/microdados-v2`, sem alterar `main` nem o site principal. As que exigem revisão ficam fora da base publicada.

### Exportações v2

- `output/v2/indice.json`: edições e estado de validação.
- `output/v2/{ano}/manifest.json`: origem, SHA-256, cobertura, inconsistências.
- `output/v2/{ano}/indice.json`: catálogo por área e código de item.
- `output/v2/{ano}/{area}/{id}.json`: item, parâmetros A/B/C oficiais, posição em cada caderno, contagens e séries empíricas (1, 5, 10, 25 e 50 pontos).
- `itens.csv`, `curvas.csv.gz`, `posicoes.csv.gz`: exportações em massa por ano.

A proficiência 729, por exemplo, corresponde ao intervalo [729,730). O denominador da curva inclui A–E, branco e dupla marcação; item não apresentado é excluído. Faixas com menos de 30 apresentações são suprimidas. As curvas observadas não são calculadas por meio do parâmetro C: são frequências diretamente contadas. A CCI usa a escala latente (nota−500)/100.

Veja a [metodologia e os critérios de qualidade](docs/metodologia-v2.md). Os campos de conteúdo textual e imagens ficarão pendentes até a vinculação conferida dos PDFs; não serão preenchidos por inferência.

---

## Protótipo legado (referência, não usar como base integral)


Repositório público que consolida os microdados abertos do ENEM (INEP) em uma
base por questão, com site clicável (GitHub Pages) e API JSON (Cloudflare Worker).

## O que cada questão tem (`dados/questoes/{ano}/{area}/{n}.json`)

| Campo | Descrição |
|---|---|
| `numero_na_prova`, `co_item` | número no caderno e código oficial do item |
| `comando`, `texto_base`, `alternativas`, `gabarito` | enunciado (alimentado à parte — o INEP não publica texto nos microdados) |
| `imagem.url_publica` / `imagem.arquivo_local` | link permanente na internet + caminho local no zip |
| `tri` | parâmetros TRI oficiais do INEP (a=discriminação, b=dificuldade, c=chute) |
| `proporcao_alternativas` | % de todos os candidatos que marcaram cada alternativa |
| `proficiencia` | bins de proficiência com % de cada alternativa dentro do bin (curva estilo AIO) |

## Como alimentar

```bash
pip install -r requirements.txt

# 1. baixa microdados do INEP e extrai
python src/download_microdados.py --ano 2023

# 2. coloca o ITENS_PROVA_2023.csv oficial em dados_itens/2023/
# 3. gera os JSONs por questão
python src/gerar_questoes.py --ano 2023

# 4. (opcional) preenche comando/texto/alternativas/imagem em cada JSON
# 5. gera/atualiza o índice
python -c "import json,glob; i={}; [i.setdefault(str((q:=json.load(open(f)))['ano']),{}).setdefault(q['area'],[]).append(q['numero_na_prova']) for f in glob.glob('dados/questoes/*/*/*.json')]; json.dump(i, open('dados/questoes/indice.json','w'), ensure_ascii=False)"
```

Análise agregada (proporções, TRI estimado, gráficos PNG): `python src/main.py --ano 2023`

## Site (GitHub Pages)

`site/` é estático e o deploy é automático pelo workflow `.github/workflows/pages.yml`.
URL depois do push: `https://rizomaeducacao.github.io/ENEM/`

## API (Cloudflare Worker, grátis)

`api/worker.js` faz proxy dos JSONs hospedados neste repositório:

```
GET /indice                              → índice completo
GET /questao?ano=2023&area=CH&n=80       → uma questão (JSON)
GET /questoes?ano=2023&area=CH           → todas as questões da área
```

Deploy: Cloudflare Dashboard → Workers → colar o código de `api/worker.js`.

## Fonte

Microdados oficiais e públicos do INEP: [dados abertos do ENEM](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem)
(dados anonimizados, validados pela ANPD). A partir de 2024 o INEP separa
participantes e resultados sem chave de ligação (LGPD).
