# Спецификация: UX-Research Video Transcriber

**Дата:** 2026-03-15 | **Статус:** Draft | **Сложность:** Medium-High

---

## CONTEXT

### Бизнес-контекст

**Проблема:** UX-исследователи записывают видео с сессий пользователей в интернет-магазинах
(Зоозавр, Озон, Вайлдберриз, 4 лапы). Ручная расшифровка голосовых комментариев и их
классификация по этапам пути пользователя занимает значительное время.

**Пользователи:** UX-исследователи, продуктовые аналитики.

**Целевые приложения в видео:** Зоозавр, Озон, Вайлдберриз, 4 лапы.

**Этапы пути пользователя (User Journey Stages):**

| Код | Этап | Описание взаимодействия |
|-----|------|------------------------|
| A | Поиск и выбор | Поисковая строка, каталог, фильтры, сортировка, листинг |
| B | Изучение | Просмотр карточки товара |
| C | Оформление | Выбор точки получения (карта/список), дата/время, способ оплаты |

**Решение:** консольное приложение, которое принимает файл со списком ссылок на видео,
скачивает их, извлекает аудио, распознаёт речь с метками времени и с помощью LLM группирует
высказывания по этапам UJ. На выходе — один текстовый файл на одно видео.

---

### Тестовые материалы

Для интеграционных тестов и ручной проверки используются реальные видеофайлы, размещённые в папке `videos/` в корне проекта.

| Файл | Приложение | Респондент | Источник |
|------|------------|------------|----------|
| `videos/5_galina_wildberries.MP4` | Вайлдберриз | Галина | локальный файл |
| `videos/5_galina_zoozavr.MP4` | Зоозавр | Галина | локальный файл |

**Правила использования `videos/`:**
- Папка `videos/` добавляется в `.gitignore` — видеофайлы не коммитятся
- Для тестов, требующих реального видео, указывать путь через фикстуру `video_file_path` из `conftest.py`
- Если файл не найден — тест помечается `pytest.mark.skip` с сообщением `"video file not found in videos/"`
- Unit-тесты не используют `videos/` — только моки; `videos/` используется исключительно в интеграционных тестах

---

### Технический контекст

Проект новый, существующего кода нет. [UNVERIFIED: структура репозитория — будет создана по spec]

**Внешние зависимости и инструменты:**

| Инструмент | Роль | Примечание |
|------------|------|------------|
| `httpx` | Скачивание видео через cloud.mail.ru API + MiniMax API | [VERIFIED: curl] |
| `ffmpeg` (CLI) | Извлечение аудиодорожки из видео | system dependency |
| `silero-vad` | Детекция голосовых сегментов | PyTorch, локальная модель |
| `openai-whisper` | Транскрипция речи в текст (tiny/base) | локальная модель, CPU/GPU |
| MiniMax API | LLM-классификация цитат по этапам UJ | облачный API, ключ из env |
| `pydantic-settings` | Конфигурация через env | |
| `pytest` + `pytest-mock` + `respx` | TDD, моки HTTP-запросов | |
| `ruff` + `mypy` | Lint, форматирование, типизация | |

**Текущее состояние → желаемое:**

| Сейчас | После |
|--------|-------|
| Ручная расшифровка видео | Автоматическая транскрипция + классификация |
| Нет инструмента | Консольное приложение `python -m uxvt links.txt` |

---

### Карта зависимостей (SudoLang)

```sudo
Dependencies = {
  "resolver": {
    role: "определить тип входной записи и вернуть VideoSourceResult",
    logic: "entry.startswith('http://') or entry.startswith('https://') → URL, иначе → локальный путь",
    output: "VideoSourceResult(path, slug, is_local)"
  },
  "downloader": {
    role: "скачивание видео через cloud.mail.ru public API (только для URL)",
    uses: ["httpx (streaming)"],
    api_flow: [
      "GET /api/v2/file?weblink={id}          → имя файла, размер",
      "GET /api/v2/dispatcher?weblink={id}    → weblink_get[0].url (base)",
      "GET {base_url}/{weblink}               → 301 → финальный URL с именем в path",
      "GET финальный URL (streaming)          → бинарный файл"
    ],
    output: "VideoSourceResult(path, slug, is_local=False)"
  },
  "local_reader": {
    role: "валидация и подготовка локального файла (только для путей ФС)",
    uses: ["pathlib.Path"],
    logic: "проверить Path.exists(); slug = slugify(Path(entry).stem); is_local=True",
    output: "VideoSourceResult(path=Path(entry), slug, is_local=True)"
  },
  "audio_extractor": {
    role: "извлечение аудио из видео",
    uses: ["ffmpeg subprocess"],
    output: "wav audio file path (16kHz, mono, tmp)"
  },
  "vad": {
    role: "детекция голосовых сегментов",
    uses: ["silero-vad + torch"],
    output: "list[tuple[float, float]]  # (start_sec, end_sec)"
  },
  "transcriber": {
    role: "транскрипция голосовых сегментов",
    uses: ["openai-whisper (tiny/base)"],
    output: "list[TranscriptSegment(start_sec, end_sec, text)]"
  },
  "classifier": {
    role: "LLM-классификация цитат по этапам UJ (один промпт на видео)",
    uses: ["MiniMax API via HTTP, fibonacci retry"],
    output: "ClassifiedReport(stage_a, stage_b, stage_c)"
  },
  "reporter": {
    role: "запись результата в текстовый файл",
    output: "report_{slug}.txt"
  },
  "tmp_manager": {
    role: "управление временными файлами",
    policy: "удалять video + audio WAV после успешной транскрипции"
  }
}
```

---

## ACTION

### Общий сценарий (Happy Path)

```sudo
UXVideoTranscriber = {
  scope: "CLI-приложение, последовательная обработка видео, CPU-first (GPU опционально), verbose вывод в консоль",

  main_scenario: {
    trigger: "python -m uxvt links.txt",
    steps: [
      "1. Прочитать links.txt — список записей (одна на строку): запись — либо URL (https://...), либо путь к локальному видеофайлу; пропускать пустые строки и комментарии (#)",
      "2. Для каждой записи последовательно определить тип источника и получить video_file:",
      "   2a-url. Если запись — URL cloud.mail.ru: скачать через public API (httpx streaming); slug из финального URL после редиректа; файл помечается как tmp (удалить после транскрипции)",
      "   2a-local. Если запись — локальный путь: проверить существование файла; slug из имени файла (Path.stem → slugify); файл НЕ является tmp (не удалять)",
      "   2b. Извлечь аудиодорожку ffmpeg -> tmp WAV 16kHz mono",
      "   2c. Определить голосовые сегменты через Silero VAD",
      "   2d. Транскрибировать каждый сегмент через Whisper (tiny или base — конфиг)",
      "   2e. Собрать список цитат с метками времени (формат hh:mm:ss)",
      "   2f. Удалить tmp-файлы (видео + WAV)",
      "   2g. Если цитат нет — пометить 'голосовых комментариев не обнаружено', сохранить report",
      "   2h. Иначе — отправить все цитаты одним промптом в MiniMax LLM API",
      "   2i. LLM возвращает JSON с классификацией по этапам A/B/C",
      "   2j. Сформировать и сохранить report_{slug}.txt",
      "3. Вывести итоговую сводку в консоль: обработано/ошибок/пропущено",
      "ТРЕБОВАНИЕ: на каждом шаге выводить в консоль (stdout) текущее действие с префиксом [N/M] и именем файла/slug"
    ],
    data_flow: "links.txt -> Resolver(URL|path) -> [Downloader(httpx)|LocalReader] -> video_file -> AudioExtractor -> audio_wav -> VAD -> segments -> Whisper -> quotes -> MiniMax LLM -> ClassifiedReport -> report_{slug}.txt"
  },

  edge_scenarios: {
    no_speech:            "видео без голоса — report с пометкой 'голосовых комментариев не обнаружено'",
    download_error:       "ошибка скачивания URL — пропустить, записать ошибку в консоль, создать report с ошибкой",
    local_not_found:      "локальный путь не существует — пропустить, записать ошибку в консоль, создать report с ошибкой",
    local_not_video:      "локальный файл существует, но расширение не поддерживается ffmpeg — предупреждение в консоль, AudioExtractionError в report",
    llm_error:            "исчерпаны попытки retry к MiniMax API — сохранить цитаты с временными метками без классификации, предупредить в консоль",
    partial_stage:        "этап UJ без цитат — указать 'нет комментариев по этапу'",
    empty_links:          "пустой файл links.txt — завершить с информационным сообщением, код выхода 0",
    ffmpeg_missing:       "ffmpeg не найден в PATH — немедленно завершить с ошибкой, код выхода 1",
    mixed_input:          "файл содержит и URL, и локальные пути — обрабатывать каждую запись согласно типу, итоговая сводка показывает источник"
  }
}
```

### Data flow (детально)

```
links.txt
  │  (URL или локальный путь — одна запись на строку)
  ▼
[Resolver: is_url(entry)?]
  │
  ├─ URL (https://cloud.mail.ru/...) ──► [Downloader: httpx API]
  │                                           │  slug ← финальный URL
  │                                           ▼
  │                                      video_file  (tmp → удалить)
  │
  └─ локальный путь ───────────────────► проверить Path.exists()
                                              │  slug ← Path(path).stem → slugify
                                              ▼
                                         video_file  (не tmp → не удалять)
  │
  ▼
[AudioExtractor: ffmpeg subprocess]
  ▼
audio_{slug}.wav  16kHz mono (tmp)
  ▼
[VAD: Silero VAD + torch]
  ▼
[(start_sec, end_sec), ...]
  ▼
[Transcriber: Whisper tiny/base]
  ▼
[TranscriptSegment(start, end, text), ...]
  │
  ├─ если список пуст → report "голосовых комментариев не обнаружено"
  │
  ▼
[Classifier: MiniMax API, 1 промпт, fibonacci retry]
  ▼
ClassifiedReport { stage_a: [...], stage_b: [...], stage_c: [...] }
  ▼
[Reporter]
  ▼
report_{slug}.txt  (постоянный)
```

### Формат выходного файла (пример)

```
Видео: 5. Галина - Вайлдберриз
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

---

## ARCHITECTURAL DECISIONS

### ADR-1: Последовательная обработка видео

**Решение:** обрабатывать видео строго последовательно (одно за другим).

**Причины:**
- Whisper (CPU) и Silero VAD потребляют значительные ресурсы CPU/RAM; параллельный запуск вызовет деградацию производительности или OOM на рядовых машинах
- Упрощает обработку ошибок: сбой одного видео не влияет на остальные
- Снижает сложность кода и упрощает тестирование

**Альтернатива отклонена:** `concurrent.futures.ThreadPoolExecutor` — отклонена из-за ресурсоёмкости локальных ML-моделей и сложности изоляции ошибок.

---

### ADR-2: Удаление временных файлов после транскрипции

**Решение:** видео и WAV-файлы удалять сразу после завершения транскрипции (шаг 2f), независимо от результата классификации. Единственный постоянный артефакт — `report_{slug}.txt`.

**Причины:**
- Видеофайлы могут занимать сотни МБ; накопление при обработке длинного списка недопустимо
- Транскрипция — единственная операция, требующая аудио; после неё файлы не нужны

**Механизм:** Python `contextlib.contextmanager` + `pathlib.Path.unlink(missing_ok=True)`.  
**Гарантия:** удаление происходит в блоке `finally` — даже при исключении на шаге классификации.

**Альтернатива отклонена:** хранение tmp в `/tmp` с расчётом на OS cleanup — отклонена, ненадёжно при длинных сессиях.

---

### ADR-3: Fibonacci Retry для MiniMax API

**Решение:** использовать стратегию повторных попыток с задержкой по числам Фибоначчи.

**Параметры (конфигурируемые через env):**

| Параметр | Env-переменная | Default |
|----------|----------------|---------|
| Макс. попыток | `MINIMAX_MAX_RETRIES` | `5` |
| Начальная задержка (сек) | `MINIMAX_RETRY_BASE_DELAY_SEC` | `1.0` |
| Макс. задержка (сек) | `MINIMAX_RETRY_MAX_DELAY_SEC` | `60.0` |

**Последовательность задержек** (при base=1): 1, 1, 2, 3, 5, 8 ... (ограничено `max_delay`).

**Причины:**
- Fibonacci обеспечивает умеренный рост задержки — агрессивнее линейного, мягче экспоненциального
- Снижает нагрузку на API при временной недоступности

**Ретраиться при:** HTTP 429, 500, 502, 503, 504, `httpx.TimeoutException`, `httpx.ConnectError`.  
**Не ретраиться при:** HTTP 400, 401, 403, 422 (клиентские ошибки — смысла нет).

**Альтернатива отклонена:** экспоненциальный backoff — отклонён как избыточно агрессивный для нетребовательного CLI.

---

### ADR-4: Один промпт на видео для LLM-классификации

**Решение:** все цитаты из одного видео отправляются в MiniMax API единым запросом.

**Структура промпта:**
- System prompt: описание задачи, три этапа UJ (A/B/C) с описанием, инструкция вернуть JSON
- User message: нумерованный список цитат с временными метками

**LLM возвращает JSON:**
```json
{
  "stage_a": [{"timestamp": "00:01:12", "quote": "..."}],
  "stage_b": [{"timestamp": "00:05:30", "quote": "..."}],
  "stage_c": [{"timestamp": "00:08:03", "quote": "..."}]
}
```

**Причины:**
- Минимизирует количество API-запросов (→ стоимость и latency)
- Позволяет LLM использовать контекст всего видео при классификации
- Упрощает retry: один запрос — одна точка восстановления

**Риск:** превышение context window при очень длинном видео (>1 ч, много цитат).  
**Митигация:** если суммарная длина цитат превышает `MINIMAX_MAX_PROMPT_CHARS` (default: `8000`), разбить на батчи по этапам с merge результатов. [UNVERIFIED: реальный context window MiniMax 2.5]

**Альтернатива отклонена:** один запрос на цитату — отклонён как дорогой и медленный.

---

### ADR-5: Slug из финального URL после редиректа

**Решение:** имя файла извлекается из финального URL после цепочки 301-редиректов, которую
выполняет cloud.mail.ru при скачивании. `Content-Disposition` содержит только `attachment`
без `filename=` — использовать его нельзя. [VERIFIED: curl]

**Алгоритм:**
1. Выполнить `GET {base_url}/{weblink}` с `follow_redirects=True` через `httpx`
2. Взять `response.url` (финальный URL после всех редиректов)
3. Извлечь последний сегмент пути: `Path(urllib.parse.urlparse(str(response.url)).path).stem`
4. Применить `urllib.parse.unquote` для декодирования URL-encoded символов
5. Применить `slugify` из `python-slugify[unidecode]`: транслитерация кириллицы + нормализация
6. Если финальный URL не содержит имени файла — использовать `md5(original_url)[:8]` как fallback

**Пример:**
- Финальный URL заканчивается на: `.../no/5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0%20-%20%D0%92%D0%B0%D0%B9%D0%BB%D0%B4%D0%B1%D0%B5%D1%80%D1%80%D0%B8%D0%B7.MP4`
- После `unquote`: `5 Галина - Вайлдберриз.MP4`
- После `slugify`: `5-galina-vajldberriz` (или аналог в зависимости от конфига slugify)

**Требование к транслитерации:** использовать библиотеку `python-slugify[unidecode]`.

**Замечание по cloud.mail.ru API:** [VERIFIED: curl]
- `GET /api/v2/file?weblink={id}` — возвращает метаданные (имя, размер) без авторизации
- `GET /api/v2/dispatcher?weblink={id}` — возвращает `weblink_get[0].url` без авторизации
- Сервер поддерживает Range-запросы (HTTP 206) — стриминговая загрузка безопасна

---

### Verbose Console Output (обязательно)

Приложение должно выводить в консоль (`stdout`) все значимые шаги обработки. Пользователь всегда видит, что происходит прямо сейчас.

**Формат строк прогресса:**

```
[1/3] 🔗 https://cloud.mail.ru/public/1DKe/UZ3SBsysM
[1/3] ⬇  Скачивание... (562 МБ)
[1/3] ✓  Скачано → tmp/5-galina-wildberries.mp4
[1/3] 🎵 Извлечение аудио (ffmpeg)...
[1/3] ✓  Аудио готово → tmp/5-galina-wildberries.wav
[1/3] 🔊 Детекция голоса (Silero VAD)...
[1/3] ✓  Найдено голосовых сегментов: 12
[1/3] 📝 Транскрипция (Whisper base)...
[1/3] ✓  Распознано цитат: 8
[1/3] 🤖 Классификация по этапам UJ (MiniMax)...
[1/3] ✓  Классификация готова (A:3, B:2, C:3)
[1/3] 💾 Сохранено → output/report_5-galina-wildberries.txt
[1/3] 🗑  Временные файлы удалены

