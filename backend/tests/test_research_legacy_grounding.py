from datetime import UTC, datetime
from uuid import uuid4

from app.research.schemas import MessageOutput


def test_legacy_grounding_drops_unsafe_sources_without_hiding_the_message():
    now = datetime.now(UTC)
    message = MessageOutput.model_validate({
        "id": uuid4(), "role": "assistant", "content": "Uma comparação salva.", "created_at": now,
        "grounding": {
            "status": "searched", "searched_at": now, "search_suggestions_html": "<div>Ofertas</div>",
            "sources": [{"url": "http://loja.example", "title": "Loja antiga"}],
        },
    })
    assert message.grounding is None
    assert message.content == "Uma comparação salva."
