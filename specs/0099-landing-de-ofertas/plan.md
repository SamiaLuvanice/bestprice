# 0099 — Plano

[Spec](spec.md) · [Quadros e textos](figma.md) · só frontend, sem contrato, dependência ou dados

## Arquivos

| Arquivo | Mudança |
|---|---|
| `designsystem/landing/figma-landing-{texts,metrics}-2026-12.json` | Novo snapshot de textos e medidas dos quadros aprovados. |
| `frontend/src/landing/content.ts` e `sections/` | Textos e cenas novos. O hero perde o formulário. |
| `frontend/src/landing/destinations.ts` | `monitor` vira `offers`; sem sessão, `/cadastro` ou `/login`, sem `returnTo`. |
| `LandingHeader`, `MobileCtaBar`, `ScrollCompanion`, `StepChart`, `LandingPage.css` | Ações, frases, retirada da linha do alvo e estilos do campo. |
| `LoginForm.tsx`, `auth/SignupForm.tsx`, `App.tsx`, `NotFoundPage.tsx` | Textos. |
| `frontend/index.html`, `seo/pageMeta.ts` | Título e descrições. |
| `scripts/generate-brand-assets.mjs`, `public/og-image.png` | Gerar a imagem com o texto novo. |

## Decisões

- **Sem `returnTo` nas ações.** Ofertas já é o destino padrão (0098). Repetir o endereço criaria um
  segundo lugar para manter.
- **Só a landing deixa de gravar o link pendente.** A leitura no monitoramento fica até a #535, que
  remove a tela inteira. Alterá-la agora ampliaria o escopo sem efeito para a pessoa.
- **Preservar a estrutura da 0050.** Recriar a landing exigiria refazer movimento e acessibilidade já validados.

## Sequência

1. Aprovação do design (AC01) e snapshot dos quadros.
2. Destinos e hero sem campo (AC03, AC04 e AC08), com teste Red e Green.
3. Textos das seções (AC02 e AC05).
4. Login, cadastro, rodapés e endereço inexistente (AC06).
5. SEO e imagem social (AC07).
6. Visual, teclado e axe (AC09 e AC10); portões, revisão independente, QA e documentação.

Testes que mudam por decisão desta spec: os da landing, `App.test.tsx`, `pageMeta.test.tsx`,
`staticSeo.test.ts`, `content.test.tsx`, `landing.spec.ts` e `landing-metrics.spec.ts`. Os cenários do link
pendente a partir da landing saem; `pendingLink.test.tsx` permanece até a #535.

## Riscos e reversão

- **Promessa sem fonte real:** `develop` não é promovida antes da #469 (0097, D3).
- **Busca:** o título perde o termo "monitor de preços". É intencional, pois a função deixa de existir.
- **Reversão:** reverter o PR restaura as páginas. Nenhum dado é afetado.
