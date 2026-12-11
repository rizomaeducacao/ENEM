"""ENEM v2: catálogo por item e estatísticas agregadas reproduzíveis."""
SCHEMA_VERSION = "2.0.0"
AREAS = ("CH", "CN", "LC", "MT")
AREA_NAMES = {
    "CH": "Ciências Humanas e suas Tecnologias",
    "CN": "Ciências da Natureza e suas Tecnologias",
    "LC": "Linguagens, Códigos e suas Tecnologias",
    "MT": "Matemática e suas Tecnologias",
}
LETTERS = tuple("ABCDE")
CATEGORIES = (*LETTERS, "em_branco", "multipla", "nao_apresentado", "outra")
WIDTHS = (1, 5, 10, 25, 50)
MIN_N = 30
INEP_PAGE = "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/enem"
INEP_PROOFS = "https://www.gov.br/inep/pt-br/areas-de-atuacao/avaliacao-e-exames-educacionais/enem/provas-e-gabaritos"
