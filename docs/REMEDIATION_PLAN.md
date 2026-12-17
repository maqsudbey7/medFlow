# MedFlow: tuzatish rejasi (2026-12-18, commit 9edc39e)

Holat: **reja. Kod o‘zgartirilmagan.** Dalillar `GAP_ANALYSIS.md` da. Qator raqamlari shu commit uchun.
Daraja: Critical = tashqi odam foydalana oladi yoki ma’lumot yo‘qoladi; High = vakolat yoki ma’lumot yaxlitligi buziladi.

## Topshiriqdagi ta’riflarga aniqlik
- 4: demo mehmoni filialni **o‘chirmaydi** (DB da DELETE huquqi yo‘q), **faolsizlantiradi** va nomini o‘zgartiradi.
- 6: sabab **frontendda**. Server `PUT` yuborilgan to‘liq ro‘yxatni to‘g‘ri saqlaydi.
- 9: `render.yaml` hozir test joylashuvi. Production muhiti hali mavjud emas.

## P0-1. Soxta IP bilan limitni aylanib o‘tish — Critical
- **Kod:** `backend/start.py:83` (`--forwarded-allow-ips *`); `routers/auth.py:17`, `services/access.py:89` (`client.host`).
- **Sabab:** hamma manba ishonchli deb olingan, uvicorn `X-Forwarded-For` ning mijoz yozgan birinchi qiymatini oladi.
- **Ta’sir:** `POST /auth/login` limiti; `login_attempts.ip`; barcha `audit_logs.ip`.
- **Tuzatish:** `--no-proxy-headers`; yangi `MEDFLOW_TRUSTED_PROXY_HOPS` (standart 0 = sarlavhaga ishonilmaydi); bitta `client_ip()` funksiyasi `XFF[-hops]` ni oladi, qiymat yetmasa ulanish IP si.
- **Oldindan kerak:** Render zanjiridagi proxy sonini o‘z so‘rovimiz bilan o‘lchash (hozir noma’lum). Noto‘g‘ri son barcha foydalanuvchini bitta IP ga aylantiradi.
- **Testlar:** hops=0 da soxta sarlavha IP ni o‘zgartirmaydi; hops=1/2 da chapdagi soxta qiymat e’tiborsiz; aylanuvchi soxta IP bilan 429 chiqadi; oddiy kirish ishlaydi.
- **Migratsiya:** yo‘q. **Qaytarish:** env o‘zgaruvchi.

## P0-2. Begona odam hisobni bloklaydi — Critical
- **Kod:** `services/auth.py:15-26`, `config.py:24` (`login_max_failures_per_email = 20`).
- **Sabab:** IP dan qat’i nazar email bo‘yicha qattiq blok.
- **Ta’sir:** `POST /auth/login`, `login_attempts`.
- **Tuzatish (qatlamli):** (a) email+IP: 5/15 daqiqa; (b) IP: 30/15 daqiqa; (c) email bo‘yicha blok **olib tashlanadi**, o‘rniga audit/ogohlantirish. P0-1 siz (a), (b) ishlamaydi.
- **Ochiq aytiladigan murosa:** ko‘p IP dan bitta hisobni taxmin qilish sekinlashmaydi. Yumshatish: 10+ belgi (bor), keng tarqalgan parollar ro‘yxatini rad etish (qo‘shiladi), MFA (P1). Bir klinika bitta IP da bo‘lsa (a) faqat o‘sha email uchun ta’sir qiladi.
- **Testlar:** begona IP dan 100 xatodan keyin egasi to‘g‘ri parol bilan kiradi; bitta IP dan 6-urinish 429; zaif parol rad etiladi; noma’lum va mavjud email javobi bir xil.
- **Migratsiya:** yo‘q.

## P0-3 va P0-10. Demo hisoblar o‘chirilganda va productionda — Critical
- **Kod:** `start.py:62-68`, `services/demo.py:43-47`, `routers/auth.py:24`, `config.py:22`, `render.yaml:26`, `services/access.py:79`.
- **Sabab:** flag faqat **seed**ni boshqaradi, hisoblarni o‘chirmaydi. Muhit tekshiruvi yo‘q. Qo‘shimcha topilma: `authenticate()` klinika `is_active` ligini tekshirmaydi, ya’ni klinika o‘chirilsa ham ochiq sessiyalar ishlaydi.
- **Ta’sir:** `POST /auth/login`, `GET /auth/me`, demo hisob bilan barcha endpointlar, `GET /auth/demo`; `users`, `clinics`, `sessions`.
- **Tuzatish:**
  1. Migratsiya `0004`: `clinics.is_demo boolean NOT NULL DEFAULT false`; `egasi` logini bor klinika `true` qilinadi.
  2. Demo faqat `MEDFLOW_ENVIRONMENT=demo` **va** `MEDFLOW_DEMO=true` bo‘lsa. `MEDFLOW_DEMO=true` + boshqa muhit → server ishga tushmaydi.
  3. Demo ruxsat etilmagan bo‘lsa, login va har bir sessiya tekshiruvi `is_demo` klinikani rad etadi (serverda, seedga bog‘liq emas).
  4. Ishga tushishda demo klinika `is_active=false`, sessiyalari bekor.
  5. `render.yaml` test sayti: `MEDFLOW_ENVIRONMENT=demo`. Production uchun alohida fayl va **alohida baza**, demo o‘zgaruvchisisiz.
