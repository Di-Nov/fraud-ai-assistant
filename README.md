# ИИ-ассистент для выявления фрода

Аналитик задаёт вопрос по номеру/направлению, ассистент оценивает признаки мошенничества и возвращает структурированный черновик вывода.
План развития: RAG по схемам фрода, запросы к базе вызовов, черновик отчёта.

## Модель и запуск

- Ollama `0.40.25`; база `qwen2.5:3b` (ID `357c53fb659c`, Q4_K_M, 1.9 GB); роль `fraud-assistant:latest` (ID `b7be8fe28950`).
- Память: GTX 1650 4 GB + RAM 4.8 GB → 3B Q4 помещается; Gemma 4 e2b (4.3 GB) — нет.
- Способ: `POST http://127.0.0.1:11434/api/chat`, `stream=false`, JSON Schema в `format`, таймаут 90 с (connect 5 с).

```bash
sudo apt-get update && sudo apt-get install -y zstd
curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen2.5:3b
ollama create fraud-assistant -f Modelfile
poetry install
poetry run python -m app.demo   # exit code 0
```

Если сервер не запущен: `sudo systemctl start ollama` (или `ollama serve`).

## Файлы

- `Modelfile` — роль: `temperature 0.2`, `top_p 0.9`, `num_ctx 4096`, `num_predict 400`, SYSTEM «только JSON, не выдумывать».
- `app/schemas.py` — Pydantic: `AnalysisRequest` (5 полей: `query`, `phone_number`, `direction`, `case_id`, `risk_signals`) и `AnalysisResult` (`verdict`, `risk_score` 0–100, `signs`, `summary`, `needs_human_review`).
- `app/ollama_client.py` — HTTP-вызов с таймаутом; ошибки → `AssistantRefusal`.
- `app/demo.py` — 5 проверок.

## 5 проверок

| # | Вход | Результат |
|---|---|---|
| 1 | телефон `+7 (999) 123-45-67`, incoming, `case-1042`, 2 признака | OK → `+79991234567`, JSON получен |
| 2 | `query = "   "` | отказ: query слишком короткий |
| 3 | «Там что-то подозрительное, посмотри» без данных | отказ: недостаточно данных |
| 4 | телефон `8-999-123` | отказ: формат E.164 |
| 5 | `CASE-1043`, outgoing, 2 признака | OK, JSON получен |

Пример успеха и отказа:

```text
Валидация запроса: OK
Валидация ответа: OK
{"verdict": "suspicious", "risk_score": 60, "signs": ["12 звонков за 5 минут", "просят код из SMS"], "summary": "...", "needs_human_review": true}

УПРАВЛЯЕМЫЙ ОТКАЗ: запрос не прошёл валидацию
Детали: query: Value error, query слишком короткий: опишите ситуацию (минимум 8 символов)
```

## Проблема запуска и диагностика

Симптом (Ollama остановлена): `УПРАВЛЯЕМЫЙ ОТКАЗ: не удалось подключиться к Ollama` / `ConnectError: Connection refused`.

```bash
curl -sS http://127.0.0.1:11434/api/version   # Failed to connect
systemctl is-active ollama                    # inactive
journalctl -u ollama -n 5 --no-pager          # Stopped ollama.service
sudo systemctl start ollama && curl -s http://127.0.0.1:11434/api/version
```

При установке `ERROR: This version requires zstd` → `sudo apt-get install -y zstd`.

## Ограничения

3B-модель может ошибаться в тексте и пропускать `signs`; ответ — черновик для специалиста, не юридическое заключение.
