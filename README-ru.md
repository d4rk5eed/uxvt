# UX-Research Video Transcriber

Консольное приложение для автоматической расшифровки и классификации голосовых комментариев из UX-исследований.

Скачивает или читает видеозаписи сессий пользователей → извлекает речь → распознаёт текст с метками времени → группирует цитаты по этапам пути пользователя с помощью LLM.

---

## Что делает приложение

1. Читает список источников из файла (URL cloud.mail.ru или локальные пути к видео)
2. Скачивает видео по URL через cloud.mail.ru public API (локальные файлы — без скачивания)
3. Извлекает аудиодорожку через `ffmpeg` (WAV 16kHz mono)
4. Определяет голосовые сегменты через **Silero VAD**
5. Транскрибирует речь через **Whisper** (tiny/base, локально)
6. Группирует цитаты по этапам UJ с помощью **MiniMax LLM API** (один запрос на видео)
7. Сохраняет результат: один `.txt`-файл на одно видео

**Этапы пути пользователя:**

| Код | Этап | Что включает |
|-----|------|-------------|
| A | Поиск и выбор | Поисковая строка, каталог, фильтры, сортировка, листинг |
| B | Изучение | Просмотр карточки товара |
| C | Оформление | Выбор точки получения, дата/время, способ оплаты |

---

## Требования

### Системные

- Python **3.10+**
- **ffmpeg** установлен и доступен в `PATH`

```bash
# macOS
brew install ffmpeg

# Ubuntu / Debian
sudo apt install ffmpeg

# Проверка
ffmpeg -version
```

### Whisper CLI

Пакет `openai-whisper` при установке через `pip` регистрирует консольную команду `whisper`, доступную напрямую из терминала. Приложение использует Python API (`import whisper`), но CLI удобен для ручной проверки транскрипции отдельного файла:

```bash
# Транскрибировать файл вручную (для отладки)
whisper audio.wav --model base --language Russian

# Проверить установку
whisper --help
```

> Команда `whisper` появляется автоматически после `pip install openai-whisper` — отдельно устанавливать ничего не нужно.

### Опционально

- CUDA-совместимый GPU — ускоряет Whisper; без GPU работает на CPU (медленнее)

---

## Установка

```bash
# 1. Клонировать репозиторий
git clone <repo_url>
cd uxvt

# 2. Создать виртуальное окружение
python -m venv .venv
source .venv/bin/activate       # Linux / macOS
# .venv\Scripts\activate        # Windows

# 3. Установить зависимости
pip install -e ".[dev]"

# 4. Проверить установку инструментов
ffmpeg -version
whisper --help
```

---

## Настройка

### 1. Создать файл `.env`

```bash
cp .env.example .env
```

Открыть `.env` и заполнить:

```dotenv
# Обязательно
MINIMAX_API_KEY=your_minimax_api_key_here

# Опционально (можно оставить по умолчанию)
MINIMAX_API_URL=https://api.minimax.chat/v1/text/chatcompletion_v2
MINIMAX_MODEL=MiniMax-Text-01
MINIMAX_MAX_RETRIES=5
MINIMAX_RETRY_BASE_DELAY_SEC=1.0
MINIMAX_RETRY_MAX_DELAY_SEC=60.0
MINIMAX_MAX_PROMPT_CHARS=8000
MINIMAX_BATCH_SIZE=50
WHISPER_MODEL=base
OUTPUT_DIR=./output
TMP_DIR=./tmp
LOG_LEVEL=INFO
VERBOSE=true
```

> ⚠️ Файл `.env` добавлен в `.gitignore` — не коммитится.

### Параметры