- **Testlar:** production+demo=true ishga tushmaydi; demo o‘chiqda `admin/admin` 401 va oldingi cookie 401; demo yoqiqda 9 rol kiradi; oddiy klinika ikkala holatda ishlaydi; `/auth/demo` bo‘sh.
- **Qaytarish:** ustun qo‘shimcha, eski kodga xalal bermaydi (quyidagi "Rollback" ga qarang).

## P0-4. Demo mehmoni tuzilmani buzadi — High
- **Kod:** `routers/clinic.py:72,84,103-136`; `routers/scheduling.py:26-84`; `routers/operations.py:32-48`.
- **Sabab:** demo klinikada ruxsatlar haqiqiy klinikadagidek; faqat demo *hisoblar* himoyalangan.
- **Ta’sir:** `POST/PUT /branches`, `/users*`, `PUT /roles/{id}/permissions`, `/doctors*`, `/time-off*`, `/rooms*`, `/services*`, `/dental-conditions`; mos jadvallar.
- **Tuzatish:** bitta joyda (`services/access.require`): `is_demo` klinikada `branches.manage, users.manage, roles.manage, schedule.manage, services.manage` talab qiladigan **o‘zgartiruvchi** so‘rov → `403 demo_read_only`. Ko‘rish ochiq. UI tugmalarni yashiradi (bu himoya emas). Bir martalik tozalash: demo klinikadagi `@` li hisoblar faolsizlantiriladi, filial tiklanadi.
- **Testlar:** har endpoint demoda 403; bemor/qabul/to‘lov demoda ishlaydi; oddiy klinika egasi hammasini qila oladi.
- **Qolgan xavf:** mehmon demo bemor yozuvlarini axlatga to‘ldira oladi. Davriy to‘liq reset — P1.

## P0-5. Boshqa filial hisobiga to‘lov — High
- **Kod:** `services/finance.py:45` (`_invoice`), `161` (`pay`), `190` (`use_advance`), `206` (`refund`).
- **Sabab:** to‘lov filiali tekshiriladi, hisob (`invoices.branch_id`) filiali tekshirilmaydi.
- **Ta’sir:** `POST /payments`, `POST /payments/{id}/allocate`, `POST /refunds`; `payments`, `payment_allocations`, `refunds`. (`/invoices/{id}/void` to‘g‘ri tekshiradi.)
- **Tuzatish:** `_invoice(..., branch_id)` so‘rovida `AND i.branch_id = :branch`; `pay` da hisob filiali = to‘lov filiali; `allocate`/`refund` da hisob filiali bo‘yicha ham `require_branch`. Qo‘shimcha himoya: `0004` da `payment_allocations` ga trigger.
- **Qaror kerak:** A filialda olingan avansni B filial hisobiga ishlatish mumkinmi? Taklif: faqat **ikkala** filialga ruxsati bor xodim.
- **Mavjud ma’lumot:** filiallararo taqsimotlar o‘zgartirilmaydi, hisobot so‘rovi bilan ko‘rsatiladi.
- **Testlar:** 2-filial kassiri → 403/404 (uchala endpoint); o‘z filiali → 201; ikki filialli/egasi avansni ko‘chira oladi; qisman to‘lov va idempotentlik testlari o‘tadi.

## P0-6. Rol almashtirilganda biriktirishlar o‘chadi — High
- **Kod:** `frontend/src/pages/Clinic.tsx:121-122`; `services/users.py:99-103`.
- **Sabab:** UI bitta rol va birinchi filialdan iborat ro‘yxat yuboradi.
- **Ta’sir:** `PUT /users/{id}/roles`; `user_roles` (DELETE + INSERT).
- **Tuzatish:** barcha (rol, filial) qatorlarini ko‘rsatadigan oyna, qo‘shish/olib tashlash va tasdiq; so‘rovda `expected` (ko‘rilgan holat), mos kelmasa `409`. Ilgari yo‘qolganlari `audit_logs` (`user.roles_changed.before`) dan tiklanadi.
- **Testlar:** 2 rol/2 filialli xodimga qo‘shilganda eskilari qoladi; faqat tanlangani o‘chadi; eskirgan `expected` 409; filial admini doiradan tashqarisiga tegolmaydi.

