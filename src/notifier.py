"""Envio de notificações para um Webhook do Discord (HTTPS + JSON) e formatação dos alertas."""
import logging
import time
from datetime import datetime, timezone

import requests

log = logging.getLogger(__name__)

MAX_DIFF_CHARS = 1500  # o texto de um embed do Discord aceita até 4096 caracteres

# Cores das barras laterais dos alertas (formato hexadecimal do Discord)
COLORS = {"info": 0x3498DB, "ok": 0x2ECC71, "warn": 0xF1C40F, "error": 0xE74C3C}


def send_discord(webhook_url: str, embed: dict, retries: int = 3) -> bool:
    """Envia o alerta ao webhook. Retorna True/False e nunca derruba a automação."""
    payload = {"username": "NetConfig Backup", "embeds": [embed]}

    for attempt in range(1, retries + 1):
        try:
            resp = requests.post(webhook_url, json=payload, timeout=10)

            if resp.status_code in (200, 204):   # o Discord responde 204 em caso de sucesso
                return True

            if resp.status_code == 429:           # limite de requisições: espera e tenta de novo
                try:
                    wait = float(resp.json().get("retry_after", 2))
                except ValueError:
                    wait = 2.0
                log.warning("Discord pediu para aguardar %.1fs (rate limit)", wait)
                time.sleep(min(wait, 10))
                continue

            # Outros 4xx = erro nosso (webhook apagado/URL inválida): repetir não adianta
            if 400 <= resp.status_code < 500:
                log.error("Discord recusou a mensagem (HTTP %s): %s",
                          resp.status_code, resp.text[:200])
                return False

            log.warning("Discord HTTP %s (tentativa %d/%d)", resp.status_code, attempt, retries)

        except requests.RequestException as exc:
            # Atenção: logamos só o TIPO do erro. A mensagem completa da exceção
            # contém a URL, e a URL do webhook funciona como uma senha.
            log.warning("Falha de rede ao falar com o Discord: %s (tentativa %d/%d)",
                        type(exc).__name__, attempt, retries)
        time.sleep(2 * attempt)
    return False


def _embed(title: str, color: int, name: str, host: str,
           fields: list[dict] | None = None, description: str | None = None) -> dict:
    """Monta o JSON de um 'embed' (cartão formatado do Discord)."""
    embed = {
        "title": title,
        "color": color,
        "fields": [{"name": "Equipamento", "value": f"{name} ({host})", "inline": True}]
                  + (fields or []),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    if description:
        embed["description"] = description
    return embed


def msg_baseline(name: str, host: str, lines: int) -> dict:
    return _embed("✅ Primeiro backup realizado", COLORS["ok"], name, host,
                  [{"name": "Linhas", "value": str(lines), "inline": True}])


def msg_change(name: str, host: str, added: int, removed: int, diff_lines: list[str]) -> dict:
    diff_text = "\n".join(diff_lines).replace("```", "'''")  # evita quebrar o bloco de código
    if len(diff_text) > MAX_DIFF_CHARS:
        diff_text = diff_text[:MAX_DIFF_CHARS] + "\n... (diff truncado)"
    return _embed("⚠️ Configuração alterada", COLORS["warn"], name, host,
                  [{"name": "Mudanças", "value": f"+{added} / -{removed} linhas", "inline": True}],
                  description=f"```diff\n{diff_text}\n```")  # ```diff colore + e - no Discord


def msg_error(name: str, host: str, detail: str) -> dict:
    return _embed("🔴 Falha no backup", COLORS["error"], name, host,
                  [{"name": "Motivo", "value": detail[:500], "inline": False}])


def msg_recovered(name: str, host: str) -> dict:
    return _embed("🟢 Equipamento voltou a responder", COLORS["ok"], name, host)
