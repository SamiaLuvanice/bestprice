---
numero: 0091
titulo: Favoritos privados de ofertas
tipo: feature
prioridade: P2
status: implementada
toca: [backend, frontend, contrato]
depende_de: [0011, 0013, 0060, 0085, 0089, 0090]
issue: https://github.com/SamiaLuvanice/bestprice/issues/467
agente_sugerido: fullstack
---

# 0091 — Favoritos privados de ofertas

[Tarefa #467](https://github.com/SamiaLuvanice/bestprice/issues/467) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 09

## Problema

Quem encontra uma oferta interessante na [vitrine](../0090-vitrine-de-ofertas/spec.md) não tem como
guardá-la. Para rever depois, precisa buscar de novo ou iniciar um acompanhamento automático, que é
outra coisa: consulta o anúncio, guarda histórico e pode avisar.

## Comportamento esperado

A pessoa salva uma oferta pelo cartão da lista ou pelo detalhe, e a remove do mesmo jeito. O estado é o
mesmo nos dois lugares e continua lá depois de recarregar. Em **Salvas**, dentro de Ofertas, ela revê
o que guardou, do mais recente ao mais antigo.

**O que é um favorito.** É a ligação entre uma conta e uma oferta, que por sua vez é uma publicação, de
um vendedor, numa variante. A mesma publicação por outro vendedor é outra oferta. Uma campanha nova na
mesma oferta não cria outra: o favorito continua valendo. O favorito guarda só a ligação e o momento
em que foi criado. Título, preço e imagem são sempre os da oferta, enquanto ela puder ser mostrada.

**O que acontece com o tempo.**

| Situação da oferta | Em Salvas |
| --- | --- |
| Em vigor | Igual à lista, com preço, condição e acesso ao detalhe |
| Vencida | Título, vendedor e quando venceu. Sem preço nem link |
| Apagada após o prazo de retenção, retirada pela fonte, ou fonte sem direito de exibição | Só a data em que foi salva, com o aviso de que está indisponível |

Se a oferta voltar a valer, o favorito volta a mostrá-la. Nos três casos a pessoa pode remover. Nada é
removido sem ela pedir.

**Privado.** Só a própria conta sabe o que salvou. **Salvar não é monitorar:** não cria acompanhamento,
alerta, aviso nem consulta ao Mercado Livre.

## Critérios de aceite

- [x] **AC01** — Salvar pelo cartão ou pelo detalhe deixa a oferta marcada nos dois e em Salvas, e continua marcada depois de recarregar a página. Remover em qualquer um dos três a desmarca em todos.
- [x] **AC02** — Salvar a mesma oferta de novo, inclusive em pedidos simultâneos, responde sucesso e deixa um único favorito, com a data do primeiro. Remover o que já não está salvo também responde sucesso.
- [x] **AC03** — Com o identificador da oferta em mãos, uma segunda conta não vê, não altera e não remove o favorito da primeira, e nenhuma resposta indica que ele existe. Sem sessão, salvar, remover e listar respondem 401.
- [x] **AC04** — Salvas percorre todos os favoritos por páginas, do mais recente ao mais antigo, cada um uma vez, inclusive com datas iguais. Cursor inválido responde 422 `invalid_cursor`; limite 50 é aceito; 0, 51 e parâmetro desconhecido respondem 422 `invalid_field`.
- [x] **AC05** — No instante do fim da validade, a oferta salva passa a vencida na resposta, sem preço, endereço nem avaliação. A tela mostra a situação de quando Salvas foi aberta, com quando venceu e sem preço nem link. Não é possível salvar oferta vencida (410) nem inexistente (404).
- [x] **AC06** — Oferta apagada pela retenção, ou de fonte sem liberação no ambiente, aparece em Salvas como indisponível, e a resposta não traz título, vendedor, imagem, preço nem endereço. Com a vitrine desligada, listar e remover continuam funcionando, e salvar responde 503 `disabled`.
- [x] **AC07** — Salvar, listar e remover não mudam produtos, acompanhamentos, histórico, alertas, notificações nem as próprias ofertas, e não iniciam coleta. A limpeza de ofertas vencidas não altera favoritos.
- [x] **AC08** — A quantidade de consultas ao banco para a lista de ofertas e para Salvas não depende do tamanho da página. A tela não faz consulta por cartão.
- [x] **AC09** — A marcação só muda depois da confirmação da API. Cliques repetidos durante o envio geram um único pedido. Em falha, a marcação anterior permanece, com o motivo ao lado do botão e a possibilidade de tentar de novo.
- [x] **AC10** — Se a pessoa salva e muda de tela antes da resposta, ou se uma consulta mais antiga chega depois da confirmação, o estado mostrado é o confirmado.
- [x] **AC11** — Sessão encerrada durante a ação leva ao login. Depois de sair e entrar com outra conta, nada da anterior aparece.
- [x] **AC12** — Salvar e remover funcionam só com teclado, com nome que identifica a oferta, anúncio do resultado e foco preservado. Ao remover em Salvas, o foco vai à oferta seguinte ou ao título. As telas passam na verificação automática de acessibilidade.
- [x] **AC13** — Em 320, 390, 768, 1280 e 1440 px, e com ampliação de 200%, não há rolagem horizontal, e os alvos têm pelo menos 44 × 44 px. O botão de salvar não abre a oferta, e o restante do cartão continua abrindo.
- [x] **AC14** — Salvas tem textos próprios para carregamento, nenhum favorito, falha e resposta inválida, com nova tentativa onde repetir pode resolver.

## Fora de escopo

Listas públicas ou compartilhadas, pastas, anotações, explicação por IA (#468), aviso de mudança ou de
vencimento, e-mail, push, busca e filtros dentro de Salvas, fonte real (#469) e Stage (#471).

## Diferenças em relação ao Figma

A referência é a versão `2435811645034021788`, aprovada em 22/12/2026. Ela só desenha o bloco
**Favoritos** do detalhe, seguido aqui. Quem responde pelo produto autorizou, em 25/12/2026, compor com
os cartões, avisos e tokens da vitrine:

- o **botão de coração** no cartão da lista;
- a página **Salvas**, aberta por um botão na barra da vitrine, sem novo destino no menu.

## Perguntas em aberto

Suposições assumidas, sem dúvida impeditiva:

- **Oferta que volta depois de apagada.** Se a fonte reenviar a oferta depois do prazo de retenção, ela
  é uma oferta nova para o BestPrice. O favorito antigo segue indisponível. Religar os dois exigiria
  guardar a identificação do anúncio além do prazo.
- **Revogação de licença.** Hoje só existe a fonte fictícia, e a fonte liberada vem da configuração do
  ambiente. Retirar a liberação já esconde os dados; apagá-los do banco é a política de expurgo da #469.
- **Quantidade de favoritos.** Sem limite por conta: só se salva o que está em vigor na vitrine.
- **Volta a Salvas.** Ao voltar do detalhe, Salvas consulta de novo, para mostrar a situação atual, e
  devolve o foco à oferta se ela estiver na primeira página.

[Plano](plan.md) · [Tarefas](tasks.md) · [Verificação](verification.md)
