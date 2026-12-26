# Modullar

## Server modullari

- `server/app.py` — HTTP server va fon scheduler’ini ishga tushiradi.
- `server/config.py` — muhit o‘zgaruvchilari va runtime konfiguratsiyasi.
- `server/db.py` — SQLite ulanishi, schema va ma’lumotlar bazasi operatsiyalari.
- `server/handler.py` — task, chat, memory, result, notification, usage va audit API endpoint’lari.
- `server/search.py` — Gemini Google Search grounding bilan qidiruv gateway’i.
- `server/scheduler.py` — tasklarni lease bilan claim qilish, parallel bajarish, retry/backoff va keyingi ishga tushish vaqtini rejalash.

### `server/capabilities/`

- `base.py` — capability interfeysi va umumiy turlar.
- `registry.py` — mavjud capability’larni ro‘yxatdan o‘tkazish va topish.
- `deep_search.py` — ko‘p manbali discovery engine va uch bosqichli qidiruv passlari.
- `job_search.py` — vakansiya va ish e’lonlarini qidirish.
- `event_search.py` — tadbirlarni qidirish.
- `market_search.py` — bozor va mahsulot natijalarini qidirish.
- `news_watch.py` — yangiliklarni kuzatish.
- `price_monitor.py` — narxlarni kuzatish.
- `web_search.py` — umumiy web qidiruv.
- `digest.py` — natijalarni qisqa digest ko‘rinishida tayyorlash.

### `server/modules/`

- `agent/` — chat so‘rovini tahlil qilish va kerakli tool yoki automation plan’ni tanlash.
- `cache/` — qisqa TTL orqali takroriy qidiruvlarni cache qilish.
- `chat/` — Gemini chat gateway’i va memory konteksti bilan oddiy suhbat.
- `crawler/` — web sahifalaridan ma’lumot olish uchun crawler servis qatlami.
- `discovery/` — ko‘rilgan manba URL/id va sarlavhalarini saqlash, takroriy natijalarni cheklash.
- `memory/` — foydalanuvchi preferensiyalarini saqlash va qidiruvga kontekst berish.
- `notifications/` — natijalardan standart notification event yaratish.
- `tasks/` — task yaratish, ro‘yxatlash, pause/resume/run va o‘chirish logikasi.
- `tools/` — model ko‘ra oladigan tool registry va yagona tool executor.
- `usage/` — taxminiy token sarfi va cache hit statistikasi.
- `visual/` — natijalarni mobil interfeys uchun presentation metadata’lariga aylantirish.

## Mobil ilova modullari

- `mobile/lib/main.dart` — Flutter ilovasining kirish nuqtasi, ruxsatlar va WorkManager sozlamalari.
- `mobile/lib/config.dart` — standart server manzili va notification sozlamalari.
- `mobile/lib/services/api_client.dart` — server bilan HTTP aloqa (`GET`, `POST`, `DELETE`).
- `mobile/lib/services/background_worker.dart` — fon tekshiruvi va lokal notification chiqarish.
- `mobile/lib/screens/home_screen.dart` — tasklar, natijalar, chat va sozlamalar ekrani.
- `mobile/lib/theme/app_theme.dart` — ilovaning rang, tipografika va umumiy ko‘rinish sozlamalari.

## Asosiy API guruhlari

- `GET/POST /tasks`, `DELETE /tasks/<id>` — monitoring tasklarini boshqarish.
- `POST /tasks/<id>/pause|resume|run` — task holatini boshqarish va darhol ishga tushirish.
- `GET /results` — qidiruv natijalarini olish.
- `POST /chat` — oddiy chat yoki tasdiqlanadigan monitoring plan’ini olish.
- `GET/POST/DELETE /memory` — foydalanuvchi xotirasini boshqarish.
- `GET /tools` — tool katalogi va input schema.
- `GET /notifications` — notification event’larini olish.
- `GET /usage` va `GET /runs` — token statistikasi va task ishga tushish audit log’i.
