# C4 Container Diagram — Worker Service

**Nível**: Container (C4 Nível 2)  
**Serviço**: `worker-service`  
**Atualizado**: 2026-03-13

---

```mermaid
C4Container
    title Container Diagram — Worker Service

    System_Ext(uploadService, "Upload Job Service", "Publica jobs na fila video_processing após upload do usuário")
    System_Ext(notifService, "Notification Service", "Consome fila notifications para envio de e-mails")

    Container_Boundary(workerBoundary, "worker-service") {
        Container(consumer, "Consumer Loop", "Python 3.11, aio-pika", "Consome fila 'video_processing' (durable); gerencia ACK/NACK, idempotência e retries com backoff exponencial")
        Container(processor, "Video Processor", "Python, FFmpeg", "Extrai frames do vídeo em intervalo configurável; gera arquivo ZIP com os frames")
        Container(jobUpdater, "Job Status Updater", "Python, SQLAlchemy", "Atualiza status do job (PROCESSING → DONE/FAILED) em transação atômica")
        Container(notifPublisher, "Notification Publisher", "aio-pika", "Publica evento {job_id, user_id, user_email, status} na fila notifications")
        Container(healthEndpoint, "Health Endpoint", "Python HTTP", "GET /health → {status: ok, service: worker-service}")
        Container(metricsServer, "Metrics Server", "prometheus-client", "Expõe /metrics na porta 8001: jobs_processed_total, processing_duration_seconds")
    }

    ContainerDb(postgres, "PostgreSQL", "PostgreSQL 15", "Tabela jobs (compartilhada com upload-job-service): atualiza status, zip_path, error_message")
    ContainerDb(volume, "Volume Storage", "Docker Volume", "Lê vídeos de /data/uploads; escreve ZIPs em /data/outputs")
    ContainerQueue(videoQueue, "RabbitMQ", "RabbitMQ 3", "Fila 'video_processing' (durable) — entrada do worker")
    ContainerQueue(notifQueue, "RabbitMQ", "RabbitMQ 3", "Fila 'notifications' (durable) — saída para notification-service")

    Rel(uploadService, videoQueue, "Publica {job_id, file_path, user_id}", "AMQP")
    Rel(consumer, videoQueue, "Consome fila video_processing", "AMQP")
    Rel(consumer, processor, "Delega extração de frames e geração de ZIP", "In-process")
    Rel(processor, volume, "Lê vídeo (.mp4) e escreve ZIP de frames", "Filesystem")
    Rel(consumer, jobUpdater, "Atualiza status do job (PROCESSING/DONE/FAILED)", "In-process")
    Rel(jobUpdater, postgres, "UPDATE jobs SET status=?, zip_path=? WHERE id=?", "PostgreSQL protocol")
    Rel(consumer, notifPublisher, "Publica evento de conclusão/falha", "In-process")
    Rel(notifPublisher, notifQueue, "Publica {job_id, user_id, user_email, status}", "AMQP")
    Rel(notifService, notifQueue, "Consome fila notifications", "AMQP")
```

---

## Elementos

| Elemento | Tipo | Tecnologia | Responsabilidade |
|----------|------|-----------|-----------------|
| Consumer Loop | Container | Python + aio-pika | Consume AMQP, idempotência, retries, ACK/NACK |
| Video Processor | Container | Python + FFmpeg | Extração de frames e geração de ZIP |
| Job Status Updater | Container | SQLAlchemy | UPDATE atômico de status no PostgreSQL |
| Notification Publisher | Container | aio-pika | Publica evento pós-processamento na fila notifications |
| Health Endpoint | Container | Python HTTP | `/health` liveness probe |
| Metrics Server | Container | prometheus-client | `/metrics` porta 8001 |
| PostgreSQL | ContainerDb | PostgreSQL 15 | Fonte de verdade compartilhada para estado dos jobs |
| Volume Storage | ContainerDb | Docker Volume | Binários compartilhados com upload-job-service |
| Fila video_processing | ContainerQueue | RabbitMQ 3 | Entrada do worker (durable) |
| Fila notifications | ContainerQueue | RabbitMQ 3 | Saída para notification-service (durable) |

## Decisões de design

- Idempotência: se `job.status == DONE/FAILED`, consumer descarta sem reprocessar (`basic_ack`) — impede duplicação de ZIPs
- UPDATE de status como transação atômica (Princípio VI da constituição)
- `user_email` incluído na mensagem `notifications` via query em tabela `users` antes da publicação
