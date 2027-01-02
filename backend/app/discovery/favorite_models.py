"""Persistência dos favoritos de ofertas (spec 0091). Pertence à conta, não à ingestão."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Uuid
from sqlalchemy.orm import Mapped, mapped_column

# Registra a tabela users, alvo das chaves estrangeiras.
from app.auth import models as auth_models  # noqa: F401
from app.db import Base


class OfferFavorite(Base):
    """Uma oferta salva por uma conta. Não copia nenhum dado da oferta.

    `offer_id` não é chave estrangeira de propósito: a oferta é apagada na retenção, e o favorito
    continua, sem dados, até a pessoa removê-lo. Assim a limpeza de ofertas nunca escreve aqui.
    """

    __tablename__ = "offer_favorites"

    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id"), primary_key=True)
    offer_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    saved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
