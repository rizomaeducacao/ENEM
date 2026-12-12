# Intermediária pública RNP — correção da cadeia TLS do INEP

O servidor download.inep.gov.br pode omitir sua autoridade intermediária.
Este arquivo contém apenas o certificado intermediário público
RNP ICPEdu GR46 OV TLS CA 2025, não uma chave privada nem um certificado
de servidor. A raiz GlobalSign Root R46 precisa continuar confiável
no sistema. A verificação de hostname e de certificados segue ativa.

- Impressão digital SHA-256 (DER):
  `E10747D4DA7BAB09CBA9952F019D3534CB9FBA070BF13D8791B1699CD2FF59DD`.
- Referência independente de transparência:
  <https://radar.cloudflare.com/pt-br/certificate-transparency/ca/E10747D4DA7BAB09CBA9952F019D3534CB9FBA070BF13D8791B1699CD2FF59DD>
- Catalogação institucional do certificado:
  <https://www.detic.unicamp.br/documento/certificados-digitais-das-acs/>
- Cópia obtida em:
  <https://github.com/david-oliveira-dev/enem-tableau-analytics/blob/main/certs/rnp_icpedu_gr46_ov_tls_ca_2025.pem>
- Verificado localmente com `openssl x509 -fingerprint -sha256` e
  `openssl verify -CAfile /etc/ssl/certs/ca-certificates.crt` (OK).

O código valida a impressão digital, carrega somente esta intermediária
no contexto TLS do INEP e mantém a exigência de uma raiz confiável.
Não use --insecure, curl -k ou verify=False.
