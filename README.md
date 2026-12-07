# ENEM Microdados — Análise de Questões e TRI (2009–2025)

Projeto para baixar, processar e analisar os microdados do ENEM (2009 a 2025),
calculando para cada questão:

- Proporção de respondentes por alternativa (A–E)
- Parâmetros TRI: dificuldade (b), discriminação (a), acerto casual/chute (c)
- Curvas caractéristiques por proficiência (theta): proporção de cada alternativa
  em faixas de proficiência — no estilo dos gráficos de linha da AIO

## Estrutura

```
ENEM/
├── README.md
├── requirements.txt
├── .gitignore
├── data/                  # microdados baixados (não versionados)
├── output/                # resultados e gráficos gerados
└── src/
    ├── download_microdados.py   # baixa os microdados do INEP
    ├── processar_questoes.py    # calcula proporções por alternativa
    ├── tri_analysis.py          # estima parâmetros TRI (modelo 3PL)
    ├── graficos_proficiencia.py # curvas por proficiência (estilo AIO)
    └── main.py                  # orquestra todo o pipeline
```

## Como usar

```bash
pip install -r requirements.txt

# 1. Baixar microdados de um ano (ex: 2023)
python src/download_microdados.py --ano 2023

# 2. Processar questões (proporções por alternativa)
python src/processar_questoes.py --ano 2023

# 3. Estimar parâmetros TRI
python src/tri_analysis.py --ano 2023

# 4. Gerar gráficos de proficiência por alternativa
python src/graficos_proficiencia.py --ano 2023

# Ou tudo de uma vez:
python src/main.py --ano 2023
```

## Fonte dos dados

Microdados oficiais do INEP:
https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem
