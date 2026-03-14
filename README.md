# Worker Service

Microsserviço long-running que consome a fila `video.processing` (RabbitMQ), processa vídeos extraindo frames com OpenCV, gera um `frames.zip` e persiste o resultado no storage compartilhado. Atualiza o status do job no PostgreSQL e publica um evento na fila `notifications` para disparo de e-mail.

## Responsabilidades

- Consumir mensagens de `video.processing` (durable, DLX configurado)
- Extrair frames do vídeo (`FRAMES_PER_SECOND` frames/s via OpenCV)
- Empacotar frames como `frame_0001.jpg ... frame_NNNN.jpg` em `frames.zip`
- Atualizar status do job: `PENDING → PROCESSING → DONE | ERROR`
- Resolver `user_email` via tabela `users` do PostgreSQL
- Publicar evento na fila `notifications` com `{job_id, user_id, user_email, status}`
- Expor métricas Prometheus em `GET :$METRICS_PORT/metrics`

## Variáveis de Ambiente

| Variável | Default | Descrição |
|---|---|---|
| `DATABASE_URL` | — | PostgreSQL connection string |
| `RABBITMQ_URL` | `amqp://guest:guest@localhost:5672/` | URL do broker |
| `STORAGE_PATH` | `/data/videos` | Raiz do volume de storage |
| `FRAMES_PER_SECOND` | `1` | Frames capturados por segundo de vídeo |
| `WORKER_TIMEOUT_SECONDS` | `120` | Timeout máximo de processamento por job |
| `LOG_LEVEL` | `INFO` | Nível de log (DEBUG, INFO, WARNING, ERROR) |
| `METRICS_PORT` | `8001` | Porta HTTP para Prometheus |

Copie `.env.example` para `.env` e ajuste os valores.

## Dependências Externas

- **PostgreSQL**: tabelas `jobs` e `users` (schema compartilhado com upload-job-service)
- **RabbitMQ**: fila `video.processing` (consumida) e `notifications` (publicada)
- **Storage**: volume Docker `video_storage` montado em `STORAGE_PATH`

## Rodando Localmente

```bash
# 1. Instalar dependências
pip install -r requirements.txt

# 2. Configurar variáveis
cp .env.example .env
# Editar .env com URLs locais

# 3. Executar
python -m src.main
```

## Executando Testes

```bash
# Rodar todos os testes unitários (sem infraestrutura)
pytest -m "not integration"

# Rodar com relatório de cobertura
make coverage

# Lint
make lint
```

## Docker

```bash
docker build -t worker-service .
docker run --env-file .env worker-service
```

## Cobertura

Gate de CI: **≥ 90%** de cobertura de código. O build falha caso a cobertura esteja abaixo do limite.

## Arquitetura

Diagramas Mermaid versionados junto ao serviço:

- [C4 Container Diagram](docs/architecture/c4-container.md) — visão estrutural dos containers e dependências externas
- [Sequence Diagrams](docs/architecture/sequence.md) — processamento bem-sucedido, falha com retry esgotado, idempotência
