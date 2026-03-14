# Sequence Diagrams — Worker Service

**Serviço**: `worker-service`  
**Cobertura**: Happy path P1 + erros críticos + idempotência  
**Atualizado**: 2026-03-13

---

## Fluxo 1 — Happy Path: Processamento bem-sucedido (US1)

```mermaid
sequenceDiagram
    autonumber
    participant MQ as RabbitMQ<br/>(video_processing)
    participant Consumer as Consumer Loop
    participant Processor as Video Processor
    participant Volume as Volume Storage
    participant DB as PostgreSQL
    participant Publisher as Notification Publisher
    participant NotifMQ as RabbitMQ<br/>(notifications)

    MQ->>Consumer: Entrega mensagem {job_id, file_path, user_id}
    Consumer->>DB: SELECT status FROM jobs WHERE id = job_id
    DB-->>Consumer: status = PENDING
    Consumer->>DB: UPDATE jobs SET status = PROCESSING WHERE id = job_id
    DB-->>Consumer: OK
    Consumer->>Processor: process_video(file_path, job_id)
    Processor->>Volume: Lê vídeo em /data/uploads/{job_id}.mp4
    Volume-->>Processor: stream de vídeo
    Processor->>Processor: Extrai frames com FFmpeg (intervalo configurável)
    Processor->>Volume: Escreve ZIP em /data/outputs/{job_id}.zip
    Volume-->>Processor: OK
    Processor-->>Consumer: zip_path (/data/outputs/{job_id}.zip)
    Consumer->>DB: UPDATE jobs SET status=DONE, zip_path=? WHERE id=job_id (transação atômica)
    DB-->>Consumer: OK
    Consumer->>DB: SELECT user_email FROM users WHERE id = user_id
    DB-->>Consumer: user_email
    Consumer->>Publisher: publish({job_id, user_id, user_email, status=DONE})
    Publisher->>NotifMQ: Publica mensagem (durable)
    NotifMQ-->>Publisher: confirmed
    Consumer->>MQ: basic_ack()
```

---

## Fluxo 2 — Erro: Falha no processamento com retry esgotado (US2)

```mermaid
sequenceDiagram
    autonumber
    participant MQ as RabbitMQ<br/>(video_processing)
    participant Consumer as Consumer Loop
    participant Processor as Video Processor
    participant DB as PostgreSQL
    participant Publisher as Notification Publisher
    participant NotifMQ as RabbitMQ<br/>(notifications)

    MQ->>Consumer: Entrega mensagem {job_id, file_path, user_id}
    Consumer->>DB: SELECT status FROM jobs WHERE id = job_id
    DB-->>Consumer: status = PENDING
    Consumer->>DB: UPDATE jobs SET status = PROCESSING WHERE id = job_id

    loop Até MAX_RETRIES
        Consumer->>Processor: process_video(file_path, job_id)
        Processor-->>Consumer: ProcessingError (FFmpeg falhou / arquivo corrompido)
        Note over Consumer: log: {event: "processing_failed", attempt: N, job_id}
    end

    Note over Consumer: MAX_RETRIES atingido
    Consumer->>DB: UPDATE jobs SET status=FAILED, error_message=? WHERE id=job_id (transação atômica)
    DB-->>Consumer: OK
    Consumer->>DB: SELECT user_email FROM users WHERE id = user_id
    DB-->>Consumer: user_email
    Consumer->>Publisher: publish({job_id, user_id, user_email, status=ERROR, error_message})
    Publisher->>NotifMQ: Publica mensagem de erro (durable)
    NotifMQ-->>Publisher: confirmed
    Consumer->>MQ: basic_nack(requeue=False)
```

---

## Fluxo 3 — Idempotência: Job já finalizado recebido novamente

```mermaid
sequenceDiagram
    autonumber
    participant MQ as RabbitMQ<br/>(video_processing)
    participant Consumer as Consumer Loop
    participant DB as PostgreSQL

    MQ->>Consumer: Entrega mensagem duplicada {job_id, file_path, user_id}
    Consumer->>DB: SELECT status FROM jobs WHERE id = job_id
    DB-->>Consumer: status = DONE (ou FAILED)
    Note over Consumer: Job já finalizado — descarta sem reprocessar<br/>log: {event: "job_already_processed", job_id, status}
    Consumer->>MQ: basic_ack()
    Note over Consumer: Nenhum arquivo gerado, nenhum UPDATE, nenhuma notificação publicada
```

---

## Resumo dos fluxos

| Fluxo | Trigger | Resultado final |
|-------|---------|----------------|
| Processamento bem-sucedido | Job PENDING + FFmpeg OK | Status DONE, ZIP criado, notificação DONE publicada, ack |
| Falha com retries esgotados | FFmpeg falha N vezes | Status FAILED, notificação ERROR publicada, nack(requeue=False) |
| Job já finalizado (duplicata) | Job com status DONE/FAILED | Sem reprocessamento, ack imediato |
