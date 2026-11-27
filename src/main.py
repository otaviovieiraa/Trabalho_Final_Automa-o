"""Ponto de entrada: gatilho agendado -> coleta SSH -> processamento -> notificação."""
import argparse
import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import schedule

from src.collector import CollectError, fetch_config
from src.config import ConfigError, load_inventory, load_settings
from src.notifier import (msg_baseline, msg_change, msg_error, msg_recovered,
                          send_discord)
from src.processor import checksum, count_changes, make_diff, normalize, redact
from src.storage import (load_latest, load_state, save_backup, save_state,
                         write_report)

log = logging.getLogger("netbackup")


def notify(settings: dict, embed: dict) -> None:
    """Atalho: envia ao Discord e registra no log se não conseguir."""
    if not send_discord(settings["discord_webhook_url"], embed):
        log.error("Notificação NÃO enviada (veja os avisos acima).")


def process_device(device: dict, settings: dict, state: dict) -> dict:
    """Faz o backup de UM equipamento e decide se deve notificar."""
    name, host = device["name"], device["host"]

    # 1) Coleta via SSH
    try:
        raw = fetch_config(device)
    except CollectError as exc:
        log.error("%s: %s", name, exc)
        # Só avisa na TRANSIÇÃO ok -> erro (evita spam a cada execução)
        if state.get(name) != "error":
            notify(settings, msg_error(name, host, str(exc)))
        state[name] = "error"
        return {"device": name, "status": "error", "detail": str(exc)}

    # Se estava com erro e agora respondeu, avisa a recuperação
    if state.get(name) == "error":
        notify(settings, msg_recovered(name, host))
    state[name] = "ok"

    # 2) Processamento: mascara segredos e normaliza antes de comparar
    current = normalize(redact(raw))
    previous = load_latest(settings["backup_dir"], name)

    # 3) Decisão (if/else) e ação
    if previous is None:
        path = save_backup(settings["backup_dir"], name, current, settings["retention"])
        notify(settings, msg_baseline(name, host, len(current.splitlines())))
        log.info("%s: primeiro backup salvo em %s", name, path)
        return {"device": name, "status": "baseline", "sha256": checksum(current)}

    if checksum(current) == checksum(previous):
        log.info("%s: sem alterações", name)
        return {"device": name, "status": "unchanged", "sha256": checksum(current)}

    diff = make_diff(previous, current)
    added, removed = count_changes(diff)
    path = save_backup(settings["backup_dir"], name, current, settings["retention"])
    notify(settings, msg_change(name, host, added, removed, diff))
    log.info("%s: alteração detectada (+%d/-%d), salva em %s", name, added, removed, path)
    return {"device": name, "status": "changed", "added": added, "removed": removed,
            "sha256": checksum(current)}


def run_once(settings: dict) -> list[dict]:
    """Uma rodada completa de backup para todos os equipamentos do inventário."""
    devices = load_inventory(settings["inventory"])
    state = load_state(settings["data_dir"])
    results = []

    for device in devices:
        try:
            results.append(process_device(device, settings, state))
        except Exception:  # um bug em um equipamento não pode parar os demais
            log.exception("Erro inesperado em %s", device["name"])
            results.append({"device": device["name"], "status": "error",
                            "detail": "erro inesperado (veja o log)"})

    save_state(settings["data_dir"], state)
    report = write_report(settings["data_dir"], results)
    log.info("Rodada concluída. Relatório: %s", report)
    return results


def setup_logging(data_dir: str) -> None:
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    handlers = [logging.StreamHandler(sys.stdout),
                RotatingFileHandler(Path(data_dir) / "netbackup.log",
                                    maxBytes=1_000_000, backupCount=3, encoding="utf-8")]
    for h in handlers:
        h.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=handlers)


def main() -> int:
    parser = argparse.ArgumentParser(description="Backup automático de configurações de rede")
    parser.add_argument("--once", action="store_true",
                        help="executa uma vez e sai (útil para teste e demo)")
    args = parser.parse_args()

    try:
        settings = load_settings()
    except ConfigError as exc:
        print(f"Erro de configuração: {exc}", file=sys.stderr)
        return 2
    setup_logging(settings["data_dir"])

    if args.once:
        try:
            results = run_once(settings)
        except ConfigError as exc:
            log.error("Erro de configuração: %s", exc)
            return 2
        return 1 if any(r["status"] == "error" for r in results) else 0

    def job() -> None:
        try:
            run_once(settings)
        except Exception:
            log.exception("Rodada falhou; o agendador continua ativo")

    # Gatilho (trigger): agendamento temporal
    if settings["interval_minutes"] > 0:
        schedule.every(settings["interval_minutes"]).minutes.do(job)
        log.info("Agendado: a cada %d minuto(s)", settings["interval_minutes"])
    else:
        schedule.every().day.at(settings["schedule_time"]).do(job)
        log.info("Agendado: diariamente às %s", settings["schedule_time"])

    if settings["run_on_start"]:
        job()
    while True:
        schedule.run_pending()
        time.sleep(1)


if __name__ == "__main__":
    sys.exit(main())
