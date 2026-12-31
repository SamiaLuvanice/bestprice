/**
 * Conteúdo fixo e dados ilustrativos da landing (specs 0050 e 0099). Os textos vêm do snapshot do Figma
 * `designsystem/landing/figma-landing-texts-2026-12.json` (quadros 412:754 e 412:1705); o teste
 * `LandingPage.content.test.tsx` compara o texto renderizado com ele. Nenhum dado aqui é real:
 * a landing não consulta preços, anúncios nem o assistente.
 */

/** Título da aba aprovado pela spec 0099 (termo de busca antes da marca). */
export const pageTitle = 'Ofertas do Mercado Livre com preço em contexto · BestPrice'

/**
 * Valores ilustrativos em reais dos quadros do Figma. Todo "R$ …" da landing fica neste arquivo
 * (exceção única de `src/content.test.tsx`, spec 0050); as seções importam daqui.
 */
export const sample = {
  price: 'R$ 1.849,00',
  previous: 'R$ 1.949,00',
  highest: 'R$ 2.199,00',
  withoutCoupon: 'R$ 2.049,00',
  withCouponCompact: 'Com cupom · R$ 1.849',
} as const

export const assistantCopy = {
  question: 'Quero um notebook para estudar e trabalhar, até R$ 4.000. O que devo priorizar?',
  questionMobile: 'Notebook para estudar e trabalhar, até R$ 4.000. O que priorizar?',
  answerMobile: 'Priorize 16 GB de RAM, SSD de 512 GB e boa bateria.',
} as const

export const anchors = [
  { id: 'como-funciona', label: 'Como funciona' },
  { id: 'demonstracao', label: 'Demonstração' },
  { id: 'assistente', label: 'Assistente' },
  { id: 'perguntas', label: 'Perguntas' },
] as const

/** Observações recentes do cartão do hero. */
export const recentObservations = [
  { when: '19 nov', price: 'R$ 1.949,00', change: 'sem mudança', down: false },
  { when: '24 nov', price: 'R$ 1.949,00', change: 'sem mudança', down: false },
  { when: '28 nov', price: 'R$ 1.849,00', change: '↓ R$ 100,00', down: true },
] as const

/** Degraus ilustrativos do hero, em reais; os três últimos são as observações recentes do cartão. */
export const heroSteps = [1999, 1979, 1979, 1999, 1949, 1949, 1849]

/** Degraus ilustrativos da Demonstração, coerentes com as mudanças listadas abaixo do gráfico. */
export const demoSteps = [2149, 2099, 2199, 2189, 2099, 1999, 1949, 1849]
export const demoMonths = ['ago', 'set', 'out', 'nov'] as const

export const demoChanges = [
  { when: '28 nov, 10:42', change: 'R$ 1.949 → R$ 1.849' },
  { when: '24 nov, 08:15', change: 'R$ 1.999 → R$ 1.949' },
  { when: '19 nov, 21:03', change: 'R$ 2.189 → R$ 2.099' },
] as const

export const benefits = [
  { icon: 'clock', title: 'Preço com contexto', text: 'Compare com observações anteriores, quando existirem.' },
  { icon: 'history', title: 'Condições à vista', text: 'Cupom e forma de pagamento aparecem separados do preço.' },
  { icon: 'shield', title: 'Origem e data', text: 'Cada oferta diz de onde veio e quando foi observada.' },
  { icon: 'heart', title: 'Ofertas salvas', text: 'Guarde para rever depois. Só você vê a lista.' },
] as const

export const recentConversations = [
  { title: 'Notebook para estudar e trabalhar', updated: 'Atualizada agora', active: true },
  { title: 'Fone para academia até R$ 300', updated: 'Atualizada há 2 dias', active: false },
  { title: 'Air fryer para 2 pessoas', updated: 'Atualizada há 5 dias', active: false },
  { title: 'Presente de aniversário — gamer', updated: 'Atualizada há 2 semanas', active: false },
] as const

export const assistantFeatures = [
  {
    icon: 'question',
    title: 'Pergunte do seu jeito',
    desktop: 'Uso, prioridades e orçamento. Você não precisa chegar sabendo o modelo ideal.',
    mobile: 'Uso, prioridades e orçamento.',
  },
  {
    icon: 'sparkles',
    title: 'Critérios mais claros',
    desktop: 'A conversa ajuda a separar o que é essencial do que é extra.',
    mobile: 'Separe o essencial do que é extra.',
  },
  {
    icon: 'history',
    title: 'Retome de onde parou',
    desktop: 'Conversas salvas por até 90 dias, com busca pelo título no histórico.',
    mobile: 'Conversas salvas por até 90 dias.',
  },
] as const

/** Perguntas frequentes; as respostas vêm de `faqAnswers` do snapshot. */
export const faq = [
  {
    question: 'De onde vêm os preços?',
    answer: 'Cada oferta mostra sua origem e quando o preço foi observado. O valor pode mudar depois, então confirme na loja antes de comprar.',
  },
  {
    question: 'Mostram todas as ofertas?',
    answer: 'Não. Mostramos as ofertas que o BestPrice reuniu e que ainda estão em vigor.',
  },
  {
    question: 'Preciso ter uma conta?',
    answer: 'Sim. Entre na sua conta para ver, filtrar e salvar ofertas.',
  },
  {
    question: 'O BestPrice compra por mim?',
    answer: 'Não. Você segue para o Mercado Livre e conclui a compra lá.',
  },
  {
    question: 'Funciona com outras lojas?',
    answer: 'Nesta fase, apenas ofertas do Mercado Livre Brasil.',
  },
] as const

/** Frases do companheiro de rolagem por seção (tabela da spec 0099). */
export const companionPhrases: Record<string, string | null> = {
  inicio: null,
  problema: 'Vamos comparar?',
  'como-funciona': 'Vamos comparar?',
  demonstracao: 'Olha esta aqui',
  'por-que': 'Olha esta aqui',
  assistente: 'Pode perguntar',
  perguntas: 'Pode perguntar',
  comecar: null,
}