[2/3] 📁 /home/user/videos/5_galina_zoozavr.MP4  ← локальный файл
...

════════════════════════════════════════
✅ Обработано: 2  ❌ Ошибок: 0  ⏭  Пропущено: 0
Результаты сохранены в: ./output/
```

**Специальные случаи:**
- При скачивании — показывать прогресс-бар или периодический вывод `... X МБ / Y МБ` (каждые 10%)
- При retry LLM — `[1/3] ⚠  LLM retry 2/5, ожидание 2s...`
- При ошибке — `[1/3] ❌ Ошибка: <сообщение>`
- Если голоса нет — `[1/3] 🔇 Голосовых комментариев не обнаружено`

**Реализация:** `print()` допустим для прогресс-вывода (это UI-слой, не бизнес-логика). Для структурированных логов бизнес-логики — `logging` как обычно. Разделять: `progress.py` — для `print`-вывода прогресса, `logging` — для диагностики.

---

## 📊 OBSERVABILITY & METRICS

### Бизнес-метрики

| Метрика | Описание | Как измерять | Целевое значение |
|---------|----------|--------------|-----------------|
| Видео обработано успешно | Кол-во файлов report_*.txt создано без ошибок | Счётчик в `main` | 100% от списка (при доступных URL) |
| Цитат извлечено на видео | Кол-во TranscriptSegment с непустым text | Счётчик в reporter | Зависит от материала |
| Видео без голоса | Кол-во видео с 0 цитат | Счётчик в reporter | < 20% от списка |

### Технические метрики

| Метрика | Тип | Где эмитировать | Порог внимания |
|---------|-----|-----------------|----------------|
| `download.duration_sec` | Gauge (log) | `downloader` | > 120s — warn |
| `transcription.duration_sec` | Gauge (log) | `transcriber` | > 300s — warn |
| `llm.request_duration_sec` | Gauge (log) | `classifier` | > 30s — warn |
| `llm.retry_count` | Counter (log) | `classifier` | > 3 — warn |
| `pipeline.error_count` | Counter (log) | `main` | > 0 — error log |

### Console Progress Plan

| Шаг | Prefix | Иконка | Сообщение |
|-----|--------|--------|-----------|
| Начало записи | `[N/M]` | 🔗 / 📁 | URL или путь к файлу |
| Скачивание начато | `[N/M]` | ⬇ | `Скачивание... (X МБ)` |
| Скачивание завершено | `[N/M]` | ✓ | `Скачано → {path}` |
| ffmpeg запущен | `[N/M]` | 🎵 | `Извлечение аудио (ffmpeg)...` |
| ffmpeg готов | `[N/M]` | ✓ | `Аудио готово → {path}` |
| VAD запущен | `[N/M]` | 🔊 | `Детекция голоса (Silero VAD)...` |
| VAD завершён | `[N/M]` | ✓ | `Найдено голосовых сегментов: N` |
| Нет голоса | `[N/M]` | 🔇 | `Голосовых комментариев не обнаружено` |
| Whisper запущен | `[N/M]` | 📝 | `Транскрипция (Whisper {model})...` |
| Whisper завершён | `[N/M]` | ✓ | `Распознано цитат: N` |
| LLM запрос | `[N/M]` | 🤖 | `Классификация по этапам UJ (MiniMax)...` |
| LLM retry | `[N/M]` | ⚠ | `LLM retry {n}/{max}, ожидание {delay}s...` |
| LLM готов | `[N/M]` | ✓ | `Классификация готова (A:{n}, B:{n}, C:{n})` |
| LLM ошибка | `[N/M]` | ❌ | `Классификация недоступна, цитаты сохранены без этапов` |
| Сохранено | `[N/M]` | 💾 | `Сохранено → {report_path}` |
| Очистка tmp | `[N/M]` | 🗑 | `Временные файлы удалены` |
| Ошибка записи | `[N/M]` | ❌ | `Ошибка: {message}` |

**Итоговая строка** (после всех записей):
```
════════════════════════════════════════
✅ Обработано: N  ❌ Ошибок: N  ⏭  Пропущено: N
Результаты сохранены в: {output_dir}
```

### Logging Plan

| Компонент | Уровень | Что логировать | Пример ключа |
|-----------|---------|----------------|--------------|
| `main` | `info` | Старт обработки URL | `"pipeline_started"` |
| `downloader` | `info` | Скачивание завершено (slug, size_mb) | `"download_completed"` |
| `downloader` | `error` | Ошибка скачивания | `"download_failed"` |
| `audio_extractor` | `debug` | ffmpeg команда и код возврата | `"ffmpeg_executed"` |
| `audio_extractor` | `error` | ffmpeg завершился с ошибкой | `"ffmpeg_failed"` |
| `vad` | `debug` | Кол-во найденных сегментов | `"vad_segments_detected"` |
| `transcriber` | `info` | Транскрипция завершена (кол-во цитат) | `"transcription_done"` |
| `classifier` | `info` | LLM запрос отправлен (attempt N) | `"llm_request_sent"` |
| `classifier` | `warning` | Retry попытка (N из M) | `"llm_retry_attempt"` |
| `classifier` | `error` | Исчерпаны попытки | `"llm_retries_exhausted"` |
| `tmp_manager` | `debug` | Удаление tmp-файла | `"tmp_file_removed"` |
| `reporter` | `info` | Report сохранён (path) | `"report_saved"` |
| `progress` | `—` | Все шаги прогресса через `print()` | console UI layer |
| `main` | `info` | Итоговая сводка (ok/error/skipped) | `"pipeline_summary"` |

**Обязательные structured поля:**
- `url` — исходный URL видео
- `slug` — определённый slug файла
- `operation` — имя текущего шага pipeline
- `error_type` — при ошибках

### Observability Checklist

- [x] Бизнес-метрики определены (≥ 2)
- [x] Технические метрики определены (latency/errors)
- [x] Logging plan покрывает success + failure + retry
- [x] Structured поля определены (url/slug/operation/error_type)
- [x] PII исключены из логов (имена в slug — только slug, не персональные данные)
- [x] Console progress plan определён (все шаги покрыты сообщениями)
- [ ] Dashboards/alerts — не применимо для CLI-инструмента

---

## EVALUATION

### Acceptance Criteria (TDD — до реализации)

```sudo
AcceptanceCriteria = {

  "Чтение файла со ссылками — только URL": {
    given: "файл links.txt с 3 URL и 1 пустой строкой",
    when:  "вызов read_links('links.txt')",
    then:  ["возвращает список из 3 строк без пустых", "пропускает строки начинающиеся с #"]
  },

  "Чтение файла со ссылками — смешанный ввод": {
    given: "файл links.txt содержит 1 URL и 1 локальный путь и 1 строку-комментарий",
    when:  "вызов read_links('links.txt')",
    then:  ["возвращает список из 2 строк", "комментарий пропущен", "порядок сохранён"]
  },

  "Определение типа источника — URL": {
    given: "строка 'https://cloud.mail.ru/public/1DKe/UZ3SBsysM'",
    when:  "вызов is_url(entry)",
    then:  ["возвращает True"]
  },

  "Определение типа источника — локальный путь": {
    given: "строка '/home/user/videos/galina.mp4'",
    when:  "вызов is_url(entry)",
    then:  ["возвращает False"]
  },

  "Локальный файл — happy path": {
    given: "строка с путём к существующему видеофайлу",
    when:  "вызов resolve_local_video(path_str)",
    then:  [
      "возвращает VideoSourceResult(path=Path(path_str), slug=<slugified stem>, is_local=True)",
      "slug — транслитерированный Path.stem без спецсимволов",
      "HTTP-запросы НЕ выполняются"
    ]
  },

  "Локальный файл — не найден": {
    given: "строка с путём к несуществующему файлу",
    when:  "вызов resolve_local_video(path_str)",
    then:  ["бросает LocalFileNotFoundError с путём в сообщении"]
  },

  "Slug из имени локального файла": {
    given: "локальный путь '/data/5 Галина - Зоозавр.MP4'",
    when:  "вызов extract_slug_from_path(path_str)",
    then:  ["возвращает строку без кириллицы и спецсимволов", "результат не пустой"]
  },

  "cleanup_tmp — локальный файл не удаляется": {
    given: "VideoSourceResult с is_local=True и audio_path к WAV",
    when:  "контекст-менеджер cleanup_tmp завершился",
    then:  [
      "исходный видеофайл НЕ удалён (is_local=True)",
      "tmp WAV-файл удалён"
    ]
  },

  "cleanup_tmp — скачанный файл удаляется": {
    given: "VideoSourceResult с is_local=False и audio_path к WAV",
    when:  "контекст-менеджер cleanup_tmp завершился",
    then:  [
      "скачанный видеофайл удалён (is_local=False)",
      "tmp WAV-файл удалён"
    ]
  },

  "resolve_video_source — маршрутизация по URL": {
    given: "entry = 'https://cloud.mail.ru/public/1DKe/UZ3SBsysM'",
    when:  "вызов resolve_video_source(entry, dest_dir, settings) с мок httpx",
    then:  ["вызван download_video", "возвращает VideoSourceResult(is_local=False)"]
  },

  "resolve_video_source — маршрутизация по локальному пути": {
    given: "entry = '/data/video.mp4', файл существует",
    when:  "вызов resolve_video_source(entry, dest_dir, settings)",
    then:  ["HTTP-запросы НЕ выполняются", "возвращает VideoSourceResult(is_local=True)"]
  },

  "Скачивание видео — happy path": {
    given: "валидный URL вида https://cloud.mail.ru/public/{id}",
    when:  "вызов download_video(url, dest_dir) с мок httpx-ответами",
    then:  [
      "выполняет GET /api/v2/file?weblink={id} для получения метаданных",
      "выполняет GET /api/v2/dispatcher?weblink={id} для получения base URL",
      "выполняет стриминговый GET финального URL",
      "возвращает VideoDownloadResult(path=Path, slug=str)",
      "файл существует по указанному path"
    ]
  },

  "Slug из финального URL": {
    given: "финальный URL заканчивается на /no/5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0%20-%20%D0%92%D0%B0%D0%B9%D0%BB%D0%B4%D0%B1%D0%B5%D1%80%D1%80%D0%B8%D0%B7.MP4",
    when:  "вызов extract_slug_from_url(final_url)",
    then:  ["возвращает строку без спецсимволов", "транслитерация кириллицы выполнена", "результат не пустой"]
  },

  "Slug fallback при отсутствии имени в URL": {
    given: "финальный URL не содержит читаемого имени файла",
    when:  "вызов extract_slug_from_url(final_url, original_url)",
    then:  ["возвращает md5(original_url)[:8]", "результат не пустой"]
  },

  "Извлечение аудио": {
    given: "путь к существующему видеофайлу",
    when:  "вызов extract_audio(video_path, output_dir)",
    then:  [
      "создаёт WAV файл 16kHz mono",
      "возвращает Path к WAV",
      "при ошибке ffmpeg бросает AudioExtractionError"
    ]
  },

  "Удаление tmp-файлов": {
    given: "video_path и audio_path существуют",
    when:  "контекст-менеджер cleanup_tmp завершился (успех или исключение)",
    then:  ["оба файла удалены", "missing_ok=True не бросает исключение если файл уже удалён"]
  },

  "VAD: нет голоса": {
    given: "WAV-файл с тишиной или шумом без речи",
    when:  "вызов detect_voice_segments(audio_path)",
    then:  ["возвращает пустой список []"]
  },

  "VAD: есть голос": {
    given: "WAV-файл с речью",
    when:  "вызов detect_voice_segments(audio_path)",
    then:  ["возвращает список tuple (start_sec, end_sec)", "start < end для каждого сегмента"]
  },

  "Транскрипция сегментов": {
    given: "список из 2 сегментов (start, end) и путь к WAV",
    when:  "вызов transcribe_segments(audio_path, segments)",
    then:  [
      "возвращает list[TranscriptSegment]",
      "каждый сегмент имеет непустой text (при наличии речи)",
      "start_sec и end_sec соответствуют входным сегментам"
    ]
  },

  "Нет цитат после транскрипции": {
    given: "пустой список TranscriptSegment",
    when:  "pipeline продолжает обработку",
    then:  [
      "классификатор НЕ вызывается",
      "report содержит строку 'голосовых комментариев не обнаружено'"
    ]
  },

  "LLM классификация - happy path": {
    given: "список из 3 TranscriptSegment и корректный MINIMAX_API_KEY",
    when:  "вызов classify_quotes(segments) с мок-ответом API",
    then:  [
      "возвращает ClassifiedReport с тремя этапами",
      "каждый этап — list[ClassifiedQuote(timestamp, quote)]",
      "все входные цитаты присутствуют в выходе"
    ]
  },

  "LLM классификация - пустой этап": {
    given: "LLM вернул stage_b: []",
    when:  "вызов format_report(report)",
    then:  ["секция этапа B содержит 'нет комментариев по этапу'"]
  },

  "LLM retry fibonacci": {
    given: "API возвращает HTTP 429 первые 2 раза, затем 200",
    when:  "вызов classify_quotes(segments)",
    then:  [
      "итого 3 попытки",
      "задержки между попытками соответствуют fibonacci(base=1): 1s, 1s",
      "финальный результат успешен"
    ]
  },

  "LLM retry исчерпан": {
    given: "API всегда возвращает HTTP 503, MINIMAX_MAX_RETRIES=3",
    when:  "вызов classify_quotes(segments)",
    then:  [
      "бросает LLMClassificationError после 3 попыток",
      "report содержит цитаты с метками времени без классификации"
    ]
  },

  "Формат временной метки": {
    given: "TranscriptSegment(start_sec=72.5, ...)",
    when:  "вызов format_timestamp(72.5)",
    then:  ["возвращает '00:01:12'"]
  },

  "Запись report в файл": {
    given: "ClassifiedReport и output_dir",
    when:  "вызов save_report(report, output_dir, slug)",
    then:  [
      "файл report_{slug}.txt создан в output_dir",
      "содержит заголовок с URL и датой обработки",
      "содержит секции для всех трёх этапов A/B/C"
    ]
  },

  "Обработка ошибки скачивания": {
    given: "URL недоступен",
    when:  "pipeline обрабатывает URL",
    then:  [
      "ошибка логируется с уровнем ERROR",
      "создаётся report с описанием ошибки",
      "следующий URL обрабатывается нормально"
    ]
  }
}
```

---

### Edge Cases

| Условие | Ожидаемое поведение |
|---------|---------------------|
| `links.txt` не найден | `FileNotFoundError` с понятным сообщением, код выхода 1 |
| cloud.mail.ru API вернул не-200 на /dispatcher | `DownloadError` с HTTP-статусом в сообщении |
| Финальный редирект недоступен (сеть) | `DownloadError`, report с описанием ошибки |
| Локальный путь не существует | `LocalFileNotFoundError`, report с описанием ошибки, pipeline продолжается |
| Локальный путь существует, расширение не видео | предупреждение в консоль, `AudioExtractionError` в report |
| Локальный путь — относительный (`./videos/file.mp4`) | разрешить через `Path.resolve()` перед валидацией |
| `links.txt` пустой | Информационное сообщение, код выхода 0 |
| Смешанный ввод (URL + путь) | каждая запись обрабатывается согласно типу, сводка отражает оба |
| `ffmpeg` не в PATH | Немедленный выход с `SystemExit(1)`, сообщение об ошибке |
| Видео без аудиодорожки | `AudioExtractionError`, report с описанием ошибки |
| Whisper не может распознать | Возвращает пустой `text`, сегмент игнорируется |
| MiniMax вернул невалидный JSON | `LLMClassificationError`, report без классификации |
| `MINIMAX_API_KEY` не задан | `ValidationError` при старте Settings, выход с кодом 1 |
| Промпт превышает `MINIMAX_MAX_PROMPT_CHARS` | Разбить на батчи по `MINIMAX_BATCH_SIZE` цитат, смёржить результаты |
| slug не уникален (два одинаковых видео) | Добавить суффикс `_{n}` к slug |

---

### E2E Scenarios (Gherkin)

```gherkin
Feature: UX Video Transcriber Pipeline

  Scenario: Полная обработка одного видео по URL с голосом
    Given файл links.txt содержит одну валидную ссылку cloud.mail.ru
    And httpx успешно скачивает видео через cloud.mail.ru API (мок)
    And ffmpeg успешно извлекает аудио (мок)
    And Silero VAD обнаруживает 3 голосовых сегмента (мок)
    And Whisper транскрибирует 3 цитаты с метками времени (мок)
    And MiniMax API возвращает корректный JSON с классификацией (мок)
    When запускается "python -m uxvt links.txt"
    Then в output_dir создан файл report_{slug}.txt
    And файл содержит секции ЭТАП A, ЭТАП B, ЭТАП C
    And скачанные tmp-файлы (видео + WAV) удалены
    And код выхода 0

  Scenario: Полная обработка локального видеофайла с голосом
    Given файл links.txt содержит путь к существующему локальному видеофайлу
    And ffmpeg успешно извлекает аудио (мок)
    And Silero VAD обнаруживает 2 голосовых сегмента (мок)
    And Whisper транскрибирует 2 цитаты с метками времени (мок)
    And MiniMax API возвращает корректный JSON с классификацией (мок)
    When запускается "python -m uxvt links.txt"
    Then в output_dir создан файл report_{slug}.txt
    And slug сформирован из имени локального файла
    And исходный локальный видеофайл НЕ удалён
    And tmp WAV-файл удалён
    And код выхода 0

  Scenario: Смешанный ввод — URL и локальный путь
    Given файл links.txt содержит URL на первой строке и локальный путь на второй
    And URL скачивается успешно (мок httpx)
    And локальный файл существует
    And оба видео успешно транскрибируются и классифицируются (мок)
    When запускается "python -m uxvt links.txt"
    Then созданы два report-файла с разными slug
    And скачанный по URL tmp-файл удалён
    And локальный видеофайл НЕ удалён
    And в консоль выведено: обработано 2, ошибок 0
    And код выхода 0

  Scenario: Локальный файл не найден
    Given файл links.txt содержит путь к несуществующему файлу
    When запускается "python -m uxvt links.txt"
    Then создан report с описанием ошибки LocalFileNotFoundError
    And в консоль выведено: обработано 0, ошибок 1
    And код выхода 0
