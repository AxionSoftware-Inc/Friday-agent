# Shaxsiy agent — doimiy shaxsiy yordamchi

Serverda doimiy ishlaydigan shaxsiy yordamchi va Flutter Android ilovasi. Server Gemini Google Search grounding orqali belgilangan topshiriqlarni vaqti-vaqti bilan qidiradi, natijalarni SQLite bazasida saqlaydi va takroriy natijalarni filtrlaydi. Mobil ilova natijalarni ko‘rsatadi, topshiriqlarni boshqaradi (yaratish, to‘xtatish, davom ettirish, darhol qidirish, o‘chirish) hamda Android WorkManager orqali yangi natijalar uchun mahalliy bildirishnoma yuboradi.

## Loyiha tuzilishi

### Server (`server/`)
- `app.py` — asosiy kirish nuqtasi, HTTP server va fon rejalashtiruvchisini ishga tushiradi
- `config.py` — muhit o‘zgaruvchilari (`AGENT_DB`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `PORT`, `SCHEDULER_INTERVAL`)
- `db.py` — SQLite ulanishi va jadvallar (`tasks`, `results` — `ON DELETE CASCADE` bilan)
- `search.py` — Gemini Google Search grounding API bilan ishlash
- `scheduler.py` — fon rejalashtiruvchisi va topshiriqlarni bajarish (`run_task`)
- `handler.py` — HTTP API (`GET /health`, `GET/POST /tasks`, `DELETE /tasks/<id>`, `POST /tasks/<id>/pause|resume|run`, `GET /results`)
- `test_app.py` — birlik testlari

### Modullar (`server/modules/`)

- `tasks/` — task yaratish, ro‘yxat, pause/resume/run va o‘chirish logikasi
- `tools/` — model ko‘ra oladigan tool registry va yagona tool executor
- `memory/` — foydalanuvchi preferensiyalarini saqlash va qidiruvga kontekst berish
- `chat/` — oddiy suhbat uchun Gemini chat gateway va xotira konteksti
- `agent/` — so‘rovdan tool’ni avtomatik tanlaydigan deterministic router
- `agent/` — chatdagi recurring intent’ni aniqlab, tasdiqlanadigan monitoring plan qaytaradi
- `cache/` — bir xil qidiruvni qisqa TTL davomida qayta ishlatib token/kvotani tejash
- `discovery/` — task bo‘yicha ko‘rilgan manba URL/id va sarlavhalarini SQLite’da saqlash, keyingi siklda qayta tahlilni cheklash
- `capabilities/deep_search.py` — barcha qidiruv turlari uchun umumiy ko‘p manbali discovery engine
- `crawler/` — robots.txt’ni hurmat qiladigan HTTP crawler, HTML matn/havola ajratish va sahifa snapshotlari
- `crawler.md` — crawler oqimi, sozlamalar diapazoni va API qo‘llanmasi
- `tokens.md` — token budget, reservation va usage boshqaruvi
- `structured.md` — universal `friday.collection.v2` result schema
- `architecture.md` — DI, queue, repository va browser worker production seams
- `usage/` — taxminiy token sarfi va cache hit statistikasi
- `visual/` — text, table, video va link bloklariga ajratilgan presentation schema
- `visual/` — natijani mobil interfeys uchun `kind`, `label`, `icon` va rang metadata’siga aylantirish
- `notifications/` — natijadan standart notification event yaratish

Modul API’lari:

- `GET /tools` — tool katalogi va input schema
- `GET/POST/DELETE /memory` — foydalanuvchi xotirasini boshqarish
- `GET /notifications` — natijalardan notification event’lar
- `POST /chat` — oddiy chat xabari uchun AI javobi

`POST /chat` recurring so‘rov aniqlansa `automation` plan qaytaradi. Mobil ilova taskni
faqat foydalanuvchi tasdiqlagandan keyin yaratadi.

Chat runtime `plan_request` orqali `chat`, `search_once` yoki `propose_monitoring`
buyrug‘ini tanlaydi. Algoritm xavfsiz bajarish oqimini boshqaradi, Gemini esa javob
mazmunini beradi; irreversible task faqat foydalanuvchi tasdig‘idan keyin yaratiladi.
- `GET /usage` — foydalanuvchi token statistikasi
- `GET/POST /token-settings` — kunlik/oylik token budget va max output sozlamalari
- `GET/POST /crawler-settings` — crawler limitlari va qayta tekshirish sozlamalari
- `GET /runs` — task ishga tushish audit logi
- `GET /results` — `visual` metadata bilan natijalar

### Agent runtime

