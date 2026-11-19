# IT Matcher

Telegram-бот для поиска co-founder для IT-проектов.

## Стек

- Python 3.12 (управление через [uv](https://docs.astral.sh/uv/))
- aiogram 3.x (long polling)
- PostgreSQL
- SQLAlchemy 2.0 (async) + asyncpg
- Alembic (миграции)
- pydantic-settings (конфигурация)

## Требования

- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- Docker и Docker Compose (для локальной PostgreSQL)

## Установка

```bash
uv sync
```

## Конфигурация

Скопируйте пример окружения и заполните `BOT_TOKEN`:

```bash
cp .env.example .env
```

Переменные:

| Переменная | Описание | По умолчанию |
| --- | --- | --- |
| `BOT_TOKEN` | Токен Telegram-бота (обязательно) | — |
| `DATABASE_URL` | DSN PostgreSQL для asyncpg | `postgresql+asyncpg://it_matcher:it_matcher@localhost:5433/it_matcher` |
| `LOG_LEVEL` | Уровень логирования | `INFO` |
| `DEFAULT_LANGUAGE` | Язык интерфейса по умолчанию | `ru` |

## База данных

Запустить PostgreSQL:

```bash
docker compose up -d postgres
```

Применить миграции:

```bash
uv run alembic upgrade head
```

## Запуск бота

```bash
uv run it-matcher
```

или

```bash
uv run python -m it_matcher.main
```

## Запуск в Docker Compose

```bash
docker compose up --build
```

Внутри Compose `DATABASE_URL` автоматически указывает на сервис `postgres`.

## Разработка

```bash
uv run ruff check .
uv run mypy src
uv run pytest
```

## Миграции

Создать новую миграцию после изменения моделей:

```bash
uv run alembic revision --autogenerate -m "describe change"
```

Применить миграции:

```bash
uv run alembic upgrade head
```

## Структура проекта

```
src/it_matcher/
├── main.py              # точка входа, long polling
├── bot.py               # сборка Dispatcher, middleware и роутеров
├── config.py            # настройки из окружения
├── logging.py           # конфигурация логирования
├── db/
│   ├── base.py          # DeclarativeBase и naming convention
│   ├── enums.py         # Language, Role
│   ├── models.py        # users, projects, likes, matches, viewed_profiles
│   └── session.py       # async engine и session factory
├── i18n/
│   ├── translator.py    # Translator и загрузка словарей
│   ├── middleware.py    # выбор языка для каждого update
│   └── locales/         # ru.json, en.json
├── keyboards/           # callback-данные, inline и reply клавиатуры
├── states/              # FSM-состояния
├── handlers/            # start, onboarding, profile, matching, likes, matches, common
├── middlewares/
│   ├── db.py            # сессия БД на каждый update
│   └── user.py          # upsert пользователя (username, язык)
├── repositories/        # users, projects, likes, matches, viewed_profiles, matching
├── services/            # бизнес-логика онбординга, матчинга, лайков и мэтчей
└── utils/               # валидация, карточки профилей, уведомления, Telegram-хелперы
alembic/                 # окружение и версии миграций
```

## Онбординг

`/start` запускает FSM-цепочку: язык → имя → фото → о себе → роль →
наличие проекта → данные проекта (при наличии) → кого ищет пользователь.
После завершения открывается главное меню. `/cancel` сбрасывает текущий шаг,
`/menu` открывает меню, `/help` показывает список команд.

## Профиль

Кнопка «Профиль» в меню или `/profile` показывает анкету с фото, ролью,
аудиторией, описанием и проектом. Под анкетой доступны редактирование полей
(имя, фото, о себе, роль, аудитория, проект) и переключение видимости анкеты
(`is_active`). Редактирование проекта проходит пошагово: название → описание →
ссылка; проект можно добавить или удалить.

## Поиск

Кнопка «Поиск» показывает одну анкету за раз с кнопками «Лайк» и «Дизлайк».
Выдача учитывает взаимную совместимость ролей, активность анкеты и историю
просмотров. Наличие проекта у кандидата не влияет на попадание в выдачу.
Дизлайк добавляет анкету в
`viewed_profiles`, лайк — в `likes` и отправляет уведомление получателю. При
взаимном лайке сразу создаётся мэтч. Когда все анкеты просмотрены, история
очищается и цикл начинается заново; если анкет нет, бот сообщает об этом.

## Лайки

Раздел «Лайки» показывает по одной анкеты пользователей, которым вы понравились,
но на чей лайк вы ещё не ответили. Доступны кнопки «Лайк», «Дизлайк», «Назад» и
«Вперёд», а также счётчик текущей анкеты. Взаимный лайк создаёт мэтч и уведомляет
вторую сторону; дизлайк скрывает входящий лайк. Если пользователь повторно
лайкнет после дизлайка, анкета снова появится во входящих.

## Мэтчи

Раздел «Мэтчи» показывает каталог взаимных лайков по одному профилю за раз с
кнопками «Назад» и «Вперёд». У каждого профиля есть кнопка «Открыть чат» со
ссылкой `https://t.me/<username>`; если username отсутствует, кнопка не
показывается. Мэтчи отображаются в порядке создания.