| Переменная | Описание | По умолчанию |
|-----------|----------|-------------|
| `MINIMAX_API_KEY` | API-ключ MiniMax — **обязательный** | — |
| `MINIMAX_MAX_RETRIES` | Максимум retry к MiniMax API | `5` |
| `MINIMAX_RETRY_BASE_DELAY_SEC` | Начальная задержка retry (сек, Fibonacci) | `1.0` |
| `MINIMAX_RETRY_MAX_DELAY_SEC` | Максимальная задержка retry (сек) | `60.0` |
| `MINIMAX_MAX_PROMPT_CHARS` | Лимит символов промпта (батчинг если превышен) | `8000` |
| `WHISPER_MODEL` | Модель Whisper: `tiny` (быстрее) / `base` (точнее) | `base` |
| `OUTPUT_DIR` | Папка для итоговых `.txt`-файлов | `./output` |
| `TMP_DIR` | Папка для временных файлов (удаляются автоматически) | `./tmp` |
| `LOG_LEVEL` | Уровень структурированных логов | `INFO` |
| `VERBOSE` | Verbose-вывод прогресса в консоль | `true` |

---

## Запуск

### Формат входного файла

Создайте текстовый файл (например, `links.txt`) — одна запись на строку.
Каждая запись — либо URL на cloud.mail.ru, либо локальный путь к видеофайлу:

```
# Комментарии начинаются с # — игнорируются

# URL на cloud.mail.ru
https://cloud.mail.ru/public/1DKe/UZ3SBsysM
https://cloud.mail.ru/public/Q4zk/Q1p7QNij1

# Локальные файлы
/home/user/videos/5_galina_zoozavr.MP4
./videos/session_03.mp4

# Пустые строки тоже игнорируются
```

### Базовый запуск

```bash
python -m uxvt links.txt
```

### Указать папку вывода

```bash
python -m uxvt links.txt --output-dir ./reports
```

### Быстрая модель Whisper (меньше точность, быстрее)

```bash
WHISPER_MODEL=tiny python -m uxvt links.txt
```

### Без verbose-вывода

```bash
VERBOSE=false python -m uxvt links.txt
```

### Пример вывода в консоль

```
[1/2] 🔗 https://cloud.mail.ru/public/1DKe/UZ3SBsysM
[1/2] ⬇  Скачивание... (562 МБ)
[1/2] ✓  Скачано → tmp/5-galina-wildberries.mp4
[1/2] 🎵 Извлечение аудио (ffmpeg)...
[1/2] ✓  Аудио готово → tmp/5-galina-wildberries.wav
[1/2] 🔊 Детекция голоса (Silero VAD)...
[1/2] ✓  Найдено голосовых сегментов: 12
[1/2] 📝 Транскрипция (Whisper base)...
[1/2] ✓  Распознано цитат: 8
[1/2] 🤖 Классификация по этапам UJ (MiniMax)...
[1/2] ✓  Классификация готова (A:3, B:2, C:3)
[1/2] 💾 Сохранено → output/report_5-galina-wildberries.txt
[1/2] 🗑  Временные файлы удалены

[2/2] 📁 /home/user/videos/5_galina_zoozavr.MP4  ← локальный файл
[2/2] 🎵 Извлечение аудио (ffmpeg)...
...

════════════════════════════════════════
✅ Обработано: 2  ❌ Ошибок: 0  ⏭  Пропущено: 0
Результаты сохранены в: ./output/
```

### Формат выходного файла

Для каждого видео создаётся `output/report_{slug}.txt`:

```
Видео: 5 Галина - Вайлдберриз
Источник: https://cloud.mail.ru/public/1DKe/UZ3SBsysM
Дата обработки: 2026-03-15

============================================================
ЭТАП A: Поиск и выбор
============================================================
[00:01:12] "Ищу корм для кошки, нажму на поиск"
[00:02:45] "Что-то фильтры не очень работают"

============================================================
ЭТАП B: Изучение карточки товара
============================================================
нет комментариев по этапу

============================================================
ЭТАП C: Оформление заказа
============================================================
[00:08:03] "Буду забирать в пункте выдачи"

============================================================
ИТОГО ЦИТАТ: 3
```

Если в видео нет речи совсем:

