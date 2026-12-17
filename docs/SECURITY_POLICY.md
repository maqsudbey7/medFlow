# Xavfsizlik va tenant izolyatsiyasi

## Amalda bor
- Argon2id; vaqtinchalik parol birinchi kirishda almashtiriladi
- HttpOnly, SameSite=Lax cookie (production'da Secure); 12 soat mutlaq, 2 soat harakatsizlik muddati
- CSRF token barcha o‘zgartiruvchi so‘rovlarda; logout/parol almashtirish/faolsizlantirish sessiyani bekor qiladi
- 15 daqiqada email+IP uchun 5, IP uchun 30 muvaffaqiyatsiz urinish limiti
- Qat’iy kirish validatsiyasi (noma’lum maydon rad etiladi); xato javobida kiritilgan qiymat qaytmaydi
- Ikki qatlamli tenant izolyatsiyasi: ilova filtri + PostgreSQL RLS
- O‘zida yo‘q ruxsatni hech kim bera olmaydi; egasi roli qulflangan
- Audit: kirish, chiqish, parol, xodim, rol, filial, bemor o‘zgarishlari, tibbiy ma’lumotni ko‘rish

## Yo‘q
MFA, parolni tiklash, diskda shifrlash, backup, CSP/HSTS, alerting, muvaffaqiyatsiz kirishlarni klinika auditida ko‘rsatish,
tashqi penetratsion test. Tizim xavfsizlik ko‘rigidan o‘tmagan.

## Ruxsat matritsasi (yangi klinika uchun boshlang‘ich qiymat)
Klinika egasi o‘zgartira oladi. O‘chirish (delete) amali hech bir rolda yo‘q: faqat arxivlash/faolsizlantirish.

Traceback (most recent call last):
  File "<string>", line 5, in <module>
    for p in PERMISSIONS: print('| '+p+' | '+' | '.join('\u2714' if p in ROLE_TEMPLATES[c][2] else '' for c in codes)+' |')
                          ~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\user\AppData\Local\Python\pythoncore-3.14-64\Lib\encodings\cp1251.py", line 19, in encode
    return codecs.charmap_encode(input,self.errors,encoding_table)[0]
           ~~~~~~~~~~~~~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
UnicodeEncodeError: 'charmap' codec can't encode character '\u2714' in position 19: character maps to <undefined>
| Ruxsat | owner | admin | receptionist | dentist | assistant | cashier | accountant | inventory_manager | lab_employee |
|---|---|---|---|---|---|---|---|---|---|
| dashboard.view | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| patients.view | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |  |  |
| patients.create | ✔ | ✔ | ✔ | ✔ |  |  |  |  |  |
| patients.edit | ✔ | ✔ | ✔ | ✔ |  |  |  |  |  |
| patients.archive | ✔ | ✔ |  |  |  |  |  |  |  |
| medical.view | ✔ | ✔ |  | ✔ | ✔ |  |  |  |  |
| medical.edit | ✔ | ✔ |  | ✔ |  |  |  |  |  |
| branches.view | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| branches.manage | ✔ | ✔ |  |  |  |  |  |  |  |
| users.view | ✔ | ✔ |  |  |  |  |  |  |  |
| users.manage | ✔ | ✔ |  |  |  |  |  |  |  |
| roles.manage | ✔ |  |  |  |  |  |  |  |  |
| audit.view | ✔ | ✔ |  |  |  |  |  |  |  |
| appointments.view | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |  |  |  |
| appointments.manage | ✔ | ✔ | ✔ | ✔ |  |  |  |  |  |
| schedule.manage | ✔ | ✔ |  |  |  |  |  |  |  |
| services.view | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |  |  |
| services.manage | ✔ | ✔ |  |  |  |  |  |  |  |
| finance.view | ✔ | ✔ | ✔ |  |  | ✔ | ✔ |  |  |
| finance.collect | ✔ | ✔ | ✔ |  |  | ✔ | ✔ |  |  |
| finance.approve | ✔ | ✔ |  |  |  |  | ✔ |  |  |
| inventory.view | ✔ | ✔ |  | ✔ | ✔ |  |  | ✔ |  |
| inventory.manage | ✔ | ✔ |  |  |  |  |  | ✔ |  |
| lab.view | ✔ | ✔ |  | ✔ | ✔ |  |  |  | ✔ |
| lab.manage | ✔ | ✔ |  | ✔ |  |  |  |  | ✔ |
| reports.view | ✔ | ✔ |  |  |  |  | ✔ |  |  |
