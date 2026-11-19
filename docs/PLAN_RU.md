# План выполнения проекта «IT Matcher»

> Составлен на основе `docs/Prompt_RU.md`. Актуализирован по состоянию на этап 8: реализованы bootstrap, слой БД и миграции, i18n/FSM/онбординг, профиль, матчинг, «Лайки», «Мэтчи», надёжность и тесты. Следующий этап — документация.

## Текущий статус

| Этап | Статус | Комментарий |
| --- | --- | --- |
| 0. Bootstrap | Готово | `pyproject.toml`, конфиг, Docker, README |
| 1. Слой БД и миграции | Готово | модели, индексы, Alembic, middleware |
| 2. i18n, клавиатуры, FSM, онбординг | Готово | RU/EN, FSM-цепочка, главное меню |
| 3. Профиль | Готово | просмотр, редактирование, видимость |
| 4. Матчинг | Готово | поиск, лайк/дизлайк, сброс цикла, уведомления |
| 5. Лайки | Готово | входящие, пагинация, лайк/дизлайк, мэтч |
| 6. Мэтчи | Готово | каталог, навигация, открыть чат |
| 7. Надёжность | Готово | safe-хелперы, fallback редактирования, глобальный error handler |
| 8. Тесты | Готово | `tests/` (conftest + 5 файлов), 46 тестов, ruff/mypy зелёные |
| 9. Документация | Частично | README по этапам 0–7; остались тестовая БД и вычитка |

## Анализ промпта

`docs/Prompt_RU.md` — это роль-инструкция (Lead Backend + системный архитектор) и одновременно ТЗ на Telegram-бота «IT Matcher».

**Что покрыто промптом:**
- Стек: Python 3.10+, uv, aiogram 3.x, PostgreSQL, SQLAlchemy 2.0 async + asyncpg, pyproject.toml.
- 5 функциональных блоков: онбординг (FSM), матчинг, «Лайки», «Мэтчи», управление профилем.
- Схема БД: `users`, `projects`, `likes`, `matches`, `viewed_profiles`.
- Требования: индексы, отсутствие N+1, LEFT JOIN, типизация, модульность, DI, обработка ошибок и валидация.

