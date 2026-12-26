# DECISIONS — HH Smart Filter

## AI-интеграция: что проверяли и почему выбрали «Скопировать для ИИ»

| Провайдер | Результат | Причина |
|---|---|---|
| DeepSeek API | ❌ 402 Insufficient Balance | платный, баланс 0 |
| GigaChat API Freemium | ❌ timeout | провайдер режет порт 9443 (ngw.devices.sberbank.ru) |
| Cloud.ru Foundation Models | ❌ 402 Insufficient balance | платно; грант для физлиц недоступен |
| OpenRouter / Groq / Gemini | ❌ 403 / 400 | блок по региону, нужен прокси |
| GitHub Models | ❌ закрыт 30.07.2026 | удалён из PROVIDERS |
| Локальный Ollama | ❌ медленно | GTX 760 не поддерживается (CC 3.0 < 5.0), CPU ~2–5 ток/с |

## Решение
Бесплатного API из РФ без прокси/карты нет. Выбран сценарий:
1. `clean_vacancy_for_ai()` сжимает вакансию до ~1200 символов (без «воды»).
2. Кнопка «📋 Скопировать для ИИ» копирует в буфер готовый промпт (профиль + сжатая вакансия + JSON-схема).
3. Пользователь вставляет промпт в браузерный чат (DeepSeek / GigaChat / Qwen / Алиса в боковой панели Яндекс.Браузера).

## Ограничения
- Iframe-встраивание чатов ИИ невозможно: DeepSeek (`frame-ancestors none`), Qwen (X-Frame-Options).
- Профиль хранится в `localStorage` (`hh_profile_v1`).