![Tests](https://github.com/hyperfasttravel-stack/hh-smart-filter/actions/workflows/tests.yml/badge.svg)

# hh-smart-filter

Проект hh-smart-filter

## Стек

- Python 3.12+

## Функционал

- Кнопка «🎓 Обучить ИИ» — копирует профиль + правила (вставить один раз в чат).
- Кнопка «📋 Скопировать для ИИ» — копирует только сжатую вакансию.
- Браузерный чат (DeepSeek / GigaChat / Qwen / Алиса) — оценка по пунктам 1-6.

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
![2](screenshots/2.PNG)

## Changelog

### [1.4.1] — 2026-12-26
- База статусов, скоринг, чёрный список, история, авто-обновление, тесты

## [1.4.0] — 2026-12-26

### Added
- База статусов (левая колонка): 🎉 Приглашение / ✅ Откликнулся / 👁 Просмотрено / ❌ Отказ / ⛔ Чёрный список.
- Клиентский скоринг A/B/C + сортировка по баллу.
- Чёрный список компаний.
- История поисковых запросов.
- Кнопка «🔄 Обновить (новые)» + авто-обновление.
- Кнопка «✉️ Скопировать отклик».
- Тесты: `tests/test_hh_ai.py` (score_vacancy), `tests/test_ui.py` (UI).
- Тесты перенесены в `tests/`.

### Changed
- Таймауты RSS: 15 сек, 1 попытка, `sub_queries[:2]`.
- Бейдж tier/score — крупнее, цветной, с тултипом.
- Статусы: селект → 4 кнопки-иконки.

Полный список — в [CHANGELOG.md](./CHANGELOG.md).

## Лицензия

MIT — см. [LICENSE](./LICENSE). Подробности — в [TESTING.md](./TESTING.md).
