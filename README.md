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
