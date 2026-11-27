"""Carrega configurações (.env) e o inventário de equipamentos (YAML)."""
import os

import yaml
from dotenv import load_dotenv

# Campos obrigatórios de cada equipamento no inventory.yaml
REQUIRED_FIELDS = ("name", "host", "device_type", "command", "user_env", "pass_env")


class ConfigError(Exception):
    """Erro de configuração (variável ausente, YAML inválido etc.)."""


def load_settings() -> dict:
    """Lê as variáveis de ambiente. Tudo vem do .env, nada fica no código."""
    load_dotenv()  # carrega o arquivo .env para os.environ (se existir)

    settings = {
        "discord_webhook_url": os.getenv("DISCORD_WEBHOOK_URL", ""),
        "inventory": os.getenv("INVENTORY_FILE", "inventory.yaml"),
        "backup_dir": os.getenv("BACKUP_DIR", "backups"),
        "data_dir": os.getenv("DATA_DIR", "data"),
        "schedule_time": os.getenv("BACKUP_TIME", "02:00"),
        "interval_minutes": int(os.getenv("BACKUP_INTERVAL_MINUTES", "0")),
        "retention": int(os.getenv("BACKUP_RETENTION", "30")),
        "run_on_start": os.getenv("RUN_ON_START", "true").lower() == "true",
    }

    # Falha rápido: sem webhook configurado a automação não teria saída.
    url = settings["discord_webhook_url"]
    if not url:
        raise ConfigError("Defina DISCORD_WEBHOOK_URL no .env")
    if not url.startswith(("https://discord.com/api/webhooks/",
                           "https://discordapp.com/api/webhooks/")):
        raise ConfigError("DISCORD_WEBHOOK_URL inválida: deve começar com "
                          "https://discord.com/api/webhooks/")
    return settings


def load_inventory(path: str) -> list[dict]:
    """Lê o YAML, valida os campos e resolve as credenciais via variáveis de ambiente."""
    try:
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"Não foi possível ler o inventário '{path}': {exc}") from exc

    devices = (data or {}).get("devices")
    if not devices:
        raise ConfigError("O inventário não possui a chave 'devices' com itens.")

    for dev in devices:
        # Validação: todos os campos obrigatórios precisam existir
        missing = [field for field in REQUIRED_FIELDS if field not in dev]
        if missing:
            raise ConfigError(f"Equipamento {dev.get('name', '?')}: faltam campos {missing}")

        # Resolve as credenciais a partir do NOME da variável de ambiente
        dev["username"] = os.getenv(dev["user_env"])
        dev["password"] = os.getenv(dev["pass_env"])
        if not dev["username"] or not dev["password"]:
            raise ConfigError(
                f"Variáveis {dev['user_env']}/{dev['pass_env']} não definidas "
                f"(equipamento {dev['name']})"
            )
        # Senha de enable é opcional
        if dev.get("secret_env"):
            dev["secret"] = os.getenv(dev["secret_env"], "")
    return devices
