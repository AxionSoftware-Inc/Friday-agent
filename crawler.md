# Friday Agent crawler

Friday Agent qidiruv natijalarini faqat Gemini javobidan olmaydi. Gemini topgan URL’lar crawler uchun boshlang‘ich `seed` bo‘ladi; server esa ochiq web-sahifalarni bevosita yuklaydi, matn va ichki havolalarni ajratadi, kerakli sahifalarni tekshiradi va snapshot’ni SQLite’da saqlaydi.

## Ishlash oqimi

1. `deep_search` foydalanuvchi so‘roviga mos seed URL’larni uchta discovery pass orqali topadi.
2. Crawler `robots.txt` qoidalarini tekshiradi va HTML/text sahifani HTTP orqali yuklaydi.
3. Sarlavha, toza matn va ichki havolalar ajratiladi. Bir domen ichidagi linklar cheklangan depth bilan navbatga qo‘shiladi.
4. Har bir sahifa `crawl_pages` jadvalida URL, kontent hash’i, ETag, Last-Modified va linklar bilan saqlanadi.
5. Kontenti o‘zgarmagan sahifa Gemini’ga qayta berilmaydi. Yangi yoki o‘zgargan sahifalar yakuniy AI tahliliga yuboriladi.

## Sozlamalar

Sozlamalarni mobil ilovadagi **Boshqaruv → Crawler sozlamalari** orqali o‘zgartirish mumkin. O‘zgarishlar server qayta ishga tushmasdan kuchga kiradi.

| Sozlama | Standart | Ruxsat etilgan qiymat | Ma’nosi |
|---|---:|---:|---|
| `max_pages` | 30 | 1–100 | Bitta taskda ko‘riladigan maksimal sahifa |
| `max_depth` | 1 | 0–3 | Seed’dan nechta link darajasigacha yurish |
| `links_per_page` | 12 | 1–50 | Har sahifadan navbatga olinadigan ichki linklar |
| `recheck_hours` | 12 | 1–168 | Keshlangan sahifani qayta HTTP tekshirish oralig‘i |
| `timeout_seconds` | 20 | 5–60 | Har bir HTTP so‘rov timeout’i |
| `max_bytes` | 1 MB | 256 KB–5 MB | Bitta sahifadan olinadigan maksimal hajm |
| `browser_enabled` | 1 | 0–1 | Chromium/Playwright renderini yoqish yoki o‘chirish |
| `browser_wait_ms` | 700 | 0–5000 | JavaScript renderdan keyingi kutish |
| `discovery_recheck_hours` | 48 | 1–168 | Gemini orqali yangi seed manbalarni qayta izlash oralig‘i |

Sozlamalarni server `.env` orqali boshlang‘ich qiymat sifatida ham berish mumkin:

```env
CRAWL_MAX_BYTES=1048576
```

Qolgan default qiymatlar ham `.env` orqali berilishi mumkin: `CRAWL_MAX_PAGES`, `CRAWL_MAX_DEPTH`, `CRAWL_LINKS_PER_PAGE`, `CRAWL_RECHECK_SECONDS`, `CRAWL_TIMEOUT_SECONDS`, `CRAWL_BROWSER_ENABLED` va `CRAWL_BROWSER_WAIT_MS`.

## API

Joriy crawler sozlamalarini olish:

```http
GET /crawler-settings
```

Yangilash:

```http
POST /crawler-settings
Content-Type: application/json

{
  "max_pages": 50,
  "max_depth": 2,
  "links_per_page": 20,
  "recheck_hours": 12,
  "timeout_seconds": 30
}
```

## Muhim cheklovlar

- Crawler login talab qiladigan sahifalarga kirmaydi va anti-bot himoyasini chetlab o‘tmaydi.
- JavaScript bilan keyin render bo‘ladigan sahifalarda server ko‘rgan HTML shell bilan cheklanadi.
- `robots.txt` taqiqlagan URL’lar olinmaydi.
- Crawler bounded: limitlar serverni bitta task cheksiz sahifaga yuborib qo‘ymasligi uchun mavjud.
