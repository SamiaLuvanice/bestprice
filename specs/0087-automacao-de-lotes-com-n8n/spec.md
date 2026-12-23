---
numero: 0087
titulo: Execução e recuperação automática dos lotes de ofertas com n8n
tipo: feature
prioridade: P1
status: implementada
toca: [backend, contrato]
depende_de: [0067, 0084, 0086]
issue: https://github.com/SamiaLuvanice/bestprice/issues/463
agente_sugerido: backend
---

# 0087 — Execução e recuperação automática dos lotes de ofertas

[Tarefa #463](https://github.com/SamiaLuvanice/bestprice/issues/463) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 05

## Problema

A [0086](../0086-ingestao-lotes-ofertas/spec.md) recebe lotes de ofertas, mas
alguém precisa montá-los e enviá-los. A operação (hoje, a responsável pelo
produto) não tem como iniciar uma coleta, agendá-la, saber se terminou nem
retomá-la depois de uma falha sem correr o risco de duplicar resultados.

## Comportamento esperado

A operação importa um fluxo pronto no n8n local, informa a credencial de serviço
e o aciona à mão ou deixa a agenda acioná-lo a cada hora, no fuso de São Paulo. O
fluxo chega inativo: só passa a rodar sozinho depois que alguém o publica.

O fluxo apenas pede ao BestPrice que execute a coleta de uma **janela** (a hora
cheia em UTC) e acompanha o andamento até terminar ou atingir o tempo máximo. Quem
consulta a fonte, calcula e grava é o BestPrice. Nesta etapa a fonte são os dois
lotes fictícios da [0084](../0084-contrato-ofertas-lotes-sinteticos/spec.md), com
os horários deslocados para o momento da execução, já que as datas originais são
fixas.

Origem e janela formam a chave. Pedir a mesma janela outra vez, à mão ou pela
agenda, devolve a execução que já existe. Se ela falhou ou foi interrompida, o
pedido a retoma, e o que já estava gravado não se repete.

Cada resultado diz se foi sucesso total, sucesso parcial (alguma entrada recusada)
ou falha, com horários, contagens e um identificador que também aparece nos
registros do BestPrice. Falhas passageiras são tentadas de novo com espera crescente e
limite. Credencial recusada, conflito e pedido inválido param na hora, porque
repetir não os resolve.

## Critérios de aceite

"Base limpa" é um banco sem ofertas. Só nela as contagens são as do contrato: nas
janelas seguintes o preço já é conhecido e os motivos mudam, como manda a 0084.

- [x] **AC01** — O fluxo exportado importa em uma instância nova da versão documentada do n8n e chega inativo. Em base limpa, a execução manual termina como sucesso parcial, e as contagens dos dois lotes são as de `result-1.json` e `result-2.json`. Nenhuma chamada sai para Mercado Livre, Gemini ou parceiro.
- [x] **AC02** — Com o fluxo publicado em ambiente isolado, um disparo da agenda é observado. Uma execução manual na mesma janela devolve a execução existente, e execuções, ofertas e observações guardadas não mudam. O BestPrice não tem agenda própria de descoberta.
- [x] **AC03** — Pedidos simultâneos da mesma janela criam uma só execução. Uma janela que não seja hora cheia, que esteja mais de 5 minutos no futuro ou seja mais antiga que o prazo de retenção é recusada com 422 `invalid_field`, sem efeito.
- [x] **AC04** — 401 e 403 encerram o fluxo com erro depois de uma única chamada. O mesmo vale para 409, 422 e descoberta desligada.
- [x] **AC05** — Em 429, a próxima chamada só ocorre depois do `Retry-After`, quando presente. Falha de conexão, 5xx e execução que falhou por indisponibilidade repetem com espera crescente (5, 10, 20, 40 e 60 s) no máximo 5 vezes. Depois disso, ou de 10 minutos no total, o fluxo termina com erro.
- [x] **AC06** — Uma execução em que qualquer entrada foi recusada termina como `partial`, em um final separado do sucesso total, com as contagens por motivo.
- [x] **AC07** — Se o BestPrice cai depois de gravar o lote 1 e antes de responder, a mesma janela é retomada, termina com as contagens do contrato (se retomada em até 30 minutos, quando a primeira oferta fictícia vence) e não duplica execução, oferta ou observação. Uma execução interrompida deixa de constar como em andamento em até 60 segundos.
- [x] **AC08** — Retirar o fluxo de publicação impede novos disparos, e o worker de monitoramento segue com seus ciclos.
- [x] **AC09** — O arquivo exportado e os registros de execução do n8n não contêm token, cookie, dado privado nem conexão ao PostgreSQL, e o n8n não recebe credencial do banco nem o encontra pelo nome. O piloto não contrata serviço.
- [x] **AC10** — As entradas novas seguem a ordem de recusa, a autorização, o limite de pedidos e o corpo de erro da 0086. Com a descoberta desligada ou fora da demonstração, nada é lido da fonte nem gravado. A migração sobe e desce sem tocar nos dados existentes, e a retenção apaga também as execuções vencidas.

## Fora de escopo

Fonte real (#469), raspagem, alternativa paga, envio de mensagens, acesso do n8n ao
banco, implantação do n8n em Stage, vitrine (#465, #466) e indicadores (#464).

## Perguntas em aberto

- **Cadência.** A Issue não a define. Assumida de hora em hora, com janela de hora cheia. A da fonte real depende das cotas dela (#469).
- **Quem guarda os dados fictícios.** A 0084 evitou embuti-los na aplicação. Eles continuam só nos exemplos do repositório e chegam ao ambiente local por leitura.

[Plano](plan.md) · [Tarefas](tasks.md)
