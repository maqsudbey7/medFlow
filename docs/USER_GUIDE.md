# Foydalanuvchi qo‘llanmasi

## Boshlash (egasi, bir marta)
1. **Xizmatlar** → xizmat va narxlarni kiriting.
2. **Xodimlar** → har bir xodimga rol va vaqtinchalik parol bering.
3. **Jadval sozlamalari** → shifokorni qo‘shing, ish vaqtini kiriting, xonalarni yozing.
4. **Ombor** → materiallar va minimal qoldiqni kiriting.

## Registrator
- **Bemorlar → Yangi bemor**. O‘xshash bemor bo‘lsa, tizim ogohlantiradi.
- **Kalendar** → bo‘sh joyni bosing → bemorni qidiring → Saqlash. Kelganda qabulni bosib «Keldi».
- **Eslatmalar** → ertangi bemorlarga qo‘ng‘iroq qiling.

## Shifokor
- Bemor → **Tish kartasi**: tishni bosing, holatini yozing.
- **Davolash rejasi**: xizmatlarni tanlang → «Bemor rozi bo‘ldi» → ish tugagach «Bajarildi».

## Kassir
- Kun boshida **Kassa → Smenani ochish** (naqd pul uchun shart).
- Bemor → **Hisob-kitob**: bajarilgan ishni belgilab «Hisob yozish» → «To‘lov qabul qilish».
- Kun oxirida kassani sanab «Smenani yopish».

## Egasi
**Hisobotlar** (CSV yuklab olish), **Audit jurnali**, **Rollar va ruxsatlar**.
Xato yozuv o‘chirilmaydi: «bekor qilish», «qaytarish» yoki «xato deb belgilash» ishlatiladi.

## Demo hisoblar (faqat sinov uchun)
`MEDFLOW_DEMO=true` bo‘lsa, alohida "Demo Stomatologiya" klinikasi yaratiladi; parol login bilan bir xil:
`admin`, `egasi`, `registrator`, `stomatolog`, `yordamchi`, `kassir`, `buxgalter`, `ombor`, `laborant`.
Manzilni bilgan har kim kira oladi: haqiqiy ma’lumot kiritmang. Haqiqiy foydalanishdan oldin o‘chiring
(o‘zgaruvchini olib tashlang va demo hisoblarni bazada faolsizlantiring).
