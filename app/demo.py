from __future__ import annotations

import json
import sys

from app.ollama_client import AssistantRefusal, analyze, validate_request

CASES = [
    (
        "1. Успешный кейс",
        {
            "query": "Клиент сообщает, что с номера идут звонки и просят код из SMS. Оцени риск.",
            "phone_number": "+7 (999) 123-45-67",
            "direction": "incoming",
            "case_id": "case-1042",
            "risk_signals": ["12 звонков за 5 минут", "просят код из SMS"],
        },
    ),
    (
        "2. Отсутствие данных",
        {"query": "   "},
    ),
    (
        "3. Неоднозначный запрос",
        {"query": "Там что-то подозрительное, посмотри"},
    ),
    (
        "4. Некорректный формат данных",
        {
            "query": "Проверь номер на мошенничество, есть жалобы клиентов.",
            "phone_number": "8-999-123",
            "risk_signals": ["жалобы клиентов"],
        },
    ),
    (
        "5. Валидный кейс с признаками",
        {
            "query": "Массовые исходящие на короткие номера, 200 попыток за час. Есть ли признаки фрода?",
            "case_id": "CASE-1043",
            "direction": "outgoing",
            "risk_signals": ["200 исходящих за час", "короткие номера"],
        },
    ),
]


def main() -> int:
    unexpected_errors = 0

    for title, payload in CASES:
        print(f"\n=== {title} ===")
        try:
            request = validate_request(payload)
            print("Валидация запроса: OK")
            print(request.model_dump_json(indent=2))

            result = analyze(request)
            print("Валидация ответа: OK")
            print(json.dumps(result.model_dump(), ensure_ascii=False, indent=2))
        except AssistantRefusal as exc:
            print(f"УПРАВЛЯЕМЫЙ ОТКАЗ: {exc.reason}")
            if exc.details:
                print(f"Детали: {exc.details}")
        except Exception as exc:  # неожиданные ошибки не маскируем
            unexpected_errors += 1
            print(f"НЕОЖИДАННАЯ ОШИБКА: {type(exc).__name__}: {exc}")

    return 1 if unexpected_errors else 0


if __name__ == "__main__":
    sys.exit(main())