```
Видео: ...
...

голосовых комментариев не обнаружено
```

Если MiniMax API недоступен — цитаты сохраняются без классификации по этапам, с предупреждением.

---

## Тестирование

### Запуск всех тестов

```bash
pytest -q
```

### Только unit-тесты (быстро, без реальных видео)

```bash
pytest tests/unit/ -v
```

### Только интеграционные тесты (требуют файлы в `videos/`)

```bash
pytest tests/integration/ -v
```

### Конкретный модуль

```bash
pytest tests/unit/test_classifier.py -v
pytest tests/unit/test_downloader.py -v -k "slug"
```

### Полная проверка перед коммитом

```bash
ruff format . && ruff check . && mypy . && pytest -q
```

### Тестовые видео

Интеграционные тесты используют реальные видеофайлы из папки `videos/`:

```
videos/
├── 5_galina_wildberries.MP4
└── 5_galina_zoozavr.MP4
```

> Папка `videos/` не коммитится (`.gitignore`). Положите файлы вручную перед запуском интеграционных тестов.

Если файл отсутствует — тест автоматически пропускается (`pytest.mark.skip`), остальные тесты продолжают работу.

**Unit-тесты не требуют реальных видео** — все внешние зависимости (Whisper, Silero VAD, httpx, MiniMax API) мокируются.

---

## Структура проекта

```
uxvt/
├── src/
│   └── uxvt/
│       ├── __main__.py        # точка входа: python -m uxvt
│       ├── cli.py             # разбор аргументов CLI
│       ├── settings.py        # конфигурация через pydantic-settings
│       ├── pipeline.py        # оркестратор обработки
│       ├── downloader.py      # скачивание через cloud.mail.ru API
│       ├── audio_extractor.py # ffmpeg wrapper
│       ├── vad.py             # Silero VAD wrapper
│       ├── transcriber.py     # Whisper wrapper
│       ├── classifier.py      # MiniMax API + fibonacci retry
│       ├── reporter.py        # форматирование и запись report_*.txt
│       ├── tmp_manager.py     # очистка временных файлов
│       ├── progress.py        # verbose вывод прогресса в консоль
│       ├── models.py          # dataclasses: VideoSourceResult, ClassifiedReport и др.
│       └── exceptions.py      # доменные исключения
├── tests/
│   ├── conftest.py
│   ├── unit/
│   │   ├── test_downloader.py
│   │   ├── test_audio_extractor.py
│   │   ├── test_vad.py
│   │   ├── test_transcriber.py
│   │   ├── test_classifier.py
│   │   ├── test_reporter.py
│   │   ├── test_tmp_manager.py
│   │   ├── test_progress.py
│   │   └── test_models.py
│   └── integration/
│       ├── conftest.py        # фикстура video_file_path → videos/
│       └── test_pipeline.py
├── videos/                    # тестовые видео (не коммитятся)
├── output/                    # результаты (не коммитятся)
├── tmp/                       # временные файлы (не коммитятся)
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

---

## Частые проблемы

**`ffmpeg: command not found`**
→ Установите ffmpeg и убедитесь, что он в `PATH` (см. раздел Требования).

**`ValidationError: MINIMAX_API_KEY missing`**
→ Создайте `.env` из `.env.example` и укажите ключ.

**Тест пропускается: `video file not found in videos/`**
→ Положите видеофайлы в папку `videos/` (не коммитятся в репозиторий).

**Whisper работает медленно**
→ Переключитесь на `WHISPER_MODEL=tiny` или используйте машину с GPU.
→ Для ручной проверки транскрипции одного файла: `whisper audio.wav --model tiny --language Russian`

**`whisper: command not found`**
→ Установите пакет: `pip install openai-whisper`. Команда `whisper` появляется автоматически вместе с Python-библиотекой.

**MiniMax API: `LLMClassificationError` после всех retry**
→ Цитаты будут сохранены в report без классификации по этапам. Проверьте ключ и доступность API.