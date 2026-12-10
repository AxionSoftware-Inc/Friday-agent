# Shaxsiy agent — boshlang‘ich versiya

Flutter Android ilovasi va Python serveri. Server Gemini Google Search orqali topshiriqlarni qidiradi va natijalarni SQLite bazasida saqlaydi. Ilova natijalarni ko‘rsatadi va Android WorkManager orqali vaqti-vaqti bilan tekshirib, yangi natijalar uchun mahalliy bildirishnoma chiqaradi.

## Ishga tushirish

1. Python 3 va Flutter/Android SDK kerak. Gemini API uchun yangi kalit yarating. Oldin chatga yuborilgan kalitni bekor qiling.
2. PowerShell oynasida:

```powershell
cd "F:\Agent app"
$env:GEMINI_API_KEY = "YANGI_KALIT"
python server/app.py
```

3. Telefon va kompyuterni bir tarmoqqa ulang. Kompyuterning mahalliy IP manzilini `ipconfig` orqali toping. Server ishlayotgan kompyuter va 8080 portga tarmoqdan kirish mumkin bo‘lishi kerak.
4. Yangi oynada:

```powershell
cd "F:\Agent app\mobile"
flutter run
```

5. Ilovada sozlamalarni ochib `http://KOMPYUTER_IP:8080` manzilini yozing. Android emulyatorida standart `http://10.0.2.2:8080` ishlaydi. Bildirishnomalarga ruxsat bering va topshiriq yarating.

Server jarayoni ishlayotgan paytda qidiruv davom etadi; telefon internetga ulanganida fon tekshiruvi yangi natija haqida xabar berishga urinadi. Android batareya cheklovlari va foydalanuvchi ilovani majburan to‘xtatishi bildirishnomalarni kechiktirishi yoki to‘xtatishi mumkin. Server ommaviy ishlatilishi uchun doimiy hosting kerak.

## Cheklovlar

- Bu mahalliy sinov prototipi, sotuvga tayyor servis emas. HTTP faqat ishonchli mahalliy tarmoqda sinash uchun; ommaviy hosting uchun HTTPS, haqiqiy hisoblar, kvota va so‘rovlarni cheklash, xavfsizlik va maʼlumotlarni himoyalash talab etiladi.
- Har bir telefon o‘z tasodifiy kalitini saqlaydi. Ilovani o‘chirishda kalit yo‘qolishi va eski maʼlumotlarga kirish tiklanmasligi mumkin.
- Gemini Search grounding mavjudligi va bepul kvota model, loyiha va hududga bog‘liq; kvota tugashi yoki funksiya ishlamasligi mumkin. Kalitni ilovaga yoki repozitoriyga joylashtirmang.
- Takrorlarni aniqlash manbalar havolalari to‘plamiga asoslanadi; bir xil natija boshqa havolalar bilan qaytishi, yangi natija esa mavjud manbada paydo bo‘lishi mumkin. Gemini natijalari va manbalarini tekshirish lozim.
- OLX bilan to‘g‘ridan-to‘g‘ri integratsiya mavjud emas. Google qidiruvi barcha eʼlonlarni topishini kafolatlamaydi.

## Tekshiruvlar

```powershell
cd "F:\Agent app\server"
python -m unittest -v
cd ..\mobile
flutter analyze
```
