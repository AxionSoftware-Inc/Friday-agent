# Universal structured result schema

Barcha qidiruv capability’lari bir xil `friday.collection.v2` formatidan foydalanadi. Job, tadbir, mahsulot, narx, yangilik yoki nomaʼlum mavzu uchun alohida JSON schema kerak emas.

```json
{
  "schema": "friday.collection.v2",
  "version": 2,
  "type": "collection",
  "items": [
    {
      "item_id": "stable-hash",
      "title": "...",
      "organization": "...",
      "date": "...",
      "location": "...",
      "price": "...",
      "status": "...",
      "description": "...",
      "url": "...",
      "source": {"title": "...", "url": "..."},
      "attributes": {}
    }
  ],
  "meta": {"count": 1, "source_count": 1}
}
```

`item_id` URL yoki sarlavhadan deterministik yaratiladi. Nomaʼlum yoki capability’ga xos maydonlar `attributes` ichida saqlanadi; shu sababli schema kelajakdagi task turlarini buzmaydi.
