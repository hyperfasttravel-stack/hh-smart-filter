![Tests](https://github.com/hyperfasttravel-stack/hh-smart-filter/actions/workflows/tests.yml/badge.svg)

# hh-smart-filter

Проект hh-smart-filter

## Стек

- Python 3.12+

## Функционал

- Модуль `app.py`
- Модуль `test_hh_ai.py`

## Установка и запуск

```bash
git clone https://github.com/hyperfasttravel-stack/hh-smart-filter.git
cd hh-smart-filter
```

## Использование

```bash
python -m app
```

## Полезные команды и заметки

# NOTES — HH Smart Filter

## Что проверяли
- DeepSeek API — 402, платно.
- GigaChat Freemium — timeout на порту 9443.
- Cloud.ru — 402, платно.
- OpenRouter/Groq/Gemini — блок по региону.
- GitHub Models — закрыт 30.07.2026.
- Ollama — GTX 760 не поддерживается, CPU медленно.

## Что выбрали
Кнопка «📋 Скопировать для ИИ» + браузерный чат (DeepSeek / GigaChat / Qwen / Алиса в боковой панели).

## Что дальше
Скоринг по правилам, дедупликация, кнопка «Скопировать отклик», статусы.

## Скриншоты

![1](screenshots/1.PNG)
![11](screenshots/11.PNG)
![2](screenshots/2.PNG)

## Changelog

### [1.1.0] — 2026-12-26
- AI-слой: кнопка Скопировать для ИИ, сжатие вакансии, профиль в localStorage

### [1.0.0] — 2026-12-26
- AI-слой: кнопка Скопировать для ИИ, сжатие вакансии, профиль в localStorage; удалены мёртвые интеграции


Полный список — в [CHANGELOG.md](./CHANGELOG.md).

## Лицензия

MIT — см. [LICENSE](./LICENSE). Подробности — в [TESTING.md](./TESTING.md).
