import hashlib
import secrets

import bcrypt

_BCRYPT_ROUNDS = 12


def _password_digest(password: str) -> bytes:
    """SHA-256 da senha em UTF-8: 32 bytes cabem no limite de 72 do bcrypt (spec 0082)."""
    return hashlib.sha256(password.encode("utf-8")).digest()


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Senha muito curta")
    digest = _password_digest(password)
    return bcrypt.hashpw(digest, bcrypt.gensalt(rounds=_BCRYPT_ROUNDS)).decode("ascii")


def verify_password(password: str, stored: str) -> bool:
    try:
        return bcrypt.checkpw(_password_digest(password), stored.encode("ascii"))
    except (ValueError, TypeError):
        return False


# Hash fictício com os mesmos parâmetros bcrypt, calculado uma vez na importação. Toda falha
# de credencial (e-mail sem conta, campo acima do máximo) verifica contra ele: o tempo de
# resposta não revela se a conta existe.
DUMMY_PASSWORD_HASH = hash_password(secrets.token_urlsafe(32))
# Senha curta fixa para campos acima do máximo: o trabalho não cresce com o tamanho enviado.
DUMMY_PASSWORD = "senha-ficticia"  # gitleaks:allow (valor fictício intencional)
