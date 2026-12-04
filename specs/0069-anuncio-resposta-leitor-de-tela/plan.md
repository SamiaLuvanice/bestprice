# Plano — 0069

## Causa observada

- `ResearchArea` monta `AssistantPage` com `key={location.key}`. Toda navegação recria a página,
  inclusive o `navigate(..., { replace: true })` que leva a conversa nova ao endereço criado. A
  região `aria-live` (a própria lista de mensagens) nasce junto com o conteúdo, condição em que
  leitores de tela costumam não anunciar.
- A lista de mensagens é a região `aria-live`: abrir uma conversa coloca o histórico inteiro
  numa região viva.
- `aria-busy="true"` estava num contêiner fora de qualquer região viva, sem efeito.
- "Preparando uma resposta…" era um `role="status"` montado já com o texto.

## Decisão

Uma única região de anúncio, `<p id="assistant-announcer" role="status" aria-live="polite"
class="sr-only">`, renderizada por `ResearchArea` (fora da página com `key`) enquanto a rota é do
assistente. A página recebe `announce(text)`:

| Momento | Conteúdo da região |
|---|---|
| Antes do envio | vazio |
| Envio iniciado | "Preparando uma resposta…" |
| Primeiro trecho (e seguintes) | vazio |
| `reset` | inalterado (vazio) |
| `done` | "Resposta de BestPrice IA: <texto salvo>" |
| erro (qualquer) | vazio; o erro continua em `role="alert"` |
| saída da página por troca de conversa ou de tela | vazio |

`ResearchArea` limpa a região a cada `location.key`. O envio pede para manter o anúncio
(`announce(texto, true)`) só antes do `navigate` para a conversa criada; essa marca é consumida pela
próxima troca de `location.key`. A limpeza não depende do ciclo de vida da página com `key`
(revisão: robustez sob StrictMode).

Removidos: `aria-live` da lista de mensagens, `aria-busy` do contêiner parcial e `role="status"`
do texto visível "Preparando uma resposta…" (o anúncio passa a vir só da região). Nada visual
muda; `sr-only` já existe no projeto (usado em `SignupForm`).

## Testes

- Novo `AssistantPage.a11y.test.tsx` (AC01–AC05).
- `AssistantPage.stream.test.tsx` (0068) atualizado: seletor do parcial sem `aria-busy` e
  asserções de anúncio pela região.

## Fora do automatizado

AC06 (NVDA/VoiceOver) é manual; roteiro em `verification.md`.