</thinking>

  Scenario: Видео без голосовых комментариев
    Given файл links.txt содержит одну ссылку
    And Silero VAD не обнаруживает голосовых сегментов (мок)
    When запускается "python -m uxvt links.txt"
    Then в output_dir создан report_{slug}.txt
    And report содержит "голосовых комментариев не обнаружено"
    And MiniMax API НЕ вызывался
    And код выхода 0

  Scenario: Ошибка скачивания одного из двух видео
    Given links.txt содержит два URL
    And первый URL недоступен (мок ошибки)
    And второй URL скачивается и обрабатывается успешно (мок)
    When запускается "python -m uxvt links.txt"
    Then создан report для второго видео
    And для первого видео создан report с описанием ошибки
    And в консоль выведено: обработано 1, ошибок 1
    And код выхода 0

  Scenario: Исчерпаны retry к MiniMax API
    Given цитаты успешно извлечены
    And MiniMax API возвращает HTTP 503 на все попытки (мок)
    When запускается "python -m uxvt links.txt"
    Then создан report_{slug}.txt
    And report содержит все цитаты с метками времени
    And report содержит предупреждение об ошибке классификации
    And классификация по этапам A/B/C отсутствует
    And код выхода 0

  Scenario: Fibonacci retry — успех на 3-й попытке
    Given MiniMax API возвращает HTTP 429 дважды, затем HTTP 200 (мок)
    When вызывается classify_quotes(segments)
    Then выполнено ровно 3 HTTP-запроса
    And задержки между запросами: ~1s и ~1s (fibonacci base=1)
    And возвращён корректный ClassifiedReport
