# 🔐 NetConfig Backup

Automação em Python que faz **backup diário das configurações de roteadores e switches via SSH**, compara com a versão anterior e **avisa no Discord apenas quando algo mudou** (mostrando exatamente o que mudou).

> Projeto Final da disciplina **Automação e Programabilidade em Redes** — UniSenac Campus Pelotas
> Autor(es): Otávio Vieira · Professor: Prof. Me. Wagner Loch

---

## 1. Sobre o Projeto e Problema Resolvido

**A dor:** em redes pequenas e médias, a configuração dos equipamentos costuma ser salva "na mão", quando alguém lembra. Quando um equipamento queima, é resetado ou alguém altera uma rota sem avisar, não existe backup recente nem histórico de *o que* mudou e *quando*.

**A solução:** uma rotina autônoma que:

- coleta a configuração de todos os equipamentos do inventário;
- **mascara senhas e communities SNMP** antes de salvar (o backup e o alerta nunca vazam segredos);
- guarda uma **versão com data/hora** por equipamento (com retenção configurável);
- detecta **mudanças não planejadas** e envia o *diff* no Discord;
- avisa quando um equipamento **para de responder** e quando **volta** (sem spam a cada execução).

**Ganho prático:** backup sem esforço humano, histórico versionado e visibilidade imediata de alterações de configuração (auditoria básica).

---

## 2. Arquitetura e Fluxo de Funcionamento

```mermaid
flowchart LR
    A[⏰ Gatilho<br/>Agendamento diário<br/>ou a cada N min] --> B[inventory.yaml<br/>equipamentos]
    B --> C[🔌 SSH / Netmiko<br/>coleta a config]
    C -->|falha| E[🔴 Alerta de erro<br/>só na transição]
    C -->|ok| D[⚙️ Processamento<br/>mascarar segredos<br/>normalizar · SHA-256 · diff]
    D -->|igual| F[Sem ação<br/>log apenas]
    D -->|diferente| G[💾 Salva nova versão<br/>backups/equip/data.cfg]
    G --> H[📲 Webhook do Discord<br/>HTTPS + JSON]
    D --> I[📄 data/last_run.json<br/>relatório da execução]
```

**Caminho dos dados (Gatilho → Processamento → Saída):**

| Etapa | O que acontece | Arquivo |
|---|---|---|
| Gatilho | `schedule` dispara a rodada (diária ou a cada N minutos) | `src/main.py` |
| Entrada | Lê o inventário YAML e resolve credenciais via variáveis de ambiente | `src/config.py` |
| Coleta | SSH com timeout e retentativas (Netmiko) | `src/collector.py` |
| Processamento | Mascara segredos, normaliza, calcula hash e diff | `src/processor.py` |
| Persistência | Versões `.cfg`, estado dos equipamentos e relatório JSON | `src/storage.py` |
| Saída | Alerta formatado (embed) no Discord | `src/notifier.py` |

### Como os 6 requisitos da disciplina são atendidos

| # | Requisito | Onde |
|---|---|---|
| 1 | Motor de automação em Python | todo o projeto (`src/`) |
| 2 | ≥ 2 serviços/protocolos | **SSH** (equipamentos) + **HTTPS/REST** (Webhook do Discord) |
| 3 | Dados estruturados + lógica | YAML (inventário), JSON (payload do Discord e `last_run.json`), `if/else`, regex, diff, hash |
| 4 | Credenciais seguras | `.env` + `inventory.yaml` guarda só o *nome* da variável; `.env` no `.gitignore` |
| 5 | Gatilho + saída concreta | Cron/schedule → alerta no Discord + arquivo versionado + relatório JSON |
| 6 | Tratamento de erros | `try/except` por tipo de erro, timeouts, retry com espera crescente, validação de `status_code`, isolamento por equipamento |

---

## 3. Tecnologias e APIs Utilizadas

- **Python 3.12**
- **Netmiko / Paramiko** — SSH multivendor (Cisco, MikroTik, Huawei, Linux…)
- **PyYAML** — inventário de equipamentos
- **Requests** — chamadas HTTPS ao **Webhook do Discord** (sem necessidade de bot)
- **python-dotenv** — variáveis de ambiente
- **schedule** — agendamento (gatilho)
- **difflib / hashlib / re** (biblioteca padrão) — diff, SHA-256 e mascaramento
- **Docker e Docker Compose** — execução e laboratório (container Linux com SSH simulando um roteador)
- **pytest** — testes

---

