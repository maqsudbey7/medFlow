# MedFlow — qisqacha koʻrinish (oʻzbekcha)

**Holat:** 1-bosqich (tahlil va arxitektura) hujjatlari tayyor. **Ilova kodi hali yozilmagan**: spetsifikatsiyaga koʻra avval tasdiq kerak.

## Nima qilingan
Mahsulot va dastur talablari, modullar, maʼlumotlar bazasi loyihasi (100 jadval) va ERD, API katalogi, sahifalar xaritasi, foydalanuvchi yoʻllari, dizayn tizimi, xavfsizlik, klinikalar maʼlumotini ajratish, biznes qoidalari, test va joylashtirish rejasi, yoʻl xaritasi, xatarlar.

## Muhim qarorlar
- Modulli monolit: FastAPI + PostgreSQL + React.
- Har bir klinika maʼlumoti `clinic_id`, RLS va tashqi kalitlar bilan ajratiladi.
- Klinik yozuvlar oʻchirilmaydi, tarix saqlanadi.
- Netlify faqat shu statik hujjatlar uchun. Ilova va bemor maʼlumotlari alohida serverda turishi kerak.

## Sizdan kerak boʻlgan javoblar
1. Sinov klinikasi va maslahatchi stomatolog bormi?
2. Server qayerda boʻladi, budjet qancha?
3. Birinchi versiya (bemorlar, qabul, odontogramma, davolash rejasi, toʻlov, Telegram eslatma) maqbulmi?
4. Shifokor foizi qaysi summadan hisoblanadi: bajarilgan, hisoblangan yoki toʻlangan?
5. Click yoki Payme bilan shartnoma bormi?
6. Fiskal chek MedFlow orqali chiqishi shartmi?

Toʻliq roʻyxat: OPEN_QUESTIONS.md. Huquqiy bandlar: COMPLIANCE_CHECKLIST.md (yurist tekshiruvi shart).