```

---

### Evaluation Checklist

- [x] Edge case: пустой список цитат обработан
- [x] Edge case: невалидный JSON от LLM обработан
- [x] Edge case: отсутствующий Content-Disposition обработан
- [x] Edge case: локальный файл не найден обработан
- [x] Edge case: смешанный ввод (URL + локальный путь) обработан
- [x] Edge case: is_local=True — файл не удаляется в cleanup_tmp
- [x] Edge case: ffmpeg не в PATH обработан
- [x] Unit-сценарии описаны для каждого компонента
- [x] Integration-сценарии описаны (pipeline end-to-end)
- [x] E2E Gherkin сценарии написаны
- [x] Все внешние вызовы покрыты моками в тестах

---

## RESULT

### Структура проекта (включая тестовые материалы)

```
uxvt/
├── src/
│   └── uxvt/
│       ├── __main__.py          # точка входа: python -m uxvt
│       ├── cli.py               # разбор аргументов CLI (argparse)
│       ├── settings.py          # Settings (pydantic-settings)
│       ├── pipeline.py          # оркестратор: последовательная обработка
│       ├── downloader.py        # скачивание видео, извлечение slug
│       ├── audio_extractor.py   # ffmpeg subprocess wrapper
│       ├── vad.py               # Silero VAD wrapper
│       ├── transcriber.py       # Whisper wrapper
│       ├── classifier.py        # MiniMax API client + fibonacci retry
│       ├── reporter.py          # форматирование и запись report_*.txt
│       ├── tmp_manager.py       # контекст-менеджер очистки tmp-файлов
│       ├── progress.py          # verbose console output (print-based UI layer)
│       ├── models.py            # dataclasses/Pydantic модели
│       └── exceptions.py        # доменные исключения
├── tests/
│   ├── conftest.py              # фикстуры: video_file_path, tmp_path и др.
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
│       ├── conftest.py          # фикстура video_file_path → videos/*.MP4
│       └── test_pipeline.py
├── videos/                      # тестовые видео (в .gitignore, не коммитятся)
│   ├── 5_galina_wildberries.MP4
│   └── 5_galina_zoozavr.MP4
├── output/                      # результаты (в .gitignore)
├── tmp/                         # временные файлы (в .gitignore)
├── pyproject.toml
├── .env.example
├── .gitignore
└── README.md
```

---

### Модели данных (`models.py`)

```python
# Сегмент голосовой речи, обнаруженный VAD
@dataclass
class VoiceSegment:
    start_sec: float   # начало сегмента в секундах
    end_sec: float     # конец сегмента в секундах

# Результат транскрипции одного голосового сегмента
@dataclass
class TranscriptSegment:
    start_sec: float   # начало в секундах
    end_sec: float     # конец в секундах
    text: str          # распознанный текст

# Одна классифицированная цитата
@dataclass
class ClassifiedQuote:
    timestamp: str     # формат "hh:mm:ss"
    quote: str         # текст цитаты

# Результат классификации всех цитат видео по этапам UJ
@dataclass
class ClassifiedReport:
    url: str
    slug: str
    processed_at: str                       # ISO date строка
    stage_a: list[ClassifiedQuote]          # Поиск и выбор
    stage_b: list[ClassifiedQuote]          # Изучение карточки
    stage_c: list[ClassifiedQuote]          # Оформление заказа
    no_speech: bool = False                 # True если цитат не обнаружено
    classification_error: str | None = None # сообщение если LLM недоступен

# Результат разрешения источника видео (URL или локальный файл)
@dataclass
class VideoSourceResult:
    path: Path        # путь к видеофайлу
    slug: str         # slug для именования report
    is_local: bool    # True — локальный файл (не удалять), False — скачанный (tmp, удалить)

# Итоговая сводка по всему запуску
@dataclass
class PipelineSummary:
    total: int
    succeeded: int
    failed: int
    skipped: int
