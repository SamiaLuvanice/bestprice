---
description: Evidência antes de hipótese — leia o erro registrado antes de explicar uma falha.
alwaysApply: true
---

# Evidência antes de hipótese

Leia a saída completa do comando que falhou e o registro da camada envolvida (teste, log do serviço, resposta HTTP, log do banco, Console/Network do navegador). As fontes concretas de cada camada da stack ficam nas regras do perfil ativo. Separe observação de inferência.

Teste verde só vale quando executou (contagem maior que zero); testes novos de comportamento devem falhar pelo motivo esperado antes da correção. Registre comando, resultado e limites em specs/<id>/verification.md.

## Evidência visual (spec 0071)

Imagem versionada fica no histórico do Git para sempre. Escolha o destino pelo tipo:

| Tipo | Destino |
|---|---|
| Evidência de verificação ou revisão (antes/depois, capturas da tela pronta) | Anexo no PR (arraste para a descrição ou um comentário); `verification.md` registra o link do anexo ou o nó e a versão do Figma |
| Referência visual (inspiração, quadro do Figma) | Link para a origem; não copie a imagem |
| Imagem que precisa durar no repositório (por exemplo, diagrama citado na documentação) | Repositório, otimizada, até 500 KB |
| Referência de teste visual (`__screenshots__`) | Repositório; só compactação sem perda, e só muda quando a mudança visual é intencional |

Formatos aceitos: PNG, JPEG, WebP, GIF e SVG; prefira JPEG ou WebP para capturas. O limite é
`images.max_kb` de `harness.yaml`; `node .agents/scripts/image-budget.mjs` o verifica no
pre-commit e no CI, com isenção só para `images.exempt`. Para reduzir uma imagem raster que precisa
ficar, rode `node frontend/scripts/optimize-images.mjs <arquivo>` (`--lossless` nas referências
de teste visual). Captura de página inteira costuma precisar de `--max-width 1000 --quality 60`;
rode o modo com perda uma vez, sobre o original. Para SVG, remova metadados ou extraia imagens incorporadas para arquivos locais dentro do limite, preservando a referência. Assets do produto e da marca (`frontend/src/assets`,
`frontend/public`, logo original) só recebem `--lossless`, salvo decisão registrada em spec com
conferência visual. Não aumente o limite nem contorne o hook para fazer caber uma evidência.

Outros binários (áudio, vídeo, arquivos compactados, PDF e fontes) têm o limite `binaries.max_kb`
de `harness.yaml` (spec 0074), conferido pelo mesmo script. Acima dele, versione só o link para a
origem, use um anexo no PR ou remova o arquivo.

O repositório é público: anexo de PR e imagem versionada ficam acessíveis a qualquer pessoa e não
se apagam de forma prática. Nunca capture dados pessoais de usuários reais, tokens, cookies ou
cabeçalhos de autenticação, `.env`, consoles de provedor nem URLs internas do Stage. Use dados
fictícios ou de seed e recorte ou borre o que sobrar antes de anexar.
