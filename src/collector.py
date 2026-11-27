"""Coleta a configuração do equipamento via SSH (Netmiko), com retentativas."""
import logging
import time

from netmiko import ConnectHandler
from netmiko.exceptions import NetmikoAuthenticationException, NetmikoTimeoutException
from paramiko.ssh_exception import SSHException

log = logging.getLogger(__name__)


class CollectError(Exception):
    """Falha ao coletar a configuração de um equipamento."""


def fetch_config(device: dict, retries: int = 3, delay: int = 5) -> str:
    """Conecta por SSH, executa o comando e devolve a saída (texto da configuração)."""
    params = {
        "device_type": device["device_type"],
        "host": device["host"],
        "port": device.get("port", 22),
        "username": device["username"],
        "password": device["password"],
        "conn_timeout": 10,   # tempo máximo para abrir a conexão TCP
        "auth_timeout": 10,   # tempo máximo para autenticar
        "banner_timeout": 10,
    }
    if device.get("secret"):
        params["secret"] = device["secret"]

    last_error = None
    for attempt in range(1, retries + 1):
        try:
            with ConnectHandler(**params) as conn:  # fecha a sessão automaticamente
                if params.get("secret"):
                    conn.enable()
                output = conn.send_command(device["command"], read_timeout=30)
            if not output.strip():
                raise CollectError("o equipamento devolveu uma saída vazia")
            return output

        except NetmikoAuthenticationException as exc:
            # Senha errada não se resolve tentando de novo (e pode bloquear a conta)
            raise CollectError(f"falha de autenticação: {exc}") from exc

        except (NetmikoTimeoutException, SSHException, OSError) as exc:
            # Timeout, host fora do ar, conexão recusada... vale tentar novamente
            last_error = exc
            log.warning("%s: tentativa %d/%d falhou (%s)",
                        device["name"], attempt, retries, type(exc).__name__)
            if attempt < retries:
                time.sleep(delay * attempt)  # espera crescente: 5s, 10s...

    raise CollectError(f"sem resposta após {retries} tentativas ({type(last_error).__name__})")
