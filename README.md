# ENEM — plataforma pública de questões (dados, site e API)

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
