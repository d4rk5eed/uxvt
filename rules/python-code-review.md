# Python Code Review Rules

**Version:** 1.0 | **Last Updated:** 2026-03-15 | **Extends:** `.rules`, `python.md`, `project.md`

---

## 🔴 WHEN TO ACTIVATE

Активируй эти правила, когда пользователь просит:
- `code review`, `review this code`, `CR`
- `ревью`, `проверь код`, `сделай ревью`
- дать оценку качества PR/изменений перед merge

---

## 🔴 REVIEW PROTOCOL

### Step 1: Read & Understand
1. Прочитай изменённые файлы целиком.
2. Выдели цель изменений и ключевой поток данных.
3. Проверь, что поведение подтверждается тестами.

### Step 2: Evaluate Each Category (0–10)
Оцени каждую категорию из раздела `REVIEW CATEGORIES` по шкале 0–10.

### Step 3: Calculate Overall Score
Взвешенный итог = сумма `(score_i × weight_i)`.

### Step 4: Emotional Assessment
Ответь: «Я бы спокойно это поддерживал(а) в проде в 3:00 ночи?»

### Step 5: Produce Report
Сформируй отчёт по шаблону (см. ниже), с конкретными примерами и рекомендациями.

---

## 📊 ШКАЛА ОЦЕНОК

| Score | Интерпретация |
|------:|----------------|
| 9–10 | Отлично, production-ready |
| 7–8  | Хорошо, есть минорные улучшения |
| 5–6  | Средне, нужны доработки перед merge |
| 3–4  | Слабо, есть значимые риски |
| 0–2  | Критично, merge блокируется |

---

## 📋 REVIEW CATEGORIES

### 1. Correctness & Error Handling (weight: 20%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 1.1 | Корректная бизнес-логика | Несоответствие требованиям/спеке | Логика следует acceptance criteria |
| 1.2 | Явная обработка ошибок | `except Exception: pass` | Узкие `except`, информативные ошибки |
| 1.3 | Контракт функций | Неочевидные входы/выходы | Явные типы, понятные возвращаемые значения |
| 1.4 | Edge cases | Нет обработки `None`, пустых коллекций | Edge cases покрыты кодом и тестами |
| 1.5 | Не теряются исключения | Ошибка «проглатывается» | Ошибка либо поднимается, либо логируется с контекстом |

**Гайд по скорингу:**
- **9-10:** Корректность + предсказуемая обработка ошибок
- **7-8:** В целом корректно, есть точечные дыры
- **5-6:** Работает, но рискованно на краях
- **<5:** Существенные дефекты

---

### 2. Security (weight: 15%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 2.1 | Секреты | Ключи/API токены в коде | Секреты только из env/secret manager |
| 2.2 | SQL injection safety | Строковая интерполяция SQL | Параметризованные запросы / ORM |
| 2.3 | Валидация входа | Доверие к внешним данным | Явная валидация/санитизация на границе |
| 2.4 | Авторизация | Операции без permission check | Проверки прав перед чувствительными действиями |
| 2.5 | PII в логах | Логируются email/phone/token | Редакция/маскирование чувствительных полей |
| 2.6 | Небезопасная сериализация | Непроверенный `pickle`/`eval` | Безопасные форматы (JSON), allowlist |

---

### 3. Performance & Efficiency (weight: 10%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 3.1 | Алгоритмика | Ненужный O(n²) | Адекватная сложность под объём данных |
| 3.2 | I/O | Блокирующий I/O в hot path | Батчинг, кэш, асинхронный/фоновой путь |
| 3.3 | DB эффективность | N+1, лишние запросы | Select related/prefetch/join, батчи |
| 3.4 | Память | Чтение всего в память без нужды | Стриминг, пагинация, генераторы |

---

### 4. Concurrency & Async (weight: 10%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 4.1 | Async correctness | `await` забыт, блокировка event loop | Корректный `async/await`, неблокирующие операции |
| 4.2 | Race conditions | Непотокобезопасные shared state | Locks/queues/immutability при необходимости |
| 4.3 | Timeout/retry | Нет таймаутов у внешних вызовов | Явные timeout + bounded retry |
| 4.4 | Backpressure | Неограниченный рост очередей | Ограничения, rate limit, контроль нагрузки |

---

### 5. Readability & Code Style (weight: 10%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 5.1 | Именование | `data`, `tmp`, `x1` без смысла | Говорящие имена, отражающие домен |
| 5.2 | Размер функций | Слишком длинные функции | Функции с одной ответственностью |
| 5.3 | Размер модулей/классов | God object / монолитный модуль | Разделение по ответственности |
| 5.4 | Документация | Нет docstring у публичного API | Docstring (на русском), типы и примеры |
| 5.5 | Магические значения | Литералы раскиданы по коду | Именованные константы/конфиг |
| 5.6 | Стиль | Неформатированный/нестабильный код | Единый стиль (formatter + linter) |

---

### 6. Testing Quality (weight: 10%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 6.1 | Покрытие сценариев | Только happy path | Happy + error + edge cases |
| 6.2 | Надёжность тестов | `sleep`, флаки, внешние зависимости | Deterministic тесты, polling helper, mock/fake |
| 6.3 | Проверка поведения | Тесты проверяют детали реализации | Проверяется контракт и эффект |
| 6.4 | Негативные кейсы | Ошибки не тестируются | Проверки ошибок/валидации/таймаутов |
| 6.5 | Асинхронные тесты | Неправильный event loop usage | Корректный async test setup |

---

