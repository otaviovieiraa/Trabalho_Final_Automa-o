"""Testes da lógica de processamento e do fluxo completo (sem rede, com mocks)."""
import json
from unittest.mock import MagicMock

from src import main as app
from src.collector import CollectError
from src import notifier
from src.processor import checksum, count_changes, make_diff, normalize, redact

CONFIG_A = "hostname R1\nenable secret 5 $1$abc\nsnmp-server community public RO\nip route 0.0.0.0 0.0.0.0 1.1.1.1\n"
CONFIG_B = CONFIG_A + "ip route 10.9.9.0 255.255.255.0 1.1.1.9\n"


def test_redact_mascara_segredos():
    out = redact(CONFIG_A)
    assert "$1$abc" not in out and "public" not in out
    assert "enable secret <REDACTED>" in out
    assert "hostname R1" in out


def test_normalize_remove_linhas_volateis():
    out = normalize("Building configuration...\nhostname R1   \n")
    assert out == "hostname R1\n"


def test_diff_e_contagem():
    diff = make_diff("a\nb\n", "a\nc\n")
    assert count_changes(diff) == (1, 1)
    assert checksum("x") != checksum("y")


def test_fluxo_completo(tmp_path, monkeypatch):
    inventory = tmp_path / "inv.yaml"
    inventory.write_text(
        "devices:\n  - {name: r1, host: 10.0.0.1, device_type: cisco_ios,"
        " command: show run, user_env: T_USER, pass_env: T_PASS}\n")
    monkeypatch.setenv("T_USER", "u")
    monkeypatch.setenv("T_PASS", "p")
    settings = {"inventory": str(inventory), "backup_dir": str(tmp_path / "bk"),
                "data_dir": str(tmp_path / "data"), "retention": 5,
                "discord_webhook_url": "https://discord.com/api/webhooks/1/x"}

    sent = []
    monkeypatch.setattr(app, "send_discord", lambda url, embed, **kw: sent.append(json.dumps(embed)) or True)

    def run(config=None, error=None):
        def fake_fetch(device):
            if error:
                raise CollectError(error)
            return config
        monkeypatch.setattr(app, "fetch_config", fake_fetch)
        return app.run_once(settings)[0]["status"]

    assert run(CONFIG_A) == "baseline"
    assert run(CONFIG_A) == "unchanged"
    assert run(CONFIG_B) == "changed"
    assert "10.9.9.0" in sent[-1] and "public" not in sent[-1]

    n = len(sent)
    assert run(error="timeout") == "error"   # notifica na transição
    assert run(error="timeout") == "error"   # NÃO notifica de novo
    assert len(sent) == n + 1
    assert run(CONFIG_B) == "unchanged"      # recuperou: avisa 1 vez
    assert len(sent) == n + 2

    report = json.loads((tmp_path / "data" / "last_run.json").read_text())
    assert report["summary"] == {"unchanged": 1}


def _resp(status, body=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = body or {}
    r.text = ""
    return r


def test_discord_sucesso_204(monkeypatch):
    monkeypatch.setattr(notifier.requests, "post", lambda *a, **k: _resp(204))
    assert notifier.send_discord("https://x", {"title": "t"}) is True


def test_discord_rate_limit_depois_sucesso(monkeypatch):
    respostas = iter([_resp(429, {"retry_after": 0}), _resp(204)])
    monkeypatch.setattr(notifier.requests, "post", lambda *a, **k: next(respostas))
    monkeypatch.setattr(notifier.time, "sleep", lambda s: None)
    assert notifier.send_discord("https://x", {"title": "t"}) is True


def test_discord_4xx_nao_repete(monkeypatch):
    chamadas = []
    monkeypatch.setattr(notifier.requests, "post", lambda *a, **k: chamadas.append(1) or _resp(404))
    assert notifier.send_discord("https://x", {"title": "t"}) is False
    assert len(chamadas) == 1


def test_discord_falha_de_rede_nao_vaza_url(monkeypatch, caplog):
    def boom(*a, **k):
        raise notifier.requests.ConnectionError("erro em https://discord.com/api/webhooks/1/SEGREDO")
    monkeypatch.setattr(notifier.requests, "post", boom)
    monkeypatch.setattr(notifier.time, "sleep", lambda s: None)
    assert notifier.send_discord("https://x", {"title": "t"}, retries=2) is False
    assert "SEGREDO" not in caplog.text


def test_embed_de_alteracao_tem_diff():
    e = notifier.msg_change("r1", "10.0.0.1", 1, 0, ["+ip route 10.9.9.0"])
    assert "```diff" in e["description"] and "10.9.9.0" in e["description"]
