# geo-aeo-audit

Открытая консольная утилита на Python 3 (без внешних зависимостей) для технической проверки готовности сайта к классическому поиску (SEO), генеративному поиску (GEO) и движкам ответов (AEO) — Яндекс Поиск и Алиса, Google Поиск и AI Overviews, ChatGPT, Claude, Gemini, Perplexity.

## Что проверяет скрипт

- Доступность страницы (HTTP-статус), наличие title, meta description, canonical и OpenGraph.
- Типы микроразметки Schema.org JSON-LD на странице.
- Файл robots.txt и отсутствие случайных блокировок для поисковых и ИИ-краулеров (GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, PerplexityBot, Google-Extended, YandexBot).
- Наличие и объём sitemap.xml.
- Наличие и размер файла llms.txt для ИИ-поисковиков.
- Итоговую оценку технической готовности от 0 до 100 в формате Markdown или JSON.

## Быстрый старт

```bash
python3 geo_aeo_audit.py https://example.com
python3 geo_aeo_audit.py https://example.com --json
```

## Лицензия и авторы

Распространяется под лицензией MIT. Поддерживается командой ООО «НЕЙРОПИПЛ»: [https://neuropeople.pro](https://neuropeople.pro) | [https://neuropeople.shop](https://neuropeople.shop).
