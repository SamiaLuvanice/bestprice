---
name: spec-driven
description: O fluxo de trabalho deste repositório — toda mudança de comportamento nasce de uma spec numerada em specs/, passa por plano e tarefas, e só então vira código. Use ao começar qualquer feature, ao receber um pedido vago, ao escrever ou revisar um arquivo em specs/, ou quando perguntarem "por onde começo".
---

# Desenvolvimento orientado a spec

Mudança de comportamento não começa no editor. Começa em `specs/`.

## Quando pular

Correção óbvia de bug, ajuste de formatação, bump de dependência, typo em documentação.
Se a mudança não altera o que o sistema faz do ponto de vista de quem usa, vá direto.

Na dúvida, escreva a spec. Ela é barata; refazer a implementação, não.

## Os quatro passos

```
/spec <nome>    →  specs/NNNN-<slug>/spec.md      o quê e por quê
/plan NNNN      →  plan.md + tasks.md             como
/implement NNNN →  código com TDD (skill tdd)     Red → Green → Refactor por comportamento
/verify NNNN    →  aceite + portões
```

Cada passo produz um artefato revisável antes do próximo. Não pule para `implement` sem
`plan.md`: é ali que as decisões caras aparecem enquanto ainda são baratas de mudar.

## O que vai em cada arquivo

**`spec.md`** — o quê e por quê. Nunca como.
Problema, quem é afetado, comportamento esperado, critérios de aceite verificáveis,
o que está explicitamente fora de escopo. Sem nome de arquivo, sem nome de função.

**`plan.md`** — como.
Contrato da API (se houver), camadas tocadas, arquivos novos e alterados, decisões
de desenho com a alternativa descartada e o porquê, riscos.

**`tasks.md`** — passos verificáveis.
Cada tarefa é executável e tem um jeito de saber que terminou. Uma tarefa que não pode
ser verificada está mal escrita.

## A ordem da implementação

Numa mudança que atravessa camadas, fixe o contrato antes dos lados:

```
1. contrato (no plan.md)          rotas/mensagens, formatos, erros
2. serviço                        teste → ponto de entrada → regra/persistência necessária
3. interface                      teste → cliente tipado → tela
4. teste de integração            serviço, interface e dados quando o fluxo atravessar os três
```

Começar pela UI produz um backend moldado por acidentes da tela.

## Criar uma spec (`/spec`)

Esta seção é a fonte única do passo a passo. O comando `/spec` e o agente `product-owner`
apontam para cá. A entrevista com quem pediu, o vínculo com a Issue e o cabeçalho ficam na
skill `po-intake`.

1. Se o pedido estiver ambíguo em algo que mudaria o resultado, pergunte antes de escrever.
   Ambiguidade menor: escolha o caminho óbvio e registre a suposição em "Perguntas em aberto".
2. Escolha o próximo número livre em `specs/` e o slug, conforme a numeração de
   `.agents/skills/po-intake/reference.md`.
3. Crie `specs/NNNN-<slug>/spec.md` a partir de `specs/0000-template/spec.md`. Leia uma
   spec já implementada como referência de formato e profundidade.
4. Escreva o problema e para quem ele é um problema, o comportamento esperado em prosa,
   os critérios de aceite, o que fica fora de escopo e as perguntas em aberto.
5. Cada critério precisa ser demonstrável por alguém que não escreveu o código. "Funciona
   bem" não é critério. "Ao enviar o formulário sem e-mail, a resposta é 400 e o campo
   `email` aparece em `errors[]`" é.
6. Nada de "como" na spec: nome de arquivo, de função, de biblioteca ou de tabela é
   `plan.md`.
7. Ao terminar, mostre a spec e sugira rodar o agente `spec-reviewer`.

## Ao terminar

`/verify` roda os critérios de aceite e os portões. Nenhuma spec é dada como concluída
com build/teste vermelho ou critério não demonstrado.
