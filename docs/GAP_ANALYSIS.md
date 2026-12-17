# MedFlow audit va gap analysis (2026-12-18, commit 9edc39e)

## Tekshirish usuli va chegaralari
- Ishga tushirildi: backend 66/66 test, frontend 10/10 test, build, `npm audit` (0 zaiflik).
- Shubhali joylar test bazasida vaqtinchalik sinov bilan isbotlandi (quyida "sinov").
- Telefon (375×812) o‘lchami lokal nusxada 16 sahifada o‘lchandi.
- Internetdagi saytda faqat javob sarlavhalari va ochiq sahifalar tekshirildi; unga kirilmadi va hujum sinovi qilinmadi.
- Tekshirilmadi: haqiqiy telefon, ekran o‘quvchi, rang kontrasti, yuklama, tiklash, huquqiy va klinik ekspertiza.
- `pip-audit` shu auditda qayta ishga tushirilmadi.

## Holat yangilanishi (0.4.0)
- **Tuzatildi, testlangan:** C1 (jonli proxy soni o‘lchab sozlanadi), C2, C3, H1, H2, H3, M1 (qisman: kesh va sahifa bo‘yicha yuklash), M2, M3, M5, M7.
- **Bajarildi:** yangi bosh sahifa; bemorlar filtrlari; tibbiy karta (kasalliklar, dorilar, anamnez, klinik qaydlar), roziliklar, faoliyat tarixi; SVG odontogramma (H6 — stomatolog tasdig‘i kutilmoqda).
- **Hali yo‘q:** C4 (backup), H4 (MFA), fayl/rentgen yuklash (xususiy obyekt ombori kerak), tish yozuvini qabulga bog‘lash, yuzali davolash rejasi, global filial tanlagich.

## Holat (0.5.0)
**Qo‘shildi (backend testlangan):** fayl va rentgen (bazada, 5 MB, klinikaga 200 MB), tish yozuvini qabulga bog‘lash, rejada yuza/shifokor/davomiylik,
filial tanlagich, reja bajarilishi va chop etish, kalendar oy ko‘rinishi, takroriy qabul, kutish ro‘yxati, filial narxlari,
ish haqi (foiz + har muolaja + maosh), kassa farqi sababi, chek, yetkazib beruvchi va xarid, partiya muddati, qo‘ng‘iroq natijasi,
ikki bosqichli kirish, zaxira nusxasi vazifasi (sozlanmagan).

**Qilinmadi**
- Bemor portali: bemor shaxsini tasdiqlash uchun SMS xizmati kerak.
- Click, Payme, SMS, Telegram, email (jumladan parolni email orqali tiklash): kalit va shartnoma kerak.
- SaaS super admin va obunalar: tashqi narsaga bog‘liq emas, lekin hali qurilmagan.
- Obyekt ombori, monitoring/ogohlantirish, yuklama sinovi, takroriy qabulni birga bekor qilish, partiya bo‘yicha sarf, kompensatsiya tarixi.
- Stomatolog, yurist va haqiqiy telefonda tekshiruv.

## 1. Topilmalar (2026-12-18 audit, 0.3.0 holati)

### Critical
| ID | Joy | Dalil | Ta’sir | Yechim | Qabul mezoni |
|---|---|---|---|---|---|
| C1 | `start.py`, uvicorn `--forwarded-allow-ips *` | Kutubxona `X-Forwarded-For` birinchi qiymatini oladi. Sinov: soxta IP bilan 40 urinishda 429 chiqmadi | IP limiti chetlab o‘tiladi, auditdagi IP soxta bo‘lishi mumkin | Faqat ishonchli proxy qo‘shgan qiymatni olish (Render proxy zanjirini o‘lchab) | Soxta sarlavha limitga va auditga ta’sir qilmaydi |
| C2 | `services/auth.py` email bo‘yicha limit | Sinov: begonaning 20 xato urinishidan keyin to‘g‘ri parolli egasi 429 oldi | Istalgan odam istalgan hisobni 15 daqiqaga bloklaydi, takrorlasa doimiy | Qattiq blok o‘rniga kechikish/captcha, tanish qurilmaga istisno, MFA | Begona urinish qonuniy foydalanuvchini bloklamaydi |
| C3 | `services/demo.py`, `start.py` | Sinov: `MEDFLOW_DEMO=false` bo‘lsa ham `admin/admin` kiradi | Demo o‘chirildi deb o‘ylanganda ochiq hisoblar qoladi | Demo o‘chiq bo‘lsa demo klinikani faolsizlantirish; productionda seed taqiqi | O‘chirilgach demo login 401 |
| C4 | Butun tizim | Backup, tiklash sinovi, monitoring yo‘q; Render bepul bazasi 30 kunda ishlamay qoladi | Ma’lumot butunlay yo‘qoladi | Pullik baza, shifrlangan backup, tiklash mashqi | Backupdan bo‘sh serverga tiklash sinovi o‘tgan |

### High
| ID | Joy | Dalil | Ta’sir | Yechim | Qabul mezoni |
|---|---|---|---|---|---|
| H1 | `services/finance.py` `pay`, `use_advance` | Sinov: 2-filial kassiri 1-filial hisobiga to‘lov kiritdi (201) | Filial cheklovi va filial hisobotlari buziladi | Hisob filiali to‘lov filialiga teng va ruxsat doirasida bo‘lsin; qoidani egasi bilan tasdiqlash | Boshqa filial hisobi 403/409 |
| H2 | Demo klinika | Sinov: mehmon filialni o‘chirdi, qayta ishga tushishda tiklanmadi; `.example.com` kabi email bilan doimiy egasi hisobi yaratdi | Demo buziladi, begona email band qilinadi, demo suiiste’mol qilinadi | Demoda boshqaruv amallarini taqiqlash va davriy to‘liq reset | Mehmon demo tuzilmasini o‘zgartira olmaydi |
| H3 | `Clinic.tsx` rol almashtirish | Kod: bitta rol va birinchi filial yuboriladi | Bir nechta rol/filialli xodimning huquqlari ogohlantirishsiz o‘chadi | To‘liq biriktirishlar oynasi va tasdiq | Mavjud biriktirishlar saqlanadi |
| H4 | Auth | MFA va o‘zi parol tiklash yo‘q | Bitta parol o‘g‘irlansa barcha tibbiy ma’lumot ochiladi | TOTP MFA (egasi/admin majburiy), email tiklash | Testlar va tiklash kodlari |
| H5 | Bemor kartasi | Tibbiy tarix, kasalliklar, dorilar, klinik qayd, rozilik, hujjat/rentgen yo‘q | Shifokor qog‘ozsiz ishlay olmaydi | 3-bosqich | Har yozuvda muallif, vaqt, tuzatish sababi |
| H6 | `PatientTabs.tsx` tish kartasi | Raqamli kataklar; yuzalar matn bilan; mavjud/reja/bajarilgan ajratilmagan; telefonda jag‘ning yarmi ko‘rinadi, 37/39 nishon 40px dan kichik | Asosiy klinik vosita yaroqsiz | SVG odontogramma | Stomatolog tasdig‘i; 375px da gorizontal surishsiz |
| H7 | Kassa/Hisob | Chek va hisobni chop etish yo‘q | Bemorga hujjat berib bo‘lmaydi | Chop etiladigan chek/hisob (fiskal emas; Q7) | PDF/print ishlaydi |
| H8 | Jamoa | Klinika xodimlari va stomatolog bilan sinov bo‘lmagan | Jarayonlar noto‘g‘ri bo‘lishi mumkin | Pilot klinika (eski hujjat Q1) | Kuzatilgan sinov qaydlari |

### Medium
| ID | Joy | Dalil | Yechim |
|---|---|---|---|
| M1 | `main.py` | Internetda JS/CSS ham `Cache-Control: no-store`; JS 538 KB (gzip 166 KB) | Assetlarga uzoq kesh, sahifa bo‘yicha code splitting |
| M2 | `permissions.py` | Sinov: laborant buyurtma yarata olmaydi (404) | Bemor tanlash uchun cheklangan ruxsat |
| M3 | `permissions.py` | Sinov: stomatolog material sarfini yoza olmaydi (403) | `inventory.consume`, muolajaga bog‘lash |
| M4 | `schemas/operations.py` | Sinov: 0,01 so‘m to‘lov qabul qilindi | So‘mda butun qiymat (klinika sozlamasi) |
| M5 | `Insights.tsx` audit | `medical.viewed` kabi ichki kodlar ko‘rinadi | Tarjima, filtr, bemor/obyekt nomi |
| M6 | i18n | Tarjimasiz xato kodlari: csrf_failed, invalid_condition, invalid_role, invalid_user, not_authenticated, owner_role_locked, password_change_required, possible_duplicate, unknown_permission (ayrimlari UI’da chiqmaydi) | Qo‘shish va kalitlar mosligi testi |
| M7 | Bemor sahifasi (telefon) | "Hisob-kitob" bo‘limi ekrandan tashqarida | Ko‘rinadigan bo‘lim tanlagich |
| M8 | Telefon nishonlari | Bemorlar 7/10, xizmatlar 6/19, bemor profili 6/14 element 40px dan kichik | Kamida 44px |
| M9 | `PatientTabs.tsx` to‘lov | Hisob almashtirilsa summa yangilanmaydi | Bog‘langan maydonlar, to‘lov usuli tugmalari |
| M10 | `Business.tsx` va boshqalar | Bitta `send.error` bir necha shaklda chiqadi; muvaffaqiyat xabari yo‘q | Har shaklga alohida holat, toast |
| M11 | Ro‘yxatlar | Lab 200, ombor harakati 100, xarajat 100, smena 30, qabul 2000 da jim kesiladi | Sahifalash |
| M12 | `start.py`/`main.py` | API o‘z DB roli RLS ga bo‘ysunishini ishga tushishda tekshirmaydi | Owner/superuser bo‘lsa to‘xtash |
| M13 | Frontend testlari | 10 test faqat format va sana funksiyalari; sahifa va oqim testi yo‘q | Komponent va e2e testlar |
| M14 | Fon ishlari | Eski sessiya va login urinishlari tozalanmaydi | Davriy tozalash |

### Low
- L1: Demo qabullari faqat bir marta yaratiladi, bir necha kundan keyin bugungi ko‘rsatkich bo‘sh.
- L2: Smena va to‘lovlarda faqat sana, vaqt ko‘rsatilmaydi.
- L3: Narx va filialni tahrirlash ketma-ket savol oynalari orqali.
- L4: Bemor qidiruvi har harfda so‘rov yuboradi (debounce yo‘q).

## 2. Imkoniyatlar holati
"Tasdiqlangan" = avtomatik test va brauzerda bosib ko‘rilgan.

| Imkoniyat | Holat |
|---|---|
| Kirish, sessiya, CSRF | Tasdiqlangan (C1, C2 bilan) |
| Klinika izolyatsiyasi (RLS) | Testlangan; fayl, eksport, fon vazifalari hali yo‘q |
| Bemor ro‘yxati, qidiruv, dublikat, allergiya, arxiv | Tasdiqlangan (arxiv faqat testda) |
| Qabullar: kun/hafta, to‘qnashuv, holatlar | Tasdiqlangan |
| Xona, ta’til, ish vaqtidan tashqari yozish | Implement qilingan, UI sinalmagan |
| Davolash rejasi, rozilik, hisob, qisman to‘lov | Tasdiqlangan |
| Qaytarish, avans, kassa smenasi, xarajat | Backend testlangan, UI sinalmagan |
| Tish kartasi | Qisman (H6) |
| Ombor, laboratoriya | Qisman; backend testlangan |
| Hisobot, CSV | Qisman; CSV yuklash sinalmagan |
| Rollar, filiallar, xodimlar | Qisman (H1, H3) |
| Eslatmalar | Faqat qo‘ng‘iroq ro‘yxati |
| Oy ko‘rinishi, takroriy qabul, kutish ro‘yxati, uskuna | Yo‘q |
| Bildirishnomalar markazi, global qidiruv | Yo‘q |
| Yetkazib beruvchi, xarid buyurtmasi, partiya hisobi, birlik konvertatsiyasi, rezerv | Yo‘q |
| Ish haqi: qat’iy, har muolaja, aralash | Yo‘q (faqat foiz, hisobot sifatida) |
| Bemor portali, SaaS super admin, obunalar | Yo‘q |
| Click/Payme, SMS, Telegram, email | Kalit va shartnoma kerak |
| Huquqiy moslik | Yurist tekshiruvi kerak |

## 3. Avvalgi hujjatlar bilan ziddiyatlar (`phase-1-architecture` branch)
Faqat `OPEN_QUESTIONS.md` va `PRODUCT_REQUIREMENTS.md` boshi solishtirildi.

| Avvalgi qaror | Hozirgi kod |
|---|---|
| Bitta login bir necha klinikada ishlaydi | Email bitta klinikaga bog‘langan |
| Shifokor foizi sozlanadi, standart — yig‘ilgan puldan | Faqat bajarilgan ishdan |
| Norasmiy (fiskal bo‘lmagan) chek | Chek yo‘q |
| Bemor birlashtirish (audit bilan) | Yo‘q |
| Narx: filial bo‘yicha, sanadan kuchga kiradi | Bitta narx + tarix |
| MVP da Telegram eslatma | Yo‘q |
| Rentgen fayllari V1 da | Yo‘q |
| Server O‘zbekistonda | Test server Frankfurtda |

## 4. Yetishmayotgan hujjatlar
`main` branchda yo‘q: PRODUCT_REQUIREMENTS, ERD (faqat DATABASE_DESIGN ichida qisqa), API_SPECIFICATION, UI_UX_GUIDELINES,
DESIGN_SYSTEM, TENANT_ISOLATION, TESTING_STRATEGY, BACKUP_AND_RECOVERY. Avvalgi branchdagi nusxalar amaldagi kodga moslanishi kerak.

## 5. Tavsiya etilgan tartib
0. Shoshilinch xavfsizlik: C1, C2, C3, H1, H2, H3, M12.
1. UI/UX: dizayn tizimi, telefon, shakllar (M1, M5–M10, L2–L4), chek (H7).
2. Bemor kartasi va odontogramma (H5, H6) — stomatolog bilan.
3. Davolash oqimi holatlari, shifokor biriktirish, sarf (M3).
4. Kalendar: oy, takroriy, kutish ro‘yxati, resurs.
5. Moliya: ish haqi modellari, solishtirish.
6. Ombor va laboratoriya (M2, M4).
7. CRM va portal. 8. SaaS va integratsiyalar.
9. Production: C4, H4, yuklama va tiklash sinovi. **C4 va H4 haqiqiy bemor ma’lumotidan oldin majburiy.**
