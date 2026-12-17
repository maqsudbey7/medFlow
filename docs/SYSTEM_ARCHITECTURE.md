# Arxitektura
Modulli monolit: React SPA → `/api/v1` (FastAPI) → PostgreSQL. Redis va fon vazifalari hali kerak emas.

```
backend/  main.py, config.py, database.py, permissions.py
          routers/ (yupqa)  services/ (biznes qoidalar)  models/  schemas/  utils/  migrations/  tests/
frontend/ src/pages/  src/lib/ (api, i18n, auth)  src/ui.tsx
```
Alohida repository qatlami yo‘q: so‘rovlar oddiy bo‘lgani uchun service SQLAlchemy sessiyasidan foydalanadi.

## So‘rov oqimi
Cookie → `auth_lookup_session` → `app.clinic_id` tranzaksiyaga bog‘lanadi (RLS) → sessiya va CSRF tekshiruvi →
ruxsat va filial doirasi → service → o‘zgarish va audit bitta tranzaksiyada commit.

## Qarorlar
- JWT o‘rniga server sessiyasi: darhol bekor qilish mumkin; bazada faqat token xeshi saqlanadi.
- Sinxron SQLAlchemy + psycopg 3: sodda; yuklama sinovi talab qilsa qayta ko‘riladi.
- API xatolari kod qaytaradi (`error.code`), matn frontend tarjimasida.
- API hujjati: development rejimida `/api/docs`.