## 4. Pré-requisitos e Como Executar

### Pré-requisitos
- Docker + Docker Compose **ou** Python 3.10+
- Um **webhook do Discord** (não precisa de bot): no seu servidor, abra *Editar canal → Integrações → Webhooks → Novo Webhook → Copiar URL do Webhook*.

### Opção A — Docker (recomendada, já sobe um roteador de laboratório)

```bash
git clone https://github.com/otaviovieiraa/Trabalho_Final_Automa-o.git
cd netconfig-backup

cp .env.example .env
# edite o .env: DISCORD_WEBHOOK_URL e LAB_PASS

# para a demo, rode a cada 1 minuto (no .env):  BACKUP_INTERVAL_MINUTES=1

docker compose up -d --build
docker compose logs -f netbackup
```

### Opção B — Python local (para backup de equipamentos reais)

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # preencha os valores
# edite o inventory.yaml com seus equipamentos

python -m src.main --once    # executa uma vez e sai
python -m src.main           # fica rodando conforme o agendamento
```

### Adicionando um equipamento real
No `inventory.yaml`, inclua o equipamento e defina no `.env` as variáveis citadas em `user_env` / `pass_env`:

```yaml
- name: sw-core
  host: 192.168.1.2
  device_type: cisco_ios        # ver tipos suportados na doc do Netmiko
  command: show running-config
  user_env: CORE_USER
  pass_env: CORE_PASS
  secret_env: CORE_ENABLE       # opcional (enable)
```

### Testes

```bash
pip install pytest
python -m pytest -q
```

### Estrutura do repositório

```
.
├── src/                  # código-fonte da automação
├── lab/                  # "roteador" de laboratório (container Linux + SSH)
├── tests/                # testes automatizados
├── docs/                 # roteiro da apresentação
├── backups/              # versões das configurações (gerado, fora do Git)
├── data/                 # estado, relatório e logs (gerado, fora do Git)
├── inventory.yaml        # inventário (sem senhas)
├── .env.example          # modelo das variáveis de ambiente
├── Dockerfile · docker-compose.yml · requirements.txt
```

---

## 5. Demonstração (Resultados)

Para reproduzir a demo com o laboratório Docker:

```bash
# 1) Primeira execução: gera o backup-base e avisa no Discord
docker compose up -d --build

# 2) Simule uma alteração não planejada no "roteador"
docker exec lab-router sh -c "echo 'ip route 10.9.9.0 255.255.255.0 192.168.0.9' >> /etc/router.conf"

# 3) Force uma nova rodada (ou aguarde o agendamento)
docker compose restart netbackup

# 4) Simule uma queda do equipamento
docker stop lab-router        # alerta 🔴 (uma única vez)
docker start lab-router       # alerta 🟢 de recuperação
```

Exemplo do alerta recebido no Discord (cartão com o diff colorido):

```
⚠️ Configuração alterada   |   Equipamento: lab-router (lab-router)   |   Mudanças: +1 / -0 linhas

--- anterior
+++ atual
@@ -16,3 +16,4 @@
 ntp server 200.160.0.8
 !
 end
+ip route 10.9.9.0 255.255.255.0 192.168.0.9
```

> 📸 **Adicione aqui as capturas de tela reais** (salve em `docs/img/`):
>
> `![Alerta no Discord](docs/img/alerta-discord.png)`
> `![Log de execução](docs/img/log.png)`
> `![Pasta de backups](docs/img/backups.png)`

Artefatos gerados a cada execução: `backups/<equipamento>/*.cfg`, `data/last_run.json` e `data/netbackup.log`.

---

## 6. Melhorias Futuras (Roadmap)

1. **Versionamento em Git** — commitar cada mudança de configuração automaticamente em um repositório privado, com histórico navegável.
2. **Orquestração com n8n** — expor um webhook para disparar o backup sob demanda e integrar com outros canais (Telegram/Slack/e-mail), em abordagem híbrida com este script.
3. **Dashboard e restauração** — painel com o status dos equipamentos e comando para restaurar (push) uma versão anterior da configuração.

---

## 🔒 Segurança

- Nenhuma credencial no código: tudo via `.env` (ignorado pelo Git).
- Senhas, secrets e communities SNMP são **mascarados antes de gravar e de notificar**.
- Logs não registram a URL do webhook (ela funciona como uma senha).
- Autenticação SSH com falha **não** é repetida (evita bloqueio de conta).

## Licença
Projeto acadêmico, uso livre para fins educacionais.