**Пробелы/риски, которые надо закрыть при реализации (и дефолтные решения):**
1. **Фильтр матчинга в примере SQL неполный** — учтён только `has_project`, но не роль/аудитория. Принято: взаимная совместимость `candidate.role == viewer.looking_for_role AND candidate.looking_for_role == viewer.role`. Фильтр комплементарного `has_project` отключён: наличие проекта у кандидата не влияет на выдачу.
2. **Дизлайк во входящих лайках** — промпт не описывает, как «погасить» входящий лайк. Реализовано: флаг `likes.is_dismissed`; повторный лайк отправителя реактивирует его.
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
│   ├── utils/
├── tests/{conftest.py,test_onboarding.py,test_matching.py,test_likes.py,test_matches.py}
```

## План выполнения (этапы)

### 0. Bootstrap — готово
- `uv init`, `uv add aiogram sqlalchemy[asyncio] asyncpg alembic pydantic-settings`
- `uv add --dev pytest pytest-asyncio ruff mypy`
- `config.py`, логирование, `.env.example`, `.gitignore`, `docker-compose.yml` (Postgres), `Dockerfile`, `README.md`.

### 1. Слой БД и миграции — готово
- Модели `users`, `projects`, `likes`, `matches`, `viewed_profiles` (timestamptz, UTC, FK, UNIQUE, CHECK на enum-значения).
- Индексы: `users(has_project)`, `users(role)`, `users(looking_for_role)`, `users(is_active)`, `tg_id`, `username`; `likes(user2_id)` для входящих; `viewed_profiles(viewer_id)`; нормализованная пара в `matches`.
- Инициализация Alembic + первая миграция (`uv run alembic upgrade head`).
- Middleware: async-сессия + upsert пользователя (sync `username`, `language_code`).

### 2. i18n, клавиатуры, FSM, онбординг — готово
- Модуль словарей RU/EN + middleware выбора языка.
- FSM: язык → имя → фото → о себе → роль → `has_project` → (данные проекта | —) → `looking_for_role`.
- Валидация всех вводов; главное меню (Профиль / Лайки / Мэтчи / Поиск).

### 3. Профиль — готово
- Просмотр своего профиля (фото + текст + проект).
- Inline «Редактировать» → FSM по конкретному полю; toggle `is_active`.

### 4. Матчинг — готово
- Repository-запрос: `is_active = true`, взаимная совместимость ролей (`candidate.role = viewer.looking_for_role` и `candidate.looking_for_role = viewer.role`), `tg_id != me`, заполненный профиль (`name`, `photo_file_id`, `bio`), `NOT IN viewed_profiles`, `LEFT JOIN projects`, `ORDER BY created_at ASC, tg_id ASC`, `LIMIT 1`. Наличие проекта у кандидата не фильтруется.
- Показ одной анкеты, кнопки Лайк/Дизлайк; текущее сообщение удаляется (с обработкой ошибки), затем показывается следующая анкета.
- Лайк/дизлайк пишутся в `viewed_profiles` (`ON CONFLICT DO NOTHING`); лайк создаёт запись в `likes` + уведомление получателю.
- Если у кандидата уже есть встречный лайк (в том числе `is_dismissed`), лайк сразу создаёт нормализованный `matches` и снимает `is_dismissed` у встречного лайка.
- Повторный лайк после дизлайка реактивирует входящий лайк: `is_dismissed = false`, `created_at = now()`; получатель получает уведомление повторно.
- Сброс истории просмотров при исчерпании (удалить `viewed_profiles` зрителя и повторить запрос один раз); корректный пустой стейт «анкет нет».
- Callback-данные содержат `target_id`; цель валидируется (не я, существует, активна).
- Схема БД уже поддерживает этап — новая миграция не требуется.

### 5. Раздел «Лайки» — готово
- Входящие лайки: `user2_id = me`, `is_dismissed = false`, активный профиль, без моего исходящего лайка этому пользователю; один запрос с `JOIN users` + `LEFT JOIN projects`, сортировка `created_at ASC`.
- Показ по одной анкете со счётчиком «N из M».
- Кнопки: Лайк / Дизлайк / Предыдущий / Следующий; на краях списка кнопки навигации скрываются.
- Взаимный лайк → нормализованный `matches` + уведомление второй стороне; дизлайк → `is_dismissed = true`.
- При лайке проверяется, что входящий лайк действительно существует; при устаревшем индексе список перезагружается и индекс клампится.
- Реактивированный лайк (после повторного лайка отправителя) снова попадает во входящие.

### 6. Раздел «Мэтчи» — готово
- Каталог взаимных мэтчей одним запросом: `matches` + `JOIN users` по другой стороне пары (`case` по `user1_id`/`user2_id`) + `LEFT JOIN projects`; сортировка `created_at ASC, id ASC`.
- Показ по одному со счётчиком «N из M», навигация Назад/Вперёд с клампингом индекса.
- Кнопка «Открыть чат» `https://t.me/<username>` (скрыта, если username нет).

### 7. Надёжность — готово
- Общие helper'ы `safe_delete`, `safe_send_message`, `safe_edit_text`, `safe_edit_caption`, `edit_or_send`: перехват `TelegramAPIError` (`BadRequest`, `Forbidden`, `RetryAfter` и др.); ошибки отправки/удаления только логируются и не откатывают транзакцию.
- Неудачное редактирование сообщения (устаревшее или недоступное) переводится в отправку нового; ответ `message is not modified` считается успехом и не создаёт дубль.
- Глобальный обработчик ошибок `dispatcher.errors`: логирует исключение и отвечает пользователю алертом (для callback) или сообщением, не раскрывая деталей.
- `DbSessionMiddleware` откатывает транзакцию и при ошибке хендлера, и при ошибке коммита.
- Обработка `IntegrityError` и гонок через `ON CONFLICT DO NOTHING` / `DO UPDATE RETURNING`.
- Пустые выборки во всех разделах и корректное удаление текущего сообщения (при неудаче — отправить новое).
- Единый билдер подписи с HTML-экранированием и жёстким лимитом 1024 символа.
- `session.flush()` до отправки уведомлений, чтобы ошибки БД всплывали раньше сетевых вызовов.
- Валидация callback-целей (`target_id`): не сам пользователь, существует, активен; для лайков — наличие входящего лайка.

