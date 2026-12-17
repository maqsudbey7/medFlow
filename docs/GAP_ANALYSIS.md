# Gap analysis (2026-12-17, 0.3.0)

| Modul | Holat |
|---|---|
| Auth, RBAC, filial, tenant izolyatsiyasi | Bor. MFA va email orqali parol tiklash yo‘q (admin vaqtinchalik parol beradi) |
| Bemorlar | Qisman: tibbiy tarix, fayl/rasm yuklash, rozilik hujjati yo‘q |
| Tish kartasi, davolash rejasi | Bor, lekin stomatolog ko‘rigidan o‘tmagan; yuza bo‘yicha chizma yo‘q |
| Jadval | Qisman: oy ko‘rinishi, takroriy qabul, kutish ro‘yxati yo‘q |
| Xizmatlar | Qisman: filial narxi va aksiyalar yo‘q |
| Moliya, kassa | Bor. Ish haqi faqat foizli model; rasmiy buxgalteriya va soliq integratsiyasi yo‘q |
| Ombor | Qisman: xarid buyurtmasi, yetkazib beruvchi kartasi, birlik konvertatsiyasi, rezerv yo‘q |
| Laboratoriya | Qisman: hamkor kartasi, to‘lov, biriktirma yo‘q |
| CRM | Qo‘ng‘iroq ro‘yxati va vazifalar. SMS/Telegram/email yuborilmaydi |
| Hisobotlar | Asosiylari bor; qaytuvchanlik, yo‘qotish hisobotlari yo‘q |
| Bemor portali, SaaS super admin va obuna, Click/Payme, hujjatlar | Yo‘q |
| Production | Backup, tiklash sinovi, monitoring, yuklama va xavfsizlik sinovi yo‘q |

## Asosiy xavflar
1. Backup yo‘q: haqiqiy bemor ma’lumotini kiritib bo‘lmaydi.
2. MFA yo‘q.
3. O‘zbekiston qonunchiligiga moslik (mahalliy saqlash ham) tekshirilmagan.
4. Klinik atamalar va jarayonlar stomatolog va klinika xodimlari bilan sinalmagan.
