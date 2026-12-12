# API v2 · integração de questões e estatísticas

A base validada pode ser consumida sem servidor intermediário, diretamente
dos JSONs versionados em GitHub:

Base: `https://raw.githubusercontent.com/rizomaeducacao/ENEM/refs/heads/data/microdados-v2/dados/v2`

- `/indice.json`: edições validadas e total de itens.
- `/{ano}/manifest.json`: proveniência, auditoria, cobertura.
- `/{ano}/indice.json`: resumo por área.
- `/{ano}/{area}/{id}.json`: item completo, parâmetros, contagens, posições e curvas.
- `/{ano}/itens.csv` e `/{ano}/curvas.csv.gz`: arquivos em massa.

O código de API dinâmica opcional em `api/v2-worker.js` oferece:

| Rota | Parâmetros |
|---|---|
| GET /v2/indice | — |
| GET /v2/edicao | ano |
| GET /v2/questoes | ano; area opcional; habilidade, co_item, acerto_min/max, pagina, limite |
| GET /v2/questao | ano, area, id (ou co_item sem variantes ambíguas) |
| GET /v2/curva | ano, area, id, faixa 1/5/10/25/50; nota opcional |
| GET /v2/cadernos | ano opcional (2009–2026); PDFs oficiais e gabaritos |
| GET /v2/conteudo | ano, area, id; páginas e recortes de referência quando conferidos |
| GET /v2/referencia | ano opcional (metadados preliminares, não estatísticas validadas) |

Exemplo para uma questão: `/v2/curva?ano=2023&area=CH&id=141142&faixa=1&nota=729`.
O intervalo é [729,730), não uma aproximação usando média de decil.
O resultado retorna as contagens e os denominadores das respostas, inclusive
branco e dupla marcação. Uma faixa suprimida retorna `dados:null` e
`status:"faixa_nao_publicada"`. Campos vazios representam ausência,
não frequência zero. O cálculo da probabilidade TRI é independente
das frequências observadas.

O [inventário de PDFs](../dados/v2-cadernos/indice.json) tem 485 cadernos e 341 gabaritos, com 350 itens dos cadernos azuis regulares de 2023/2025 já vinculados à posição oficial (sem republicar as obras presentes neles).

O Worker ainda precisa de deploy para ter URL própria; o endereço estático
funciona assim que a edição estiver preservada no repositório. Não alterar
a API legada antes de revisar a compatibilidade.

## Testar portal localmente

Na raiz do repositório, execute `python -m http.server 8000` e abra
`http://localhost:8000/site/v2/`. O portal lê os dados públicos do GitHub
e utiliza o catálogo de referência quando uma edição ainda não foi validada.