- Tasklar lease bilan claim qilinadi, shu sababli bir task bir vaqtda ikki marta ishlamaydi.
- Bir nechta task parallel ishlashi mumkin (`MAX_CONCURRENT_RUNS`, default `2`).
- Scheduler bounded worker queue ishlatadi (`MAX_QUEUED_RUNS`, default `200`), shu sababli katta yuklamada cheksiz thread yaratilmaydi.
- SQLite WAL, busy timeout va asosiy task/result/usage/crawler index’lari yoqilgan.
- `core/` — typed domain models, protocols va composition root (DI container).
- `repositories/` — SQLite default repository va PostgreSQL adapter.
- `queue/` — in-process bounded queue yoki `REDIS_URL` bo‘lsa Redis queue.
- `services/browser_worker.py` — crawler uchun alohida application service boundary.
- Xato bo‘lsa exponential backoff ishlaydi: 15 daqiqa, 30 daqiqa, 1 soat va hokazo (`RETRY_MAX_SECONDS` bilan chegaralanadi).
- Muvaffaqiyatli natija `12/24` soatlik interval bo‘yicha keyingi ishga tushishga rejalashtiriladi.
- Natija oldingi fingerprint bilan solishtiriladi: bir xil bo‘lsa `unchanged`, birinchi topilsa `new`, mazmuni o‘zgarsa `updated` bo‘ladi.
- Mobil notification faqat yangi yoki o‘zgargan result ID uchun yuboriladi.
- Takroriy qidiruvlar cache’dan olinadi (`CACHE_TTL_SECONDS`, default 30 daqiqa).
- Barcha qidiruv turlari uchta mustaqil passda ishlaydi: keng discovery, rasmiy/primary manbalar va lokal/niche manbalar.
- Discovery URL’lari endi bevosita crawler seed’i bo‘ladi: crawler sahifani yuklaydi, shu domen ichidagi tegishli havolalarni bounded depth bilan ko‘radi va `crawl_pages` jadvaliga hash/ETag/Last-Modified bilan saqlaydi.
- Faqat yangi yoki kontenti o‘zgargan sahifalar Gemini tahliliga yuboriladi; o‘zgarmagan sahifalar qayta AI tahlil qilinmaydi.
- `task_sources` jadvali ko‘rilgan e’lonlarni URL/id bo‘yicha eslab qoladi; keyingi 12/24 soatlik siklda ular “oldin ko‘rilgan” sifatida berilib, faqat yangi manbalar natijaga chiqariladi.
- Xotira konteksti va prompt uzunligi cheklanadi (`MAX_MEMORY_CHARS`, `MAX_PROMPT_CHARS`).

### Mobil ilova (`mobile/lib/`)
- `main.dart` — ilova kirish nuqtasi, ruxsatlar va WorkManager sozlamalari
- `config.dart` — standart server manzili va bildirishnoma sozlamalari
- `services/api_client.dart` — server bilan HTTP aloqa (`GET`, `POST`, `DELETE`)
- `services/background_worker.dart` — fon tekshiruvi va bildirishnoma chiqarish
- `screens/home_screen.dart` — topshiriqlar va natijalar ekrani, sozlamalar

## Ishga tushirish

1. Python 3 va Flutter/Android SDK o‘rnatilgan bo‘lishi kerak. Gemini API uchun kalit yarating.
2. PowerShell oynasida serverni ishga tushiring:

```powershell
cd "F:\Agent app"
$env:GEMINI_API_KEY = "YANGI_KALIT"
python server/app.py
```

3. Telefon va kompyuterni bir tarmoqqa ulang (`ipconfig` orqali mahalliy IP ni oling, 8080 port ochiq bo‘lsin).
4. Yangi oynada ilovani ishga tushiring:

```powershell
cd "F:\Agent app\mobile"
flutter run
```

5. Ilovada sozlamalarni ochib `http://KOMPYUTER_IP:8080` manzilini kiriting (Android emulyatorida standart `http://10.0.2.2:8080` ishlaydi).

## Tekshiruvlar

```powershell
cd "F:\Agent app\server"
python -m unittest -v
cd ..\mobile
flutter analyze
```

## Cheklovlar

- HTTP faqat ishonchli mahalliy tarmoqda sinash uchun; ommaviy hosting uchun HTTPS, autentifikatsiya va so‘rovlarni cheklash talab etiladi.
- Har bir qurilma o‘z tasodifiy kalitini saqlaydi; ilova o‘chirilsa eski maʼlumotlarga kirish tiklanmasligi mumkin.
- Gemini Search grounding mavjudligi va kvotasi model va hududga bog‘liq.
