# MedFlow

Stomatologiya klinikalari uchun ko‘p tenantli SaaS. **Holati: dastlabki bosqich (0.3.0), hali production uchun tayyor emas.**

## Ishlayotgan qismlar
Kirish va sessiyalar, rollar va ruxsatlar (filial bo‘yicha), klinika izolyatsiyasi (PostgreSQL RLS), filiallar,
xodimlar, bemorlar (ro‘yxat, qidiruv, dublikat ogohlantirishi, arxiv, allergiya), jadval va qabullar
(shifokor, xona, ish vaqti, kalendar, to‘qnashuv himoyasi), xizmatlar, tish kartasi, davolash rejasi, hisob va to‘lov,
kassa, ombor, laboratoriya, eslatmalar, hisobotlar, audit yozuvi, o‘zbek/rus interfeys.

## Windows'da ishga tushirish (Docker shart emas)
`.env.example` faylini `.env` ga nusxalab, parollarni o‘zgartiring. Loyiha qisqa yo‘lli papkada bo‘lsin
(masalan `C:\dev\medflow`): uzun yo‘lda PostgreSQL va Python DLL fayllari yuklanmaydi.

```powershell
.\db\db.ps1 start
python -m venv backend\.venv
backend\.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
cd backend
.venv\Scripts\python bootstrap_db.py
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python manage.py seed-dev      # demo klinika; parol: ..\dev-credentials.txt
.venv\Scripts\python -m uvicorn main:app --port 8000
```
Boshqa terminalda: `cd frontend`, `npm ci`, `npm run dev`, so‘ng http://localhost:5173

Haqiqiy klinika ochish: `.venv\Scripts\python manage.py create-clinic` (parolni o‘zingiz kiritasiz).

## Testlar
`backend` ichida `python -m pytest`, `frontend` ichida `npm test` va `npm run build`.
Testlar faqat `medflow_test` bazasini tozalaydi.

## Hujjatlar
`docs/` papkasi. Faqat amalda bor narsalar "tayyor" deb yozilgan.

Qo‘llanma: [docs/USER_GUIDE.md](docs/USER_GUIDE.md) · Joylashtirish: [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md)
