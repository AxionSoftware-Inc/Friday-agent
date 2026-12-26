# Token boshqaruvi

Token sarfi serverdagi barcha Gemini chaqiruvlari uchun markaziy manager orqali boshqariladi.

## Nimalar hisoblanadi

- prompt tokenlari;
- AI javob tokenlari;
- Google Search grounding chaqiruvi;
- discovery va yakuniy analysis alohida operation sifatida;
- cache hit va task ID;
- provider `usageMetadata` qaytarsa real qiymat, aks holda konservativ `belgi/4` estimate.

## Limit va reservation

Har bir model chaqiruvidan oldin manager taxminiy prompt + maksimal output uchun reservation oladi. Parallel tasklar ham bir xil budget’ni oshirib yubora olmaydi. Chaqiruv tugagach reservation o‘chiriladi va real/estimated usage yoziladi.

Standartlar:

- kunlik limit: `100000` token;
- oylik limit: `2000000` token;
- bitta javob max: `2048` token.

Limitlar mobil ilovadagi **Token boshqaruvi** bo‘limidan yoki `.env` orqali sozlanadi:

```env
TOKEN_DAILY_BUDGET=100000
TOKEN_MONTHLY_BUDGET=2000000
TOKEN_MAX_OUTPUT=2048
TOKEN_RESERVATION_TTL_SECONDS=1800
```

## API

```http
GET /usage
GET /token-settings
POST /token-settings
```

`GET /usage` budget, kunlik/oylik ishlatilgan va qolgan tokenlarni ham qaytaradi. Limit tugasa yangi AI chaqiruvi boshlanmaydi; task retry/backoff orqali keyinroq davom etadi.