## P0-7. Laborant buyurtma yarata olmaydi — High (ish jarayoni)
- **Kod:** `permissions.py:49,61`; `services/operations.py:104-107`; `pages/Business.tsx:218,239`.
- **Sabab:** `lab.manage` bor, lekin buyurtma `patients.view` talab qiladi.
- **Ta’sir:** `POST /lab-orders`, `GET /patients`; `lab_orders`.
- **Tuzatish:** laborantga `patients.view` **berilmaydi**. Yangi `GET /lab-orders/patients?q=` (`lab.manage`, filial doirasida, faqat id, ism, karta raqami; kamida 2 harf; limit 8). `add_lab_order` bemor filialini `lab.manage` bo‘yicha tekshiradi.
- **Testlar:** laborant yaratadi; boshqa filial/klinika bemori 404; javobda telefon va tibbiy ma’lumot yo‘q; laborant `/patients` 403; shifokor oqimi ishlaydi.
- **Migratsiya:** yo‘q.

## P0-8. Stomatolog material sarfini yoza olmaydi — High (ish jarayoni)
- **Kod:** `permissions.py:55`; `services/operations.py:71-72`; `routers/operations.py:184`; `pages/Business.tsx:163`.
- **Sabab:** barcha ombor harakatlari bitta `inventory.manage` ostida.
- **Ta’sir:** `POST /stock-movements`; `stock_movements`, `permissions`, `role_permissions`.
- **Tuzatish:** yangi `inventory.consume` (migratsiya `0005`, mavjud klinikalarga ham): faqat `kind=consume`. Kirim, tuzatish, hisobdan chiqarish avvalgidek `inventory.manage`. Sarf oynasi.
- **Qaror kerak:** assistentga ham beriladimi? Taklif: ha.
- **Testlar:** stomatolog sarflaydi (201), kirim/tuzatish 403; ombor mudiri hammasini qiladi; manfiy qoldiq 409; boshqa filial 403.
- **Keyin (P1):** sarfni muolajaga bog‘lash (`treatment_item_id`).

## P0-9. Bazada backup yo‘q — Critical (haqiqiy ma’lumotdan oldin)
- **Joy:** `render.yaml:5,14` (`plan: free`). Ilova kodi muammosi emas.
- **Tuzatish:** alohida production muhiti, pullik boshqariladigan PostgreSQL yoki O‘zbekistondagi server; kunlik shifrlangan `pg_dump` boshqa joyga; saqlash muddati; ogohlantirish; har oy tiklash mashqi. Taklif etilgan RPO 24 soat, RTO 4 soat (tasdiqlansin).
- **Sizdan:** hosting va byudjet tanlovi, hisob ochish va to‘lov. Buni men bajara olmayman.
- **Qabul mezoni:** bo‘sh bazaga tiklab, yozuvlar soni va balanslar solishtirilgan. Shu bajarilmaguncha haqiqiy bemor kiritilmaydi.

## Rollback (muhim)
`start.py:41` har ishga tushishda `alembic upgrade head` qiladi. Bazada `0004` turganda eski versiyaga qaytilsa, eski kod bu reviziyani tanimaydi va ishga tushmaydi (Alembic xatti-harakati; hali sinab ko‘rilmagan).
Yechim: **birinchi reliz oldidan** `start.py` "baza koddan yangi" holatida migratsiyani o‘tkazib yuboradigan qilinadi va alohida chiqariladi. Migratsiyalar faqat qo‘shimcha (ustun/jadval qo‘shish). `0001–0003` o‘zgartirilmaydi. Har relizdan oldin baza nusxasi.

## Relizlar tartibi
| Reliz | Tarkibi | Migratsiya |
|---|---|---|
| R0 | rollbackka chidamli `start.py` | yo‘q |
| R1 | P0-1, 2, 3, 4, 10 | 0004 |
| R2 | P0-5, 6 | trigger 0004 ga kiradi yoki alohida |
| R3 | P0-7, 8 | 0005 |
| R4 | P0-9 (infratuzilma) | yo‘q |

Har relizda: barcha testlar + CI konteyner sinovi, lokal brauzerda asosiy oqim, hujjat yangilanishi, deploydan keyin jonli tekshiruv.

## Keyingi ustuvorliklar (reja, amalda yo‘q)
- **P1:** production baza va backup, monitoring, MFA va parol tiklash, tibbiy karta, stomatolog tasdiqlagan odontogramma, davolash jarayoni, moliyaviy yaxlitlik, chek chop etish.
- **P2:** oy ko‘rinishi, takroriy qabul, kutish ro‘yxati, yetkazib beruvchi va xarid, partiya/muddat, laboratoriya jarayonlari, mobil UX, portal, bildirishnomalar.
- **P3:** super admin, obunalar, Click/Payme, Telegram/SMS/email, kengaytirilgan tahlil.
