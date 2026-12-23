"""Erros do contrato de descoberta (0084): corpo plano `{code, field, message}`, sem eco da carga."""

from fastapi import Request
from fastapi.responses import JSONResponse


class DiscoveryError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, field: str | None = None,
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field = field
        self.retry_after_seconds = retry_after_seconds


def discovery_error_handler(_request: Request, error: DiscoveryError) -> JSONResponse:
    headers = {"Retry-After": str(error.retry_after_seconds)} if error.retry_after_seconds is not None else None
    return JSONResponse(
        status_code=error.status_code, headers=headers,
        content={"code": error.code, "field": error.field, "message": error.message},
    )


def disabled() -> DiscoveryError:
    return DiscoveryError(503, "disabled", "A descoberta de ofertas está desativada.")


def unauthenticated() -> DiscoveryError:
    return DiscoveryError(401, "unauthenticated", "Autenticação necessária.")


def forbidden() -> DiscoveryError:
    return DiscoveryError(403, "forbidden", "Sem permissão para enviar ofertas.")


def synthetic_forbidden() -> DiscoveryError:
    return DiscoveryError(
        403, "synthetic_forbidden", "Dados fictícios só são aceitos na demonstração local.", field="source",
    )


def rate_limited(retry_after_seconds: int) -> DiscoveryError:
    return DiscoveryError(
        429, "rate_limited", "Limite de requisições atingido. Tente novamente em instantes.",
        retry_after_seconds=retry_after_seconds,
    )


def payload_too_large(limit: int) -> DiscoveryError:
    return DiscoveryError(413, "payload_too_large", f"O lote ultrapassa o limite de {limit} bytes.")


def invalid_json() -> DiscoveryError:
    return DiscoveryError(400, "invalid_json", "O conteúdo enviado não é um JSON válido.")


MAX_FIELD_CHARS = 200


def invalid_field(field: str | None) -> DiscoveryError:
    # O nome do campo extra vem do cliente: o limite impede devolver um corpo de tamanho arbitrário.
    shown = field[:MAX_FIELD_CHARS] if field else field
    return DiscoveryError(422, "invalid_field", "Valor inválido ou ausente.", field=shown)


def unsupported_version() -> DiscoveryError:
    return DiscoveryError(422, "unsupported_version", "Versão de contrato não aceita.", field="version")


def execution_not_found() -> DiscoveryError:
    return DiscoveryError(404, "not_found", "Execução não encontrada.")


def run_conflict() -> DiscoveryError:
    return DiscoveryError(409, "run_conflict", "Esta execução já recebeu um lote diferente.", field="run_id")


def source_unavailable() -> DiscoveryError:
    return DiscoveryError(503, "source_unavailable", "A fonte de ofertas está temporariamente indisponível.")


def offer_not_found() -> DiscoveryError:
    return DiscoveryError(404, "not_found", "Oferta não encontrada.")


def offer_expired() -> DiscoveryError:
    return DiscoveryError(410, "expired", "Esta oferta já expirou.")


def invalid_cursor() -> DiscoveryError:
    return DiscoveryError(422, "invalid_cursor", "O cursor não é válido para esta consulta.", field="cursor")


def invalid_range() -> DiscoveryError:
    return DiscoveryError(422, "invalid_range", "O preço mínimo não pode superar o máximo.", field="min_price")
