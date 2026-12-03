# Evidência do backend — 0068

## B1 — Documentação oficial consultada (03/12/2026)

As URLs do plano redirecionam (301) para `aistudio.google.com`. As páginas lidas foram:

| Fonte | O que diz (citação) | Conclusão |
|---|---|---|
| <https://aistudio.google.com/api-reference/generate-content> (destino de `ai.google.dev/api/generate-content#method:-models.streamgeneratecontent`) | Lista `POST /v1beta/models/{model}:streamGenerateContent` ("Generates a streamed response from the model"). Sobre `groundingChunks`: "When streaming, this only contains the grounding chunks that have not been included in the grounding metadata" de respostas anteriores. `groundingMetadata`: "This field is populated for `GenerateContent` calls." `Part.thought`: "Indicates if the part is thought from the model." | O stream existe para o modelo. As fontes podem chegar **divididas entre trechos** (cada trecho traz só as novas). A página não diz em qual trecho chega `groundingMetadata`. |
| <https://aistudio.google.com/docs/text-generation?generate-content=true> | Exemplo REST: `.../models/<modelo>:streamGenerateContent?alt=sse` com `--no-buffer`; "The response body contains a stream of" `GenerateContentResponse`; cada resposta tem `responseId`. | Formato confirmado: SSE, cada `data:` é um `GenerateContentResponse` parcial. |
| <https://aistudio.google.com/docs/google-search?generate-content=true> (destino de `ai.google.dev/gemini-api/docs/grounding`) | Tabela de modelos: "Gemini 2.5 Flash-Lite \| ✔️". `searchEntryPoint`: "Contains the HTML and CSS to render the required Search Suggestions." Não menciona streaming. | A busca é suportada no `gemini-2.5-flash-lite`. A doc não confirma nem proíbe `google_search` em `streamGenerateContent`. |
| <https://aistudio.google.com/docs/terms#grounding-with-google-search> | "will only display the Grounded Results with the associated Search Suggestion(s) to the end user who submitted the prompt" e "will not modify, or intersperse any other content with, the Grounded Results or Search Suggestions". | Exibir o texto da chamada com busca aos poucos, antes de as sugestões existirem, seria exibir Grounded Results sem as sugestões. **Desvio do plano aplicado.** |

Fontes não oficiais (só para contexto, não usadas como base): crates Rust `tt-provider-gemini` e `opi-ai`
em docs.rs descrevem o mesmo formato `data:` e o `finishReason` no último trecho.

### Decisões tomadas a partir do B1

1. **Endpoint de chat:** `:streamGenerateContent?alt=sse` lido com `httpx.Client.stream`. Cada bloco
   SSE é um `GenerateContentResponse`. A comparação continua em `:generateContent`.
2. **`groundingMetadata` em qualquer trecho:** como a doc não fixa o trecho e diz que
   `groundingChunks` é incremental, o backend **acumula** o grounding de todos os trechos
   (concatena `groundingChunks` e `webSearchQueries`, guarda o último `searchEntryPoint`) e valida o
   resultado com o `extract_grounding` atual, ao fim. Funciona tanto se tudo vier no último trecho
   quanto se vier repartido.
3. **Desvio previsto no plano (termos):** com a busca na web ligada, a chamada com busca é lida em
   stream (vale o teto de 25 s por duração total), mas os trechos são acumulados e o backend envia
   **um único `delta` antes do `done`**, só depois da validação do grounding. O recomeço sem busca
   (que não tem Grounded Results) é enviado aos poucos. Sem a busca ligada, a resposta é enviada aos
   poucos. O contrato SSE não muda.
4. **Suporte de `google_search` em stream no `flash-lite`:** não documentado explicitamente. Se a
   API recusar, a chamada com busca falha antes do primeiro trecho e o fallback sem busca já cobre o
   caso (`reset` + resposta sem busca, grounding `unavailable`). Pendência: confirmar com chave real
   no Stage (AC13b).
