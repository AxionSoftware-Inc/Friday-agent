# Muammolar va cheklovlar

Quyidagi bandlar hozirgi versiyada mavjud bo‘lgan muammolar va keyingi rivojlantirish uchun muhim cheklovlarni ko‘rsatadi.

2. **Strukturali natija qisman yetarli emas**

   Vakansiya, tadbir yoki mahsulotlar to‘liq alohida obyekt sifatida ajratilmaydi. Hozir ko‘proq summary va source URL olinadi.

3. **O‘zgargan sahifani aniqlash endi mavjud**

   Crawler content hash, ETag va Last-Modified orqali bir xil URL ichidagi o‘zgarishni ham qayta tahlilga yuboradi. Hali dinamik/login talab qiladigan sahifalar cheklangan.

4. **Token boshqaruvi hali sodda**

   Har bir task 3 ta qidiruv passidan o‘tadi. 20 ta taskda Gemini quota va token sarfi tez oshishi mumkin. Per-task token budget va adaptive stop yo‘q.

5. **Manba adapterlari yo‘q**

   hh.uz, OLX, LinkedIn yoki kompaniya saytlarining har biri uchun maxsus parser/API yo‘q. Shu sababli ayrim yopiq yoki dinamik saytlar to‘liq ishlamasligi mumkin.

6. **Ranking va personalizatsiya oddiy**

   Foydalanuvchi natijaga “mos/mos emas” deb feedback bera olmaydi. Agent vaqt o‘tishi bilan foydalanuvchini o‘rganmaydi.

7. **Notification hali polling asosida**

   Android fon tekshiruvi ishlaydi, lekin haqiqiy push notification serverdan bevosita kelmaydi.

8. **Production xavfsizligi yetishmaydi**

   Hozir lokal tarmoq uchun mos. Public server uchun HTTPS, kuchli autentifikatsiya, rate limit, API key rotation va monitoring kerak.

9. **SQLite katta yuklama uchun yetarli emas**

   Ko‘p foydalanuvchi va yuzlab tasklar bo‘lsa PostgreSQL va alohida job queue kerak bo‘ladi.
