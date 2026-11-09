# План выполнения проекта «IT Matcher»

> Составлен на основе `docs/Prompt_RU.md`. Проект разрабатывается с нуля (кроме промпта файлов нет).

## Анализ промпта

`docs/Prompt_RU.md` — это роль-инструкция (Lead Backend + системный архитектор) и одновременно ТЗ на Telegram-бота «IT Matcher».

**Что покрыто промптом:**
- Стек: Python 3.10+, uv, aiogram 3.x, PostgreSQL, SQLAlchemy 2.0 async + asyncpg, pyproject.toml.
- 5 функциональных блоков: онбординг (FSM), матчинг, «Лайки», «Мэтчи», управление профилем.
- Схема БД: `users`, `projects`, `likes`, `matches`, `viewed_profiles`.
- Требования: индексы, отсутствие N+1, LEFT JOIN, типизация, модульность, DI, обработка ошибок и валидация.

**Пробелы/риски, которые надо закрыть при реализации (и дефолтные решения):**
1. **Фильтр матчинга в примере SQL неполный** — учтён только `has_project`, но не роль/аудитория. Предлагается: `candidate.role == viewer.looking_for_role AND candidate.looking_for_role == viewer.role` (взаимная совместимость) + комплементарный `has_project`. Требует подтверждения.
2. **Дизлайк во входящих лайках** — промпт не описывает, как «погасить» входящий лайк. Нужен флаг `is_dismissed`/`dismissed_at` в `likes` (отступление от исходной схемы) либо отдельная таблица.
3. **Нормализация пары в `matches`** — хранить `user1_id < user2_id`, чтобы уникальность реально работала в обе стороны.
4. **Отсутствие username** у пользователя — кнопка «Открыть чат» должна корректно отключаться/скрываться.
5. **Удаление сообщений** может падать (`TelegramBadRequest`) — оборачивать в try/except и слать новое сообщение.
6. **Гонки при лайках** — `UNIQUE` + обработка `IntegrityError`.
7. **Сброс цикла** — при пустой выборке удалить `viewed_profiles` зрителя, повторить запрос один раз; если и тогда пусто — показать «анкет нет».
8. **Длина подписи к фото** — лимит 1024 символа, `bio` нужно урезать/форматировать.
9. **Python** — локально 3.14, но для совместимости asyncpg/aiogram зафиксировать `>=3.12,<3.14` (uv поставит нужную версию).

## Предлагаемая структура проекта

```
it-matcher/
├── pyproject.toml, uv.lock, .env.example, .gitignore
├── Dockerfile, docker-compose.yml
├── alembic.ini, alembic/{env.py, versions/}
├── README.md
├── src/it_matcher/
│   ├── main.py              # entrypoint, polling, graceful shutdown
│   ├── config.py            # pydantic-settings (BOT_TOKEN, DATABASE_URL)
│   ├── bot.py               # Bot/Dispatcher, routers, middlewares
│   ├── db/{base.py,models.py,session.py}
│   ├── repositories/        # users, projects, likes, matches, viewed_profiles
│   ├── services/            # matching, likes, matches, profile, onboarding
│   ├── handlers/            # start, onboarding, matching, likes, matches, profile
│   ├── keyboards/           # reply/inline
│   ├── states/              # FSM states
│   ├── middlewares/         # db-session, upsert-user, i18n
│   ├── i18n/locales/{ru,en}.json
│   ├── filters/, utils/
├── tests/{conftest.py,test_matching.py,test_likes.py,test_matches.py,test_onboarding.py}
```

## План выполнения (этапы)

### 0. Bootstrap
- `uv init`, `uv add aiogram sqlalchemy[asyncio] asyncpg alembic pydantic-settings`
- `uv add --dev pytest pytest-asyncio ruff mypy`
- `config.py`, логирование, `.env.example`, `.gitignore`, `docker-compose.yml` (Postgres), `Dockerfile`, `README.md`.