```

---

### Сигнатуры публичного API

**`settings.py`**
```python
class Settings(BaseSettings):
    minimax_api_key: str                   # обязательный, из env
    minimax_api_url: str                   # default: "https://api.minimax.chat/v1/text/chatcompletion_v2"
    minimax_model: str                     # default: "MiniMax-Text-01"
    minimax_max_retries: int               # default: 5
    minimax_retry_base_delay_sec: float    # default: 1.0
    minimax_retry_max_delay_sec: float     # default: 60.0
    minimax_max_prompt_chars: int          # default: 8000
    minimax_batch_size: int               # default: 50
    whisper_model: str                     # default: "base", варианты: tiny/base
    output_dir: Path                       # default: Path("./output")
    tmp_dir: Path                          # default: Path("./tmp")
    videos_dir: Path                       # default: Path("./videos") — папка с тестовыми видео
    log_level: str                         # default: "INFO"
    verbose: bool                          # default: True — verbose console output включён
```

**`downloader.py`**
```python
def resolve_video_source(entry: str, dest_dir: Path, settings: Settings) -> VideoSourceResult:
    """Определяет тип записи (URL или локальный путь) и возвращает VideoSourceResult.
    
    - URL (https://...): скачивает через cloud.mail.ru API, is_local=False
    - Локальный путь: проверяет существование, is_local=True
    
    Raises: DownloadError если URL недоступен или скачивание не удалось.
    Raises: LocalFileNotFoundError если локальный путь не существует."""
    ...

def download_video(url: str, dest_dir: Path, settings: Settings) -> VideoSourceResult:
    """Скачивает видео через cloud.mail.ru public API.
    
    Шаги:
    1. GET /api/v2/file?weblink={id}       — получить метаданные
    2. GET /api/v2/dispatcher?weblink={id} — получить base download URL
    3. GET {base}/{weblink} (стриминг)     — скачать файл, slug из финального URL
    
    Raises: DownloadError при любой HTTP/сетевой ошибке.
    """
    ...

def resolve_local_video(path_str: str) -> VideoSourceResult:
    """Валидирует локальный путь к видеофайлу, формирует slug из имени файла.
    slug = slugify(Path(path_str).stem) с транслитерацией.
    Raises: LocalFileNotFoundError если файл не существует."""
    ...

def is_url(entry: str) -> bool:
    """Возвращает True если запись начинается с http:// или https://."""
    ...

def extract_weblink_id(url: str) -> str:
    """Извлекает идентификатор weblink из URL вида https://cloud.mail.ru/public/{owner}/{id}.
    Raises: ValueError если URL не соответствует ожидаемому формату."""
    ...

def extract_slug_from_url(final_url: str, original_url: str = "") -> str:
    """Извлекает slug из финального URL после редиректов.
    Декодирует URL-encoding, транслитерирует кириллицу через python-slugify.
    Fallback: md5(original_url)[:8] если имя не извлечено."""
    ...

def extract_slug_from_path(local_path: str) -> str:
    """Извлекает slug из имени локального файла: Path(local_path).stem → slugify."""
    ...
```

**`audio_extractor.py`**
```python
def extract_audio(video_path: Path, output_dir: Path) -> Path:
    """Извлекает аудио через ffmpeg, возвращает путь к WAV 16kHz mono.
    Raises: AudioExtractionError при ненулевом коде возврата ffmpeg."""
    ...

def check_ffmpeg_available() -> None:
    """Проверяет наличие ffmpeg в PATH.
    Raises: SystemExit(1) если не найден."""
    ...
```

**`vad.py`**
```python
def detect_voice_segments(audio_path: Path) -> list[VoiceSegment]:
    """Запускает Silero VAD, возвращает список голосовых сегментов.
    Возвращает [] если голос не обнаружен."""
    ...
```

**`transcriber.py`**
```python
def transcribe_segments(
    audio_path: Path,
    segments: list[VoiceSegment],
    model_name: str,
) -> list[TranscriptSegment]:
    """Транскрибирует каждый голосовой сегмент через Whisper Python API.
    
    Использует whisper.load_model(model_name) и model.transcribe().
    CLI-команда `whisper` доступна для ручной проверки отдельных файлов:
        whisper audio.wav --model base --language Russian
    
    Игнорирует сегменты с пустым результатом."""
    ...
```

**`classifier.py`**
```python
def classify_quotes(
    segments: list[TranscriptSegment],
    url: str,
    settings: Settings,
) -> ClassifiedReport:
    """Отправляет цитаты в MiniMax API, возвращает ClassifiedReport.
    При превышении max_prompt_chars — разбивает на батчи.
    Raises: LLMClassificationError если исчерпаны retry."""
    ...

def fibonacci_delays(base: float, max_delay: float) -> Iterator[float]:
    """Генератор задержек по числам Фибоначчи (ограничен max_delay)."""
    ...
```

**`reporter.py`**
```python
def save_report(report: ClassifiedReport, output_dir: Path) -> Path:
    """Форматирует ClassifiedReport и записывает report_{slug}.txt.
    Возвращает путь к созданному файлу."""
    ...

def format_timestamp(seconds: float) -> str:
    """Конвертирует секунды в строку 'hh:mm:ss'."""
    ...
```

**`tmp_manager.py`**
```python
@contextmanager
def cleanup_tmp(source: VideoSourceResult, audio_path: Path) -> Iterator[None]:
    """Контекст-менеджер: удаляет audio_path всегда (WAV — всегда tmp).
    Удаляет source.path только если source.is_local=False (скачанный файл).
    Использует missing_ok=True. Выполняется в блоке finally."""
    ...
```
</thinking>

**`progress.py`**
```python
def print_step(index: int, total: int, icon: str, message: str) -> None:
    """Выводит строку прогресса: '[N/M] {icon} {message}' в stdout."""
    ...

def print_summary(summary: PipelineSummary, output_dir: Path) -> None:
    """Выводит итоговую сводку с разделителем и счётчиками."""
    ...

def print_download_progress(downloaded_mb: float, total_mb: float) -> None:
    """Выводит прогресс скачивания: '[N/M] ⬇  X.X МБ / Y.Y МБ (ZZ%)'."""
    ...
```

**`pipeline.py`**
```python
def run_pipeline(links_file: Path, settings: Settings) -> PipelineSummary:
    """Последовательно обрабатывает все записи из links_file (URL или локальные пути).
    Не прерывается при ошибке отдельного видео.
    При settings.verbose=True выводит прогресс через progress.py."""
    ...
```

---

### Доменные исключения (`exceptions.py`)

```python
class UXVTError(Exception): ...               # базовый класс

class DownloadError(UXVTError): ...              # ошибка скачивания URL
class LocalFileNotFoundError(UXVTError): ...     # локальный файл не найден по указанному пути
class AudioExtractionError(UXVTError): ...    # ffmpeg завершился с ошибкой
class TranscriptionError(UXVTError): ...      # ошибка Whisper
class LLMClassificationError(UXVTError): ... # исчерпаны retry к MiniMax API
```

---

### Config keys (`.env.example`)

```
# Обязательные
MINIMAX_API_KEY=your_minimax_api_key_here

# Опциональные (значения по умолчанию)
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
```

---

### Пример использования

```
# Базовый запуск
python -m uxvt links.txt

# Указать папку вывода явно
python -m uxvt links.txt --output-dir ./reports

# Использовать быструю модель Whisper
WHISPER_MODEL=tiny python -m uxvt links.txt
```

---

## PREREQUISITES

### Системные зависимости

- `ffmpeg` установлен и доступен в `PATH`
- Python 3.10+
- (опционально) CUDA-совместимый GPU для ускорения Whisper

### Whisper CLI

Пакет `openai-whisper` при установке через `pip` регистрирует системную команду `whisper`,
доступную напрямую из терминала. Используется для ручной проверки транскрипции без запуска
всего pipeline.

```sh
# Установка (появляется вместе с pip install openai-whisper)
whisper --help

# Транскрипция файла вручную
whisper audio.wav --model base --language Russian

# Быстрая модель
whisper audio.wav --model tiny --language Russian

