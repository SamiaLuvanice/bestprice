# Plano 0092

## Contrato

`POST /api/comparisons/{id}/analyze` não muda: mesma entrada, saída, status e erros. Sem migração.

## Desenho

- `backend/app/research/comparison_facts.py`: função pura `calculated_facts(products)`, com `Decimal`.
- `comparison_context` (`service.py`) numera os produtos e inclui os fatos antes de `<dados>`.
- Os fatos citam só "Produto N" e números. O nome é texto não confiável e fica dentro de `<dados>`.
- A conversão só aparece quando as unidades diferem e cada produto tem um único valor. A frase avisa que as medidas podem ser de características diferentes (peso e carga suportada, por exemplo).

## Alternativas descartadas

- Pedir a ordenação no prompt: é a conta que o modelo errou.
- Bloquear respostas que contrariem os fatos: exige interpretar texto livre e traria falsos bloqueios.

## Riscos

Leitura errada de uma medida viraria um fato errado. Por isso, na dúvida, o código omite.
