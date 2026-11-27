"""Persistência: versões da configuração, estado dos equipamentos e relatório JSON."""
import json
from datetime import datetime
from pathlib import Path


def load_latest(backup_dir: str, name: str) -> str | None:
    """Devolve a última versão salva do equipamento (ou None se for o primeiro backup)."""
    files = sorted((Path(backup_dir) / name).glob("*.cfg"))
    return files[-1].read_text(encoding="utf-8") if files else None


def save_backup(backup_dir: str, name: str, content: str, retention: int) -> Path:
    """Salva uma nova versão (backups/<nome>/AAAAmmdd-HHMMSS.cfg) e aplica a retenção."""
    folder = Path(backup_dir) / name
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}.cfg"
    path.write_text(content, encoding="utf-8")

    # Retenção: apaga as versões mais antigas além do limite
    for old in sorted(folder.glob("*.cfg"))[:-retention]:
        old.unlink()
    return path


def load_state(data_dir: str) -> dict:
    """Estado de cada equipamento na última execução ("ok" ou "error")."""
    try:
        return json.loads((Path(data_dir) / "state.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_state(data_dir: str, state: dict) -> None:
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    (Path(data_dir) / "state.json").write_text(json.dumps(state, indent=2), encoding="utf-8")


def write_report(data_dir: str, results: list[dict]) -> Path:
    """Gera o artefato data/last_run.json com o resultado da execução."""
    summary: dict[str, int] = {}
    for r in results:
        summary[r["status"]] = summary.get(r["status"], 0) + 1
    report = {"run_at": datetime.now().isoformat(timespec="seconds"),
              "summary": summary, "results": results}
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    path = Path(data_dir) / "last_run.json"
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