# С указанием выходной папки
whisper audio.wav --model base --language Russian --output_dir ./output
```

**Поддерживаемые модели:**

| Модель | Размер | Скорость | Точность | Рекомендация |
|--------|--------|----------|----------|--------------|
| `tiny` | ~39 МБ | ⚡⚡⚡ | ★★☆ | Быстрая проверка |
| `base` | ~74 МБ | ⚡⚡☆ | ★★★ | **Рекомендуется** |
| `small` | ~244 МБ | ⚡☆☆ | ★★★★ | Высокая точность |

> В приложении используется Python API (`import whisper`), а не subprocess-вызов CLI.
> CLI удобен для ручного тестирования отдельных аудиофайлов.

**Проверка установки:**

```sh
whisper --version
# или
python -c "import whisper; print(whisper.__version__)"
```

### Python-зависимости (`pyproject.toml`)

```
openai-whisper        # Python API + CLI-команда whisper
silero-vad
torch
httpx
respx
pydantic-settings
python-slugify[unidecode]
pytest
pytest-mock
ruff
mypy
```

### Проверка baseline перед реализацией

```sh
ruff format --check .
ruff check .
mypy .
pytest -q
```

---

## 🚫 ANTI-PATTERNS (ЧТО НЕ ДЕЛАТЬ)

| Антипаттерн | Почему плохо | Правильно |
|-------------|-------------|-----------|
| `time.sleep()` в тестах | Флакинг тестов, медленный прогон | Мокировать `time.sleep` через `unittest.mock.patch` |
| Загружать Whisper/Silero в тестах | Медленно, требует GPU/модели | Мокировать через `pytest-mock` |
| Реальные HTTP-запросы в тестах | Нестабильно, зависит от сети | `respx` для мока `httpx`-клиента |
| Запрашивать dispatcher без проверки статуса | Тихая ошибка если API недоступен | Проверять `response.raise_for_status()` на каждом шаге |
| Хардкодить `MINIMAX_API_KEY` | Утечка секрета | Только через `Settings` из env |
| `except Exception` без логирования | Теряем контекст ошибки | Узкий `except` + `logger.error(..., exc_info=True)` |
| Накапливать tmp-файлы | Переполнение диска | Удалять в `finally` через `cleanup_tmp` |
| Один тест на весь pipeline | Трудно локализовать сбой | Unit-тесты на каждый компонент + отдельный integration-тест |
| Порядок-зависимые тесты | Флакинг при изменении порядка | Каждый тест независим, фикстуры минимальны |
| Использовать `videos/` в unit-тестах | Медленно, зависит от наличия файлов | Unit-тесты только с моками; `videos/` только в integration |
| Падать если `videos/` пуст | Блокирует CI без видеофайлов | `pytest.mark.skip` если файл не найден |
| Смешивать `print()` прогресса с `logging` | Разные аудитории (UI vs диагностика) | `progress.py` для `print`, `logging` для структурированных логов |
| Не показывать текущий шаг при долгой операции | Пользователь не знает, завис ли процесс | Выводить сообщение ДО начала операции, результат — после |

---

### `videos/` — тестовые материалы

**Фикстура `video_file_path`** (в `tests/integration/conftest.py`):

```python
# фикстура для интеграционных тестов с реальными видео
@pytest.fixture
def video_file_path(request) -> Path:
    """Возвращает путь к тестовому видео из videos/.
    Пропускает тест если файл не найден."""
    name = request.param  # параметр: имя файла в videos/
    path = Path("videos") / name
    if not path.exists():
        pytest.skip(f"video file not found: {path}")
    return path
```

**Пример использования в интеграционном тесте:**
```python
@pytest.mark.parametrize("video_file_path", ["5_galina_wildberries.MP4"], indirect=True)
def test_pipeline_with_real_video(video_file_path, settings):
    # Whisper, VAD — реальные; MiniMax — мок
    ...
```

**`.gitignore` должен содержать:**
```
videos/
output/
tmp/
.env
```

---

## 📋 DATA CONTRACTS

### TranscriptSegment → Classifier (промпт)

Каждая цитата передаётся в промпт в виде строки:
```
[{index}] [{timestamp}] {text}
```
Пример:
```
[1] [00:01:12] Ищу корм для кошки, нажму на поиск
[2] [00:02:45] Что-то фильтры не очень работают
```

### MiniMax API Request

```json
{
  "model": "MiniMax-Text-01",
  "messages": [
    {
      "role": "system",
      "content": "Ты — аналитик UX-исследований. Классифицируй голосовые комментарии респондента по этапам пути пользователя в интернет-магазине зоотоваров:\nA — Поиск и выбор (поисковая строка, каталог, фильтры, сортировка, листинг)\nB — Изучение (просмотр карточки товара)\nC — Оформление (выбор точки получения, дата/время, способ оплаты)\nВерни ТОЛЬКО валидный JSON без пояснений."
    },
    {
      "role": "user",
      "content": "[1] [00:01:12] Ищу корм для кошки...\n[2] [00:02:45] Фильтры не работают..."
    }
  ]
}
```

### MiniMax API Response (ожидаемый JSON в `choices[0].message.content`)

```json
{
  "stage_a": [
    {"timestamp": "00:01:12", "quote": "Ищу корм для кошки, нажму на поиск"},
    {"timestamp": "00:02:45", "quote": "Что-то фильтры не очень работают"}
  ],
  "stage_b": [],
  "stage_c": [
    {"timestamp": "00:08:03", "quote": "Буду забирать в пункте выдачи"}
  ]
}
```

### Правила валидации ответа LLM

| Условие | Поведение |
|---------|-----------|
| `stage_a/b/c` отсутствует в JSON | Считать этап пустым `[]` |
| JSON не парсится | Бросить `LLMClassificationError` |
| `timestamp` в неверном формате | Использовать оригинальный timestamp из TranscriptSegment |
| Цитата из LLM не совпадает с оригиналом | Использовать оригинальный text из TranscriptSegment (LLM может сокращать) |

### Key naming convention

| Слой | Формат | Пример |
|------|--------|--------|
| Python dataclass | snake_case | `start_sec`, `stage_a` |
| MiniMax JSON payload | snake_case | `stage_a`, `stage_b` |
| Env / Settings | UPPER_SNAKE_CASE | `MINIMAX_API_KEY` |

---

## IMPLEMENTATION STAGES

### Stage 1: Инфраструктура и модели (TDD)

**Цель:** базовая структура проекта, все модели, исключения, Settings, утилиты, progress.

**Файлы:**
- `src/uxvt/models.py`
- `src/uxvt/exceptions.py`
- `src/uxvt/settings.py`
- `src/uxvt/reporter.py` (`format_timestamp`, `save_report`)
- `src/uxvt/tmp_manager.py`
- `src/uxvt/progress.py`
- `tests/unit/test_models.py`
- `tests/unit/test_reporter.py`
- `tests/unit/test_tmp_manager.py`
- `tests/unit/test_progress.py`
- `tests/conftest.py`
- `pyproject.toml`, `.env.example`, `.gitignore`

**TDD-тесты написать первыми:**
- `test_format_timestamp`: 0.0 → "00:00:00", 72.5 → "00:01:12", 3661.0 → "01:01:01"
- `test_save_report_creates_file`: ClassifiedReport → файл существует, содержит секции A/B/C
- `test_save_report_empty_stage`: пустой stage_b → "нет комментариев по этапу"
- `test_save_report_no_speech`: no_speech=True → "голосовых комментариев не обнаружено"
- `test_cleanup_tmp_removes_files`: файлы удалены после выхода из контекста
- `test_cleanup_tmp_on_exception`: файлы удалены даже при исключении внутри блока
- `test_settings_missing_api_key`: отсутствующий ключ → ValidationError
- `test_settings_verbose_default_true`: `Settings(...)` без `VERBOSE` → `verbose=True`
- `test_print_step_format`: `print_step(1, 3, "✓", "текст")` → stdout содержит `[1/3]`
- `test_print_summary_format`: `print_summary(summary, output_dir)` → stdout содержит счётчики и путь
- `test_print_step_captured`: при `capsys` — вывод не попадает в `logging`, только в stdout

**Проверка:**
```sh
ruff format . && ruff check . && mypy . && pytest tests/unit/test_reporter.py tests/unit/test_tmp_manager.py -v
```

---

### Stage 2: Downloader (TDD)

**Цель:** скачивание видео через cloud.mail.ru public API, извлечение slug из финального URL.

**Файлы:**
- `src/uxvt/downloader.py`
- `tests/unit/test_downloader.py`

**TDD-тесты написать первыми** (все HTTP-запросы мокируются через `respx`):

_Определение типа источника:_
- `test_is_url_http`: строка `https://cloud.mail.ru/...` → `True`
- `test_is_url_false_for_path`: строка `/home/user/video.mp4` → `False`
- `test_is_url_false_for_relative`: строка `./videos/file.mp4` → `False`

