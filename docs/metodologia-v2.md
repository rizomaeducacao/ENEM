# ENEM v2 · metodologia e auditoria

## Escopo e estados

Edições de 2009 a 2025, todas as áreas e os cadernos identificáveis nos
arquivos públicos do INEP, inclusive reaplicações e provas adaptadas
quando existem no pacote. Algumas provas podem não ter microdados
publicados. ENEM 1998–2008 não usava TRI; 2026 ainda tem apenas
cadernos/gabaritos disponíveis na data de início deste projeto.

O sistema distingue quatro estados:
- `validado_inep`: download direto oficial; integridade e critério
  de cobertura aprovados.
- `requer_revisao`: download oficial, mas cobertura ou qualidade ficou
  abaixo do critério (não publicar como integral).
- `referencia_provisoria`: metadados importados de arquivo local ou
  espelho, ainda sem verificação contra ZIP oficial.
- `amostra_nao_oficial`: processamento de arquivo local para testes ou
  referência; não extrapolar para todos os candidatos.

Os arquivos de exemplo no protótipo anterior foram gerados de 636
linhas de um CSV de terceiros (442 presentes em CH), não da população
total. Misturar posição da resposta entre cadernos gera estatísticas de
itens diferentes. A v2 não usa essas estatísticas.

## Entrada e identidade da questão

Fonte primária: <https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem>.

O pacote é baixado com verificação TLS ativa e conferido como ZIP, com SHA-256, URL e tamanho registrados. A intermediária RNP da cadeia incompleta do servidor é conferida por impressão digital e adicionada somente ao contexto TLS do INEP. Em edições com compressão Deflate64 (como 2025), apenas os CSVs selecionados são descompactados temporariamente com 7zip/unzip. A tabela de resultados é selecionada pelo cabeçalho, e
ITENS_PROVA é importado automaticamente, sem passos manuais. O formato
de 2024 e seguintes usa RESULTADOS, não PARTICIPANTES. Não há junção
por ordenação de linhas nem tentativa de reidentificação.

A tabela de itens tem uma linha para cada apresentação de item:
CO_PROVA, SG_AREA, CO_POSICAO, CO_ITEM, TX_GABARITO, CO_HABILIDADE,
NU_PARAM_A/B/C, TP_LINGUA quando disponível, etc. A posição absoluta é
preservada; os offsets das áreas mudam entre edições.

1. Para cada (área, CO_PROVA), selecionar a versão digital e língua
   pertinentes e ordenar as posições oficiais. Em geral são 45
   posições do vetor; a tabela LC inclui os cinco itens de cada língua.
2. Para os vetores LC de 50 caracteres, selecionar as cinco posições
   da língua escolhida (0 inglês, 1 espanhol) e as 40 comuns. Em
   digital 2020 podem existir versões com 45 caracteres. Em 2017 a
   numeração das duas línguas é distinta na tabela.
3. Conferir os 45 gabaritos da versão contra ITENS_PROVA antes de
   agregar. A exceção explícita são itens excluídos da TRI: podem ter
   X em ITENS_PROVA e a letra original em RESULTADOS. Isso nunca
   relaxa a conferência de itens ativos.
4. Se houver posições duplicadas (p.ex., alguns cadernos de 2013),
   usar o gabarito para reter **somente** associações inequívocas.
   Não adivinhar quando dois códigos ainda se encaixam.
5. Agrupar por ano, área, CO_ITEM e variante. Gabaritos ou estados de
   abandono/parâmetros diferentes geram variantes distintas. Sem
   CO_ITEM não se supõe identidade entre cadernos: o identificador
   local é explicitamente marcado como não oficial. Divergências
   nas habilidades são preservadas, não resolvidas por moda.

A hipótese de que as alternativas com a mesma letra correspondem
entre cadernos com mesmo código e variante deve ser verificada com
os cadernos textuais. As posições permitem auditar essa equivalência.

## População e denominador

Área com TP_PRESENCA=1, vetor de 45 caracteres e mapeamento conferido.
Ausentes, eliminados, vetores quebrados e layouts incompatíveis são
contabilizados no relatório de auditoria, não como respostas erradas.

- A, B, C, D, E: marcação válida daquela letra.
- ponto: em branco; asterisco: múltipla/dupla marcação.
- 9: item não apresentado (fora do denominador).
- outro/inesperado: reportar e excluir do denominador, nunca tratar
  como A–E.
- n apresentado = A+B+C+D+E+branco+dupla.
- p(alternativa) = n da letra / n apresentado. Há também proporção
  condicionada a A–E; os denominadores não são intercambiáveis.
- Percentual de acertos não é calculado para itens anulados/abandonados
  nem se inventa parâmetro TRI faltante.

NU_NOTA da área é usada para a curva. Os inscritos sem nota válida
  entram apenas nas contagens gerais, não nas curvas. As faixas
  são semiabertas: nota 729 abrange [729,730); com largura 10, [720,730).
  Faixas mais largas são calculadas pelas contagens originais, não
  pela média das proporções. Mínimo de 30 apresentações para divulgar
  qualquer faixa (inclusive item inteiro); não se desenha zero para
  grupos não publicados. São dados nacionais por item e nota, sem
  perfil demográfico, escola, identificadores ou ligação entre pessoas.

## CCI versus curva empírica

Parâmetros oficiais a, b, c são copiados de ITENS_PROVA, preservando
ausências. Não ajustar um novo 3PL usando notas oficiais como se fossem
medida latente independente. Transformação baseada no guia INEP:
theta=(nota−500)/100. Modelo P=c+(1−c)/(1+exp(−a*(theta−b))).
CCI só é calculável para item ativo com parâmetros válidos. Os pontos
observados, em contraste, são efetivamente contagens das alternativas.
A nota oficial inclui a resposta ao próprio item; uma curva empírica
não é uma estimativa independente de habilidade ou evidência causal.

Referência: [ENEM — procedimentos de análise, INEP](https://download.inep.gov.br/publicacoes/institucionais/avaliacoes_e_exames_da_educacao_basica/enem_procedimentos_de_analise.pdf).

## Controle de qualidade

O relatório por área registra todos os registros examinados, presentes,
ausentes, eliminados, provas sem catálogo, gabaritos incompatíveis,
slots inequívocos/ambíguos, ocorrências não apresentadas e notas inválidas.
Exige no mínimo 100.000 registros lidos e cobertura >=99% em cada área
para a etiqueta de download integral validado (além de integridade e
códigos de resposta conhecidos). É uma regra de triagem, não garantia
absoluta de completude: revisar os relatórios, dicionário e número de
inscritos da edição também.

Os testes verificam permutação de cadernos, idiomas, posições não
contíguas, anulações, variantes, grupos pequenos, 729/750, denominadores,
contagens e seleção do CSV a partir de ZIP. Os relatórios e dados
agregados são enviados a artefatos. Edições integrais que passam na validação são consolidadas na branch separada data/microdados-v2; nenhuma edição com estado requer_revisao é promovida e o site principal não é alterado.

## Cadernos de prova e conteúdo

Os dados do item não incluem texto/imagens das questões. Próxima
etapa: baixar os cadernos oficiais, separar texto, alternativas e
figuras (incluindo fórmulas e mapas), vincular números de caderno e
gabarito conferidos ao código do item e revisar exceções/OCR. A
disponibilidade pública do PDF não implica licença aberta de todo
texto ou imagem de terceiros; conservar referência/atribuição e
validar permissões de reutilização antes da publicação ampla. Não
reproduzir questões com conteúdo não verificado.