### 8. Тесты и качество — готово
- `tests/conftest.py`: тестовая Postgres из `docker-compose` (`TEST_DATABASE_URL`), автосоздание БД, схема через Alembic, откат транзакции на каждый тест, фабрики пользователей/проектов, `AsyncMock` для бота.
- `tests/test_onboarding.py`: `is_onboarded` для полного/неполного профиля, сохранение полей и проекта, upsert существующего проекта, удаление проекта при `has_project=False`, валидация ссылки `normalize_url`.
- `tests/test_matching.py`: независимость выдачи от `has_project`, взаимный роль-фильтр, исключение себя/неактивных/просмотренных, сброс циклов, пустая выборка, `LEFT JOIN` проекта, реакции лайк/дизлайк.
- `tests/test_likes.py`: входящие только необработанные, исключение dismissed и моих исходящих, дизлайк скрывает, лайк создаёт мэтч, реактивация, идемпотентность, клампинг индекса, правила уведомлений (лайк / мэтч / дубль / без бота).
- `tests/test_matches.py`: список в обе стороны, нормализация пары, отсутствие дублей, `LEFT JOIN` проекта, порядок.
- `pyproject.toml`: зафиксирован `asyncio_default_fixture_loop_scope`, предупреждение pytest-asyncio устранено.
- `uv run ruff check .`, `uv run mypy src`, `uv run pytest` — все проверки проходят (46 тестов).

### 9. Документация — частично
- README уже описывает установку через uv, переменные окружения, миграции, запуск polling и docker-compose.
- Разделы «Поиск», «Лайки» и «Мэтчи» добавлены.
- Осталось: инструкция запуска тестов на тестовой БД (`TEST_DATABASE_URL`, поднять Postgres) и финальная вычитка после этапа 8.

## Основные команды (uv)

```bash
uv init
uv add aiogram sqlalchemy[asyncio] asyncpg alembic pydantic-settings
uv add --dev pytest pytest-asyncio ruff mypy
uv run alembic upgrade head
uv run python -m it_matcher.main
uv run pytest && uv run ruff check . && uv run mypy src
```

## Принятые решения

1. Объём первой итерации — полный MVP сразу.
2. Схема БД — Alembic.
3. Запуск — long polling + Docker Compose (Postgres для локальной разработки).
4. Локализация — собственный модуль словарей RU/EN (JSON).
5. Тесты — pytest + pytest-asyncio на ключевую бизнес-логику.
6. Фильтр ролей — взаимная совместимость: `candidate.role == viewer.looking_for_role` и `candidate.looking_for_role == viewer.role`.
7. Порядок выдачи анкет и мэтчей — `created_at ASC` (детерминированно).
8. Повторный лайк после дизлайка реактивирует входящий лайк (`is_dismissed = false`, `created_at = now()`).
9. Лайк из поиска при наличии встречного лайка сразу создаёт мэтч (в том числе если встречный лайк был скрыт).
10. Уведомления отправляются при новом или реактивированном лайке; ошибки отправки не влияют на транзакцию.
11. Фильтр комплементарного `has_project` отключён: пользователи с проектом и без проекта могут видеть друг друга независимо от статуса проекта.

## Закрытые вопросы

1. Фильтр по ролям — **взаимная** совместимость.
2. Поле `is_dismissed` в `likes` — добавлено в схему.
3. Главное меню — реализовано reply-клавиатурой (`Профиль`, `Лайки`, `Мэтчи`, `Поиск`) и командами `/start`, `/menu`, `/help`, `/cancel`, `/profile`.
4. Порядок выдачи — `created_at ASC`.
5. Повторный лайк после дизлайка — реактивация входящего лайка.

Текущая точка старта — этап 9 (документация): инструкция запуска тестов на тестовой БД и финальная вычитка.