### 1. Слой БД и миграции
- Модели `users`, `projects`, `likes`, `matches`, `viewed_profiles` (timestamptz, UTC, FK, UNIQUE, CHECK на enum-значения).
- Индексы: `users(has_project)`, `users(role)`, `users(looking_for_role)`, `users(is_active)`, `tg_id`, `username`; `likes(user2_id)` для входящих; `viewed_profiles(viewer_id)`; нормализованная пара в `matches`.
- Инициализация Alembic + первая миграция (`uv run alembic upgrade head`).
- Middleware: async-сессия + upsert пользователя (sync `username`, `language_code`).

### 2. i18n, клавиатуры, FSM, онбординг
- Модуль словарей RU/EN + middleware выбора языка.
- FSM: язык → имя → фото → о себе → роль → `has_project` → (данные проекта | —) → `looking_for_role`.
- Валидация всех вводов; главное меню (Профиль / Лайки / Мэтчи / Поиск).

### 3. Профиль
- Просмотр своего профиля (фото + текст + проект).
- Inline «Редактировать» → FSM по конкретному полю; toggle `is_active`.

### 4. Матчинг
- Repository-запрос: комплементарный `has_project`, `is_active`, `role/looking_for_role`, `tg_id != me`, `NOT IN viewed_profiles`, `LEFT JOIN projects`, `LIMIT 1`.
- Показ одной анкеты, кнопки Лайк/Дизлайк; удаление текущего сообщения → следующая.
- Лайк/дизлайк пишутся в `viewed_profiles`; лайк создаёт запись в `likes` + уведомление получателю.
- Сброс истории просмотров при исчерпании; корректный пустой стейт.

### 5. Раздел «Лайки»
- Входящие лайки (кто лайкнул меня, не обработанные), по одной.
- Кнопки: Лайк / Дизлайк / Предыдущий / Следующий (пагинация по индексу).
- Взаимный лайк → `matches` + уведомление обоим; дизлайк → пометка `is_dismissed`.

### 6. Раздел «Мэтчи»
- Каталог взаимных мэтчей (`LEFT JOIN` пользователь+проект), по одному, Назад/Вперёд.
- Кнопка «Открыть чат» `t.me/<username>` (или скрыта, если username нет).

### 7. Надёжность
- Обработка Telegram API ошибок, `IntegrityError`, пустых выборок; аккуратное удаление сообщений; ограничение длины подписи.

### 8. Тесты и качество
- `pytest` + `pytest-asyncio` на тестовой Postgres (docker-compose): матчинг-фильтры, сброс циклов, взаимные лайки → мэтч, дизлайк в лайках, идемпотентность.
- `uv run ruff check`, `uv run mypy src`, `uv run pytest`.

### 9. Документация
- README: установка через uv, переменные окружения, миграции, запуск polling, запуск тестов, docker-compose.

## Основные команды (uv)

```bash
uv init
uv add aiogram sqlalchemy[asyncio] asyncpg alembic pydantic-settings
uv add --dev pytest pytest-asyncio ruff mypy
uv run alembic upgrade head
uv run python -m it_matcher.main
uv run pytest && uv run ruff check && uv run mypy src
```

## Принятые решения

1. Объём первой итерации — полный MVP сразу.
2. Схема БД — Alembic.
3. Запуск — long polling + Docker Compose (Postgres для локальной разработки).
4. Локализация — собственный модуль словарей RU/EN (JSON).
5. Тесты — pytest + pytest-asyncio на ключевую бизнес-логику.

## Что нужно подтвердить перед стартом

1. Фильтр по ролям: **взаимная** совместимость (`candidate.role == my.looking_for` и наоборот) или только по моей аудитории?
2. Добавлять ли поле `is_dismissed` в `likes` (отступление от схемы) для «дизлайка» входящих лайков?
3. Нужно ли главное меню с командами (`/start`, `/profile`, `/likes`, `/matches`) — в промпте его нет, но для навигации оно удобно.
4. Порядок выдачи анкет: по `created_at` (детерминированно) или случайно?

После ответов начнём с этапов 0–1 (каркас + БД + миграции).
