# Фикстуры тестов

- `jsonseo/synthetic/` — ответы jsonseo, составленные вручную по документации
  (https://jsonseo.ru/docs). Домены и тексты вымышленные.
- `jsonseo/real/` — реальные ответы, снятые скриптом `scripts/capture_fixtures.py`
  на нейтральных запросах. Ключ API и баланс в файлы не попадают.
  Формат файла: `{"request": {путь и параметры}, "response": {ответ API}}`;
  ошибки — в `<имя>.error.json`, итоги съёмки — в `_summary.json`.
