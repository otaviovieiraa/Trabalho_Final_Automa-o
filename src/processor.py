"""Transformação dos dados: mascarar segredos, normalizar, comparar (diff)."""
import difflib
import hashlib
import re

# Qualquer linha com essas palavras tem o restante da linha substituído.
# Assim o backup (e a notificação) nunca guardam senhas ou communities SNMP.
_SENSITIVE = re.compile(r"(?i)\b(password|secret|community|psk|token)(?=[\s=:]).*$", re.MULTILINE)

# Linhas que mudam a cada coleta e gerariam "falsas alterações"
_VOLATILE = re.compile(
    r"(?i)^(building configuration|current configuration|! last configuration change"
    r"|! nvram config last updated|!time:)"
)


def redact(text: str) -> str:
    """Substitui valores sensíveis por <REDACTED>."""
    return _SENSITIVE.sub(lambda m: f"{m.group(1)} <REDACTED>", text)


def normalize(text: str) -> str:
    """Remove linhas voláteis e espaços no fim das linhas para comparar de forma justa."""
    lines = [ln.rstrip() for ln in text.splitlines() if not _VOLATILE.match(ln.strip())]
    return "\n".join(lines).strip() + "\n"


def checksum(text: str) -> str:
    """Hash SHA-256 do conteúdo (identifica a versão da configuração)."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def make_diff(old: str, new: str) -> list[str]:
    """Diff unificado entre a configuração anterior e a atual."""
    return list(difflib.unified_diff(
        old.splitlines(), new.splitlines(),
        fromfile="anterior", tofile="atual", lineterm="", n=2,
    ))


def count_changes(diff_lines: list[str]) -> tuple[int, int]:
    """Conta linhas adicionadas e removidas (ignora os cabeçalhos +++ e ---)."""
    added = sum(1 for ln in diff_lines if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff_lines if ln.startswith("-") and not ln.startswith("---"))
    return added, removed
