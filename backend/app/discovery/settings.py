"""Configuração da ingestão de ofertas, lida do ambiente e validada na partida da API (spec 0086)."""

import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

from app.auth.settings import DEPLOYED_ENVIRONMENTS, MIN_SECRET_CHARS, _integer


@dataclass(frozen=True)
class DiscoverySettings:
    enabled: bool
    service_token: str
    synthetic_allowed: bool
    rate_limit_per_minute: int
    retention: timedelta
    synthetic_dir: Path | None

    @property
    def visible_source(self) -> str | None:
        """Fonte que a vitrine pode mostrar neste ambiente (spec 0089). A fonte real entra na #469."""
        return "synthetic" if self.enabled and self.synthetic_allowed else None


def discovery_retention() -> timedelta:
    """Só a retenção, para a limpeza periódica não depender da credencial de serviço."""
    return timedelta(days=_integer("DISCOVERY_RETENTION_DAYS", 7, 1, 365))


def discovery_settings() -> DiscoverySettings:
    enabled = os.environ.get("DISCOVERY_ENABLED", "false").lower() == "true"
    token = os.environ.get("DISCOVERY_SERVICE_TOKEN", "")
    # A mensagem nunca repete o valor configurado.
    if enabled and len(token) < MIN_SECRET_CHARS:
        raise RuntimeError(f"DISCOVERY_SERVICE_TOKEN deve ter pelo menos {MIN_SECRET_CHARS} caracteres")
    directory = os.environ.get("DISCOVERY_SYNTHETIC_DIR", "")
    synthetic = os.environ.get("DISCOVERY_SYNTHETIC_ENABLED", "false").lower() == "true"
    return DiscoverySettings(
        enabled=enabled,
        service_token=token,
        synthetic_allowed=synthetic and os.environ.get("APP_ENV") not in DEPLOYED_ENVIRONMENTS,
        rate_limit_per_minute=_integer("DISCOVERY_RATE_LIMIT_PER_MINUTE", 30, 1, 1000),
        retention=discovery_retention(),
        synthetic_dir=Path(directory) if directory else None,
    )
