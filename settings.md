# Friday Agent sozlamalar moduli

Sozlamalar ikki qatlamga bo‘lingan:

- **Qurilma sozlamalari** — Android `SharedPreferences` ichida saqlanadi: server URL, bildirishnomalar, yangi/o‘zgargan natijalar filtri va tinch vaqt.
- **Server sozlamalari** — SQLite `runtime_settings` jadvalida saqlanadi: crawler va token limitlari. Ular restartdan keyin ham qoladi va barcha tasklarda bir xil ishlaydi.

## API

Qurilma tokeni bilan:

```http
GET /settings
GET /settings/schema
POST /settings
POST /settings/reset
```

Yagona snapshot:

```json
{
  "version": 1,
  "sections": {
    "crawler": { "max_pages": 30, "browser_enabled": true },
    "token": { "daily_budget": 100000, "max_output": 2048 }
  }
}
```

Yangilash atomic: barcha qiymatlar avval tekshiriladi, bittasi noto‘g‘ri bo‘lsa hech biri yozilmaydi.

```json
{
  "crawler": { "max_pages": 100, "browser_enabled": true },
  "token": { "max_output": 4096 }
}
```

Standartga qaytarish:

```json
{ "section": "crawler" }
```

`section` yuborilmasa crawler va token bo‘limlari birgalikda reset qilinadi. Eski `/crawler-settings` va `/token-settings` endpointlari ham saqlangan.

## Mobil sozlamalar

`Boshqaruv → Sozlamalar` oynasida server URL’ni saqlash va ulanishni tekshirish, bildirishnoma turlarini yoqish/o‘chirish, quiet hours, crawler hamda token parametrlarini o‘zgartirish mumkin. Server qaytargan validation xatosi foydalanuvchiga ko‘rsatiladi.
