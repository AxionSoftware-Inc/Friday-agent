# Browser crawler o‘rnatish

Server universal JavaScript-render crawler uchun Playwright va Chromium’dan foydalanadi.

```powershell
python -m pip install -r requirements.txt
python -m playwright install chromium
python server/app.py
```

Playwright yoki Chromium mavjud bo‘lmasa, crawler avtomatik oddiy HTTP parser’ga qaytadi. Browser qatlami:

- JavaScript’ni bajaradi;
- DOM’dan ko‘rinadigan `body` text’ni oladi;
- ichki linklarni, `meta` description/OpenGraph maʼlumotlarini va JSON-LD’ni ajratadi;
- lazy-loaded kontent uchun cheklangan scroll qiladi;
- `robots.txt`, timeout, sahifa soni va depth limitlarini saqlaydi.
