---
description: Estrutura simples de FastAPI, React e PostgreSQL.
---

# Arquitetura

A direção do BestPrice é um monólito modular, conforme [contexto do produto](../../docs/product-context.md). Toda obtenção de dados do Mercado Livre Brasil passa pelo cliente oficial isolado em `backend/app/marketplace/`, com destinos HTTP fixos e retorno normalizado; não crie provider genérico multi-marketplace nem use scraping. A premissa anterior (Amazon com `AmazonProvider`) foi substituída pela spec 0013; outro marketplace exige nova spec. Produtos e consultas são compartilhados entre monitoramentos; vínculos, alertas e notificações exigem autorização por usuário. Diferencie última consulta de última alteração de preço e trate duplicidade e concorrência nas specs. Não introduza microserviços sem necessidade comprovada.

Organize backend/app por responsabilidade observável: configuração, rotas, serviços e acesso a dados quando existirem. A rota valida entrada e traduz saída HTTP; regras de negócio ficam em funções ou serviços testáveis; SQL fica em módulo de persistência. Não crie camadas vazias. Dependências externas (banco, relógio e serviços externos) entram por parâmetros ou Depends do FastAPI para permitir testes focados. Extraia abstração (classe base, interface, protocolo) só quando houver mais de uma implementação ou um teste que precise controlar a fronteira; não crie camada ou padrão apenas para cumprir um modelo.

No frontend/src, separe componentes da chamada HTTP. O módulo de API tipa e valida a resposta na fronteira; o componente apresenta estados de carregamento, sucesso e erro. Use caminho relativo /api em desenvolvimento e produção. O servidor de produção da SPA faz proxy para o backend. Escolha estrutura por feature quando surgirem funcionalidades.
