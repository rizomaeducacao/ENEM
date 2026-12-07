# Schema de uma questão — `dados/questoes/{ano}/{area}/{numero}.json`

```json
{
  "ano": 2023,
  "area": "CH",
  "area_nome": "Ciências Humanas e suas Tecnologias",
  "numero_na_prova": 80,
  "co_item": 140165,
  "comando": "Para atenuar o problema social do contexto apresentado, seria necessária a ampliación de políticas públicas de",
  "texto_base": "Para um pesquisador ... (texto completo da questão)",
  "alternativas": {
    "A": "qualificação profissional do trabalhador urbano.",
    "B": "créditos financeiros para a agricultura familiar.",
    "C": "incentivos fiscais para o setor agroexportador.",
    "D": "protecionismo comercial da produção interna.",
    "E": "subsídios tarifários para o desenvolvimento tecnológico."
  },
  "gabarito": "B",
  "imagem": {
    "url_publica": "https://... (link permanente hospedado na internet)",
    "arquivo_local": "dados/imagens/2023/CH/q80.png"
  },
  "tri": { "a_discriminacao": 1.08, "b_dificuldade": 0.20, "c_chute": 0.20 },
  "total_respondentes": 442000,
  "proporcao_alternativas": { "A": 0.25, "B": 0.35, "C": 0.19, "D": 0.12, "E": 0.09 },
  "proficiencia": [
    { "bin": 1, "nota_media": 350.2, "p_A": 0.10, "p_B": 0.20, "p_C": 0.30, "p_D": 0.25, "p_E": 0.15 },
    { "bin": 2, "nota_media": 410.5, "p_A": 0.15, "p_B": 0.30, "p_C": 0.25, "p_D": 0.18, "p_E": 0.12 }
  ]
}
```

- `proporcao_alternativas`: % de todos os respondentes que marcaram cada letra.
- `proficiencia`: série de bins de proficiência (nota média do bin) com a % de quem marcou cada alternativa **dentro daquele bin** — é o gráfico de linhas estilo AIO.
- `tri`: parâmetros oficiais do INEP (`NU_PARAM_A/B/C` do arquivo ITENS_PROVA).
