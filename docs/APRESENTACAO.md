# Roteiro do Pitch (5 minutos)

## 1. O Problema (1 min)
- "Configuração de roteador/switch normalmente é salva na mão, quando alguém lembra."
- Se o equipamento queima ou alguém altera algo sem avisar, não há backup recente nem histórico.
- Minha automação faz o backup sozinha e **avisa o que mudou**.

## 2. A Arquitetura (1 min) — mostrar o GitHub
- Abrir o README (diagrama Mermaid) e a pasta `src/`.
- Falar: **Gatilho** (`schedule`) → **SSH** (Netmiko) → **Processamento** (mascarar, normalizar, SHA-256, diff) → **Discord** (HTTPS/JSON).
- Dois protocolos: **SSH** e **HTTPS**. Credenciais no `.env`; o YAML só guarda o nome da variável.

## 3. Live Demo (2 min)
1. Mostrar o Discord aberto e `docker compose logs -f netbackup`.
2. Alterar o equipamento:
   `docker exec lab-router sh -c "echo 'ip route 10.9.9.0 255.255.255.0 192.168.0.9' >> /etc/router.conf"`
3. Disparar: `docker compose restart netbackup` (ou `python -m src.main --once`).
4. Mostrar o alerta com o diff, a nova versão em `backups/` e o `data/last_run.json`.
5. (Se der tempo) `docker stop lab-router` → alerta 🔴 → `docker start lab-router` → alerta 🟢.

## 4. Perguntas e Feedback (1 min) — respostas prontas
- **Por que mascarar os segredos?** Backup e Discord não podem virar vazamento de senha. (`processor.redact`)
- **Por que não repetir erro de autenticação?** Evita bloquear a conta do equipamento. (`collector.py`)
- **Por que só avisa na transição de erro?** Para não gerar spam a cada execução. (`main.process_device` + `state.json`)
- **Por que normalizar antes do diff?** Linhas como "Building configuration" mudam sempre e gerariam falsos alertas.
- **O que acontece se o Discord cair?** `send_discord` tenta 3 vezes (respeitando o rate limit 429), loga o erro e a automação continua.
- **Como evita expor o webhook?** `.env` no `.gitignore` e logs sem a URL do webhook.

## Ajustes ao vivo que o professor pode pedir (saiba onde mexer)
| Pedido | Onde |
|---|---|
| Mudar o intervalo/horário | `.env`: `BACKUP_INTERVAL_MINUTES` / `BACKUP_TIME` |
| Mascarar mais uma palavra (ex.: `key`) | `src/processor.py`, regex `_SENSITIVE` |
| Ignorar mais uma linha volátil | `src/processor.py`, regex `_VOLATILE` |
| Mudar o texto/ícone do alerta | `src/notifier.py`, funções `msg_*` |
| Aumentar/diminuir tentativas ou timeouts | `src/collector.py`, parâmetros `retries`, `delay`, `conn_timeout` |
| Adicionar outro equipamento | `inventory.yaml` + variáveis no `.env` |
| Mudar quantas versões guarda | `.env`: `BACKUP_RETENTION` |

## Checklist antes de apresentar
- [ ] `.env` preenchido e **fora do Git** (confira com `git status`)
- [ ] Webhook do Discord criado e canal aberto na tela
- [ ] `docker compose up -d --build` funcionando antes da hora
- [ ] Prints reais adicionados no README (seção 5)
- [ ] Repositório público e README renderizando o diagrama
- [ ] Você consegue explicar cada arquivo de `src/` linha por linha
