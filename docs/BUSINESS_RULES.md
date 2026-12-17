# Biznes qoidalar: jadval va qabullar
Manba: `backend/services/scheduling.py`, migratsiya 0002. Testlar: `backend/tests/test_scheduling.py`.

## Band qilish
- Shifokor, xona va bemor uchun ustma-ust qabul bazada taqiqlanadi (`EXCLUDE` cheklovi). Ketma-ket (10:00–10:30, 10:30–…) mumkin.
- Shifokorning tanaffusi (buffer) qabuldan keyin shifokorni band qiladi. Masalan 10 daqiqada 10:00–10:30 dan keyin eng erta 10:40.
- Bekor qilingan va "kelmadi" qabullar vaqtni bo‘shatadi.
- Vaqtlar klinika mahalliy vaqtida, 5 daqiqalik qadamda, 5–480 daqiqa, bir kun ichida. O‘tgan sanaga yozilmaydi.
- Ish vaqtidan tashqari yoki ta’tilga yozish faqat `schedule.manage` egasiga va ochiq tasdiq bilan; auditga tushadi.
- Ta’til qo‘shilganda mavjud qabullar bekor qilinmaydi, soni ko‘rsatiladi.
- Arxivdagi bemor yozilmaydi.

## Holatlar
| Holatdan | Mumkin |
|---|---|
| scheduled | confirmed, arrived, cancelled, no_show |
| confirmed | arrived, cancelled, no_show |
| arrived | in_progress, cancelled |
| in_progress | completed |
| no_show | arrived (kechikib keldi yoki xato belgilangan) |
| completed, cancelled | yo‘q |

- Bekor qilishga sabab shart. "Keldi/qabulda/yakunlandi" kelajak kunga, "kelmadi" boshlanish vaqtidan oldin qo‘yilmaydi.
- Vaqtni o‘zgartirish faqat scheduled/confirmed; holat yana scheduled bo‘ladi.
- Har bir o‘zgarish tarixda qoladi; eskirgan versiya bilan yozish rad etiladi.
- Qabul "yakunlandi" bo‘lishi davolash bajarilganini anglatmaydi (davolash moduli hali yo‘q).

## Taxminlar (klinika bilan tasdiqlash kerak)
Holat o‘tishlari, buffer ta’siri, o‘tgan sanaga yozishni taqiqlash.

# Davolash, moliya, ombor, laboratoriya
- Xizmat narxini server belgilaydi; narx o‘zgarsa eski hisoblar o‘zgarmaydi, tarix saqlanadi.
- Chegirma, qaytarish, hisobni va xarajatni bekor qilish: `finance.approve`.
- Reja: taklif → tasdiqlangan (rozilik qanday olingani yoziladi) yoki bekor. Ish faqat tasdiqlangan rejada bajariladi;
  "bajarildi" qaytarilmaydi; bir ish ikki marta hisoblanmaydi.
- Hisob qarzi = jami − (to‘lov taqsimoti − qaytarish). Ortiqcha to‘lov rad etiladi; hisobsiz to‘lov avans bo‘ladi.
- Bir to‘lov so‘rovi takrorlansa ikkinchi marta olinmaydi.
- To‘lov bo‘lgan hisob bekor qilinmaydi (avval qaytarish). Naqd amallar ochiq smena talab qiladi;
  yopilgan smena o‘zgartirilmaydi.
- Ombor qoldig‘i harakatlar yig‘indisi, manfiy bo‘lmaydi. Sarf avtomatik emas, qo‘lda yoziladi.
- Laboratoriya: buyurtma → tayyorlanmoqda → qabul qilindi → o‘rnatildi.

## Hisobot formulalari
| Ko‘rsatkich | Hisoblanishi (tanlangan davr, klinika vaqti) |
|---|---|
| Hisob yozilgan | bekor qilinmagan hisoblar summasi |
| Yig‘ilgan pul | to‘lovlar − qaytarishlar |
| Kassa natijasi | yig‘ilgan − bekor qilinmagan xarajatlar. **Foyda emas** (ish haqi, material qiymati kirmaydi) |
| Qarz | davrdan qat’i nazar, hozirgi to‘lanmagan qoldiq |
| Kelmaganlar ulushi | kelmadi ÷ (yakunlandi + kelmadi) |
| Shifokor ulushi | bajarilgan ishlar summasi × shifokor foizi. Ma’lumot uchun, to‘lov qaydnomasi emas |
