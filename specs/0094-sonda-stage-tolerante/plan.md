# Plano — 0094

O workflow de alertas roda em `develop` e consulta a API e a prontidão de Stage. Extrair a sonda
para um script Node em `.github/scripts/`, com o mesmo resultado para `ops-alert.cjs`: código
HTTP ou vazio quando não há resposta. O passo escreve esse valor como `status` em
`GITHUB_OUTPUT`. A API implantada e o banco seguem sendo verificados pelo fluxo existente.

Usar até quatro GETs diretos, sem redirecionamento, cada um com limite de 60 s. A espera padrão
entre tentativas continua em 20 s. Após um 429, aplicar a espera progressiva de 20, 40 ou 60 s
conforme o número da tentativa. Respeitar também o `Retry-After` quando indicar espera maior.
Aceitar segundos e horário HTTP
em UTC. Limitar a espera acumulada a 120 s. Se a próxima espera exceder o limite, manter o
resultado da última tentativa. O limite superior da sonda fica em cerca de seis minutos, dentro
dos 15 minutos do job.

Sanitizar somente os cabeçalhos documentados e descartar o corpo. O primeiro 200 encerra a
sonda. Testar a saída e a sincronização do alerta com serviços simulados e observar a primeira
execução do Cloudflare na revisão integrada. A sonda usa a cadência e os serviços já ativos,
sem keep-alive.