_Slug из URL и из локального пути:_
- `test_extract_weblink_id_valid`: `https://cloud.mail.ru/public/1DKe/UZ3SBsysM` → `"1DKe/UZ3SBsysM"`
- `test_extract_weblink_id_invalid`: неподходящий URL → `ValueError`
- `test_extract_slug_from_final_url`: URL с `5%20%D0%93%D0%B0%D0%BB%D0%B8%D0%BD%D0%B0...MP4` → непустой slug без кириллицы
- `test_extract_slug_from_final_url_fallback`: финальный URL без имени файла → `md5(original_url)[:8]`
- `test_extract_slug_from_path_cyrillic`: `/data/5 Галина - Зоозавр.MP4` → непустой slug без кириллицы
- `test_extract_slug_from_path_latin`: `./videos/galina-wildberries.mp4` → `galina-wildberries`

_Скачивание по URL:_
- `test_download_video_success`: мок трёх API-запросов (file, dispatcher, стриминг) → `VideoSourceResult(is_local=False)`, файл создан
- `test_download_video_dispatcher_error`: мок dispatcher возвращает HTTP 500 → `DownloadError`
- `test_download_video_stream_error`: мок стриминга обрывается → `DownloadError`, tmp-файл не остаётся

_Локальный файл:_
- `test_resolve_local_video_exists`: файл существует → `VideoSourceResult(path, slug, is_local=True)`
- `test_resolve_local_video_not_found`: файл не существует → `LocalFileNotFoundError`
- `test_resolve_local_video_relative_path`: относительный путь → `path` разрешён через `Path.resolve()`

_Маршрутизация:_
- `test_resolve_video_source_routes_url`: entry = URL → вызывает `download_video`, `is_local=False`
- `test_resolve_video_source_routes_local`: entry = существующий путь → вызывает `resolve_local_video`, `is_local=True`

**Проверка:**
```sh
pytest tests/unit/test_downloader.py -v
```

---

### Stage 3: AudioExtractor (TDD)

**Цель:** ffmpeg subprocess wrapper, проверка наличия ffmpeg.

**Файлы:**
- `src/uxvt/audio_extractor.py`
- `tests/unit/test_audio_extractor.py`

**TDD-тесты написать первыми:**
- `test_check_ffmpeg_available_success`: ffmpeg в PATH → нет исключения (мок subprocess)
- `test_check_ffmpeg_missing`: ffmpeg не найден → SystemExit(1)
- `test_extract_audio_success`: ffmpeg код 0 → возвращает Path к WAV
- `test_extract_audio_failure`: ffmpeg код 1 → AudioExtractionError с stderr

**Проверка:**
```sh
pytest tests/unit/test_audio_extractor.py -v
```

---

### Stage 4: VAD + Transcriber (TDD)

**Цель:** обёртки над Silero VAD и Whisper с полным мокированием ML-зависимостей.

**Файлы:**
- `src/uxvt/vad.py`
- `src/uxvt/transcriber.py`
- `tests/unit/test_vad.py`
- `tests/unit/test_transcriber.py`

**TDD-тесты написать первыми:**
- `test_detect_voice_segments_returns_list`: мок Silero → список VoiceSegment
- `test_detect_voice_segments_empty`: мок без речи → []
- `test_transcribe_segments_happy_path`: мок Whisper → list[TranscriptSegment] с text
- `test_transcribe_segments_empty_input`: пустой segments → []
- `test_transcribe_ignores_empty_text`: Whisper вернул "" → сегмент не включается в результат

**Проверка:**
```sh
pytest tests/unit/test_vad.py tests/unit/test_transcriber.py -v
```

---

### Stage 5: Classifier (TDD)

**Цель:** MiniMax API client, fibonacci retry, батчинг при превышении лимита.

**Файлы:**
- `src/uxvt/classifier.py`
- `tests/unit/test_classifier.py`

**TDD-тесты написать первыми:**
- `test_fibonacci_delays`: первые 6 значений при base=1.0 → [1.0, 1.0, 2.0, 3.0, 5.0, 8.0]
- `test_fibonacci_delays_max_cap`: значения ограничены max_delay
- `test_classify_quotes_happy_path`: мок HTTP 200 с корректным JSON → ClassifiedReport
- `test_classify_quotes_retry_on_429`: HTTP 429 дважды, затем 200 → успех, 3 вызова
- `test_classify_quotes_retry_exhausted`: HTTP 503 всегда → LLMClassificationError после N попыток
- `test_classify_quotes_invalid_json`: HTTP 200 с невалидным телом → LLMClassificationError
- `test_classify_no_speech`: пустой список сегментов → ClassifiedReport(no_speech=True)
- `test_classify_batching`: сегменты превышают max_prompt_chars → 2 HTTP-запроса, результаты смёржены

**Проверка:**
```sh
pytest tests/unit/test_classifier.py -v
```

---

### Stage 6: Pipeline + CLI (TDD)

**Цель:** оркестратор, точка входа, verbose-вывод, integration-тест.

**Файлы:**
- `src/uxvt/pipeline.py`
- `src/uxvt/cli.py`
- `src/uxvt/__main__.py`
- `tests/integration/conftest.py`
- `tests/integration/test_pipeline.py`

**TDD-тесты написать первыми:**
- `test_pipeline_happy_path_url`: URL, все компоненты замоканы → report создан, tmp видео+WAV удалены, summary.succeeded=1
- `test_pipeline_happy_path_local`: локальный путь → report создан, исходный файл НЕ удалён, WAV удалён, summary.succeeded=1
- `test_pipeline_mixed_input`: 1 URL + 1 локальный путь → 2 report-файла, tmp URL удалён, локальный не удалён
- `test_pipeline_download_error`: DownloadError для URL → report с ошибкой, summary.failed=1, pipeline продолжается
- `test_pipeline_local_not_found`: LocalFileNotFoundError → report с ошибкой, summary.failed=1, pipeline продолжается
- `test_pipeline_no_speech`: VAD вернул [] → report с "нет голоса", classifier НЕ вызван
- `test_pipeline_llm_error`: LLMClassificationError → report с цитатами без классификации
- `test_pipeline_empty_links_file`: пустой файл → PipelineSummary(total=0), код выхода 0
- `test_read_links_skips_empty_and_comments`: строки с `#` и пустые строки пропущены, порядок сохранён
- `test_pipeline_verbose_output`: при `verbose=True` — `capsys` фиксирует `[1/1]` в stdout на каждом шаге
- `test_pipeline_verbose_disabled`: при `verbose=False` — stdout пуст, только `logging` работает

**Проверка:**
```sh
ruff format . && ruff check . && mypy . && pytest -q
```

---

## COMMIT HISTORY (ожидаемый)

```
feat(uxvt): stage 1 - models, exceptions, settings, reporter, tmp_manager
feat(uxvt): stage 2 - downloader with slug extraction
feat(uxvt): stage 3 - audio extractor (ffmpeg wrapper)
feat(uxvt): stage 4 - VAD and Whisper transcriber wrappers
feat(uxvt): stage 5 - MiniMax classifier with fibonacci retry
feat(uxvt): stage 6 - pipeline orchestrator and CLI entry point
```

---

## REFERENCE FILES

| Что изучить | Ресурс |
|-------------|--------|
| Silero VAD usage | https://github.com/snakers4/silero-vad |
| Whisper API | https://github.com/openai/whisper |
| cloud.mail.ru API (неофициальная документация) | https://github.com/akayj/cloudmail (пример использования) |
| MiniMax API docs | https://platform.minimaxi.com/document/ChatCompletion%20v2 |
| httpx streaming download | https://www.python-httpx.org/async/#streaming-responses |
| respx — httpx mock library | https://lundberg.github.io/respx/ |
| python-slugify | https://github.com/un33k/python-slugify |