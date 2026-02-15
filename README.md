# 📝 Project ToDo System

> ### Масштабируемая система управления задачами с гибридной архитектурой: Django Monolith + Telegram Bot Microservice.
> ####  Бесшовная интеграция Web и Telegram через OAuth2 PKCE и Deep Linking, асинхронная обработка уведомлений, устойчивая к высоким нагрузкам инфраструктура.

>### 👨‍💻 Автор: Евгений Федоров ✈️ Telegram: @mr_mora1e 📧 Email: jackiejenks808@gmail.com 🐙 GitHub: JeffreyWillims

> ## 📚 Оглавление
- Демонстрация работы
- Ключевые возможности
- Архитектура
- Стек технологий
- Быстрый старт (Docker)
- Конфигурация окружения
- Тестирование
- Структура проекта

> ## 🎥 Демонстрация работы

### 1. OAuth2 Login
Вход в бота через сайт в один клик. Без ввода логинов и паролей внутри Telegram — используется безопасный Deep Link.

<p align="center">
  <img src="docs/OAuth2Login.gif" alt="OAuth2 Login Demo" width="700">
</p>

### 2. Real-time Sync
Мгновенная синхронизация данных. Создание задачи на сайте моментально отображается в интерфейсе бота (без перезагрузки).

<p align="center">
  <img src="docs/Realtime.gif" alt="Real-time Sync Demo" width="700">
</p>

> ## 🚀 Ключевые возможности

### 🔐 Безопасность и Авторизация
- OAuth 2.0 with PKCE: Современный, безопасный Authorization Code Flow для входа в Telegram-бота через веб-интерфейс.
- Deep Linking: Связывание аккаунтов через подписанные hex-токены (Django TimestampSigner) с временем жизни 10 минут.
- Fail‑Fast Config: Приложение не запустится в production, если не заданы обязательные переменные окружения (SECRET_KEY, BOT_TOKEN).
- Crypto: Чувствительные данные (токены) шифруются с помощью cryptography.fernet в production.
- Race Condition Protection: Использование select_for_update() в Celery-задачах для идемпотентной обработки.
### ⚡ Производительность (High‑Load)
- Async Bot: Написан на aiogram 3 + aiohttp, способен обслуживать тысячи одновременных запросов.
- Dispatcher‑Worker Pattern: Celery диспетчер находит ID задач за миллисекунды, воркеры параллельно отправляют уведомления.
- ORM Optimization: Автоматическое применение select_related через кастомный DRF сериализатор (устранение N+1).
- ULID: Сортируемые первичные ключи на основе времени вместо AutoIncrement.
- Caching: Кэширование категорий в Redis (TTL 5 мин).

### 🛠 Инфраструктура и DevOps
1) Docker Compose: Оркестрация 6 сервисов (Django, Bot, DB, Redis, Beat, Worker).
2) Healthchecks: Зависимые сервисы ждут готовности API (curl/nc).
3) Graceful Shutdown: Корректная обработка сигналов остановки.
4) CI-ready: pre-commit хуки (Black, isort, flake8).

> ## 🏗 Архитектура
    graph TD
        User((User))
        User -->|HTTP| Web[Django Web UI]
        User -->|Telegram| Bot[Telegram Bot]

    subgraph Docker Network
        Web <-->|ORM| DB[(PostgreSQL)]
        Bot <-->|API Client| Web

        Web -->|Task ID| Redis[(Redis Broker)]
        Beat[Celery Beat] -->|Schedule| Redis
        Worker[Celery Worker] -->|Fetch Task| Redis
        Worker -->|Update Status| DB
    end

    Worker -.->|Async HTTP| TG_API[Telegram API]
1) Telegram Bot использует асинхронный API‑клиент для общения с Django REST API.
2) Аутентификация бота: OAuth2 PKCE (Bearer Token) или Deep Link (Legacy).
3) Celery Beat каждую минуту запускает диспетчера.
4) Celery Worker отправляет уведомления, используя aiohttp внутри синхронной задачи (async_to_sync).
> ## 🛠 Стек технологий

- Backend |	Python 3.12, Django 5, DRF, Gunicorn, WhiteNoise
- Bot |	Aiogram 3, Aiogram-Dialog (FSM), Aiohttp
- Database |	PostgreSQL 15, Redis 7 (Broker + Cache)
- Async |	Celery 5, Celery Beat
- DevOps |	Docker, Docker Compose, Pre-commit
- QA |	Pytest, Flake8, Black, Isort

> ## ⚙️ Быстрый старт (Docker)
1. Клонирование и настройка
 - git clone - Отредактируйте .env, указав свои токены.
 - Создайте .env файл на основе примера .env.example .env
 - docker compose up --build
 - docker compose exec backend python manage.py createsuperuser
 - Web UI: http://localhost:8000
 - Swagger UI: http://localhost:8000/api/docs/

> ## 🔐 Конфигурация окружения
#### Обязательные переменные в .env:

- DJANGO_SECRET_KEY	Секретный ключ (в prod ≥50 символов)
- DATABASE_URL	postgres://user:pass@db:5432/todo_db
- CELERY_BROKER_URL	redis://redis:6379/0
- BOT_TOKEN	Токен от @BotFather
- OAUTH_CLIENT_ID	Client ID из Django Admin
- OAUTH_REDIRECT_URI	http://127.0.0.1:8000/auth/oauth_callback/
- SECRET_ENCRYPTION_KEY	(Prod) Ключ для шифрования токенов

>## 🧪 Тестирование
Проект покрыт интеграционными тестами.

### Запуск тестов в контейнере
- docker compose exec backend pytest

Сценарии:
- ✅ Авторегистрация по Telegram ID
- ✅ CRUD задач через API
- ✅ Celery Dispatcher (Mocking)
- ✅ OAuth2 Flow

> ## 📁 Структура проекта

todo_test_project
├── backend/                # Django Monolith
│   ├── config/             # Settings, Security
│   ├── tasks/              # Business Logic (Tasks, Signals)
│   ├── users/              # Auth, OAuth, Profile
│   ├── utils/              # ULID, Telegram Client
│   └── templates/          # Bootstrap 5 UI
├── bot/                    # Telegram Microservice
│   ├── handlers/           # FSM Dialogs
│   └── clients.py          # Async API Client (aiohttp + tenacity)
├── docker-compose.yml      # Orchestration
└── pyproject.toml          # Configs

#### p.s Если этот проект был полезен, буду благодарен за ⭐ на GitHub!