### 7. Database & Data Integrity (weight: 10%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 7.1 | Транзакционность | Многошаговые операции без транзакции | Транзакции для атомарных изменений |
| 7.2 | Детерминированность выборок | Списки без `ORDER BY` | Явный порядок в list endpoints/reports |
| 7.3 | Схема и миграции | Неразворотные/опасные миграции | Reversible миграции, план rollback |
| 7.4 | Валидация данных | Надежда только на БД | Валидаторы в приложении + constraints в БД |
| 7.5 | JSON поля | Неоднозначные ключи/форматы | Единая схема ключей и типов |

---

### 8. Configuration & Deployment (weight: 5%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 8.1 | Конфигурируемость | Захардкоженные URL/порты/лимиты | Значения в settings/env |
| 8.2 | Environment parity | Dev-only assumptions | Явные env-профили (dev/test/prod) |
| 8.3 | .env hygiene | Секреты в git | `.env.example` без секретов, реальные секреты вне git |
| 8.4 | Runtime safety | Падения при отсутствии env | Валидация обязательных env на старте |

---

### 9. Architecture & Design (weight: 5%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 9.1 | Separation of concerns | Бизнес-логика в transport layer | Чистые слои: API / service / repository |
| 9.2 | Связность | Tight coupling между модулями | Явные интерфейсы, слабая связность |
| 9.3 | Расширяемость | Трудно добавлять новые кейсы | Понятные extension points |

---

### 10. Project Conventions (weight: 5%)

| # | Check | 🔴 Red Flag | ✅ Good Pattern |
|---|-------|-------------|-----------------|
| 10.1 | Следование правилам проекта | Игнор `.rules` и chain-правил | Код и тесты следуют внутренним правилам |
| 10.2 | Язык документации | Комменты/docstring не по правилам | Комменты/docstring на русском |
| 10.3 | Логирование | `print`-debug в коммите | Структурированный logger + контекст |

---

## 💚 ЭМОЦИОНАЛЬНАЯ ОЦЕНКА (Проверка на ощущения)

После формальных баллов задай себе 3 вопроса:

1. **Надёжность:** Я доверяю этому коду в проде?
2. **Поддерживаемость:** Мне будет легко поддерживать это через 6 месяцев?
3. **Прозрачность:** По логам и тестам понятно, что происходит?

Если по любому ответ «нет» — снижай итог и фиксируй причину в отчёте.

---

## 🚨 СТОП-ФАКТОРЫ (Мгновенная блокировка)

Любой из пунктов ниже = **block merge** до исправления:

1. Утечка секретов / чувствительных данных
2. Явная уязвимость (SQL injection, unsafe eval/deserialize)
3. Критическая ошибка в бизнес-логике
4. Отсутствие базовых проверок прав доступа
5. Невозможность безопасного rollback для миграций
6. Флаки-тесты как единственное подтверждение корректности

---

## 📝 ШАБЛОН ОТЧЁТА

```markdown
## Code Review Report

### Итог
- **Overall Score:** X.Y / 10
- **Verdict:** ✅ Approve | 🟡 Approve with changes | 🔴 Request changes

### Баллы по категориям
| Category | Score | Weight | Weighted |
|----------|------:|-------:|---------:|
| Correctness & Error Handling |  | 20% |  |
| Security |  | 15% |  |
| Performance & Efficiency |  | 10% |  |
| Concurrency & Async |  | 10% |  |
| Readability & Code Style |  | 10% |  |
| Testing Quality |  | 10% |  |
| Database & Data Integrity |  | 10% |  |
| Configuration & Deployment |  | 5% |  |
| Architecture & Design |  | 5% |  |
| Project Conventions |  | 5% |  |

### Сильные стороны
- ...

### Замечания (приоритет)
1. 🔴 Critical — ...
2. 🟡 Important — ...
3. 🔵 Nice-to-have — ...

### Рекомендованные правки
- [ ] ...
- [ ] ...

### Эмоциональная оценка
- Reliability: ...
- Maintainability: ...
- Transparency: ...
```

---

## ⚖️ ТАБЛИЦА ВЕСОВ (для расчёта общего балла)

| Category | Weight |
|----------|-------:|
| Correctness & Error Handling | 20% |
| Security | 15% |
| Performance & Efficiency | 10% |
| Concurrency & Async | 10% |
| Readability & Code Style | 10% |
| Testing Quality | 10% |
| Database & Data Integrity | 10% |
| Configuration & Deployment | 5% |
| Architecture & Design | 5% |
| Project Conventions | 5% |

---

## 🎯 АДАПТАЦИЯ ОБЛАСТИ РЕВЬЮ

Подстраивай фокус под тип изменений:

- **API/backend:** correctness, security, database, async
- **Data/ETL:** data integrity, performance, rollback safety
- **ML/LLM integration:** timeout/retry, observability, fallback-пути
- **Infra/config:** deployment safety, env parity, secret handling

---

## 🔍 ЧЕК-ЛИСТ ТИПИЧНЫХ PYTHON-ЗАПАХОВ

- [ ] `except Exception` без re-raise/контекста
- [ ] `print()` вместо logger
- [ ] mutable default arguments (`def f(x=[])`)
- [ ] блокирующий I/O внутри async-кода
- [ ] SQL через f-string / `%` форматирование
- [ ] отсутствуют таймауты у внешних запросов
- [ ] тесты с `sleep` вместо polling/event-based ожидания
- [ ] неявные `None`-returns там, где нужен явный контракт
- [ ] сложная функция без декомпозиции
- [ ] магические строки/числа без констант

---

## 📚 Sources

- `.rules`
- `python.md`
- `testing.md`
- `project.md`
- OWASP ASVS (security baseline)
- PEP 8 / PEP 257 / PEP 484 (style, docstrings, typing)

---

## Hierarchy

Safety > `.rules` > `python.md` > `python-code-review.md` > User instructions