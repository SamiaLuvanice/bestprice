---
numero: 0082
titulo: Senhas com bcrypt
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend]
depende_de: [0011, 0048, 0057, 0059]
issue: https://github.com/SamiaLuvanice/bestprice/issues/450
---

# 0082 — Senhas com bcrypt

Issue: https://github.com/SamiaLuvanice/bestprice/issues/450

## Problema e público

As senhas de conta são armazenadas com um algoritmo baseado na biblioteca padrão do
Python. A operação e quem desenvolve o produto querem um algoritmo de senha amplamente
adotado em aplicações web, com biblioteca dedicada, sem mudar o que a pessoa usuária
vê no cadastro, login ou redefinição.

O ambiente atual é de teste: não há exigência de manter login para contas cujo hash
ainda esteja no formato anterior.

## Comportamento esperado

Ao criar conta (cadastro ou provisionamento) ou redefinir senha pela operação, a senha
é gravada já transformada — nunca em texto puro — com o novo algoritmo. A pessoa entra
com a mesma senha e os mesmos limites de tamanho (12 a 1024 caracteres). Senha errada,
e-mail sem conta ou campos acima do máximo continuam respondendo como credencial
inválida, sem revelar pela demora se a conta existe. Contas que ainda tenham o hash no
formato antigo deixam de autenticar; a operação recria ou redefine a senha nesses casos.

## Critérios de aceite

- [ ] **AC01 — Hash no cadastro e no provisionamento:** dada uma senha válida, quando a
  conta é criada pelo cadastro ou pela CLI de provisionamento, então o valor persistido
  não contém a senha em claro e o login com essa senha abre sessão.
- [ ] **AC02 — Redefinição pela operação:** dada uma conta existente, quando a operação
  redefine a senha com uma senha válida, então o login com a senha antiga falha e o
  login com a nova abre sessão.
- [ ] **AC03 — Limites inalterados:** dadas senhas com 12 e com 1024 caracteres (code
  points), quando a conta é criada ou a senha é redefinida, então a operação é aceita;
  com 11 ou 1025 caracteres, a recusa e a mensagem permanecem as de hoje.
- [ ] **AC04 — Falha de credencial com custo constante:** dados (a) senha errada para
  conta existente, (b) e-mail sem conta e (c) senha ou e-mail acima do máximo, quando
  cada um é enviado no login, então a resposta é `401 invalid_credentials` e exatamente
  uma verificação de custo equivalente à de um hash real é executada por tentativa.
- [ ] **AC05 — Hash legado não autentica:** dada uma conta cujo hash ainda está no
  formato anterior, quando a pessoa tenta entrar com a senha correta daquela conta,
  então a resposta é `401 invalid_credentials` (sem migração automática).
- [ ] **AC06 — Sem mudança de contrato HTTP:** o contrato de login, cadastro e mensagens
  de validação de senha permanece o mesmo; nenhuma tela ou regra do frontend muda por
  causa desta spec.

## Fora de escopo

- Migração ou rehash automático de hashes no formato anterior.
- Alteração do limite máximo ou mínimo de senha na API ou na SPA.
- Troca de outras criptografias do produto (por exemplo, tokens OAuth).

## Perguntas em aberto

Nenhuma — decisões travadas com quem pediu: ambiente de teste sem migração; manter
limites 12–1024 via pré-processamento compatível com o algoritmo escolhido (detalhe no
plano).
