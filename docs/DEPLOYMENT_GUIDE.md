# Joylashtirish: Render (backend + baza) va Netlify (sayt)

**Sinov uchun.** Haqiqiy bemor ma’lumotini kiritmang: Render bepul bazasi 30 kundan keyin o‘chadi va zaxira
nusxasi yo‘q; bepul server 15 daqiqa harakatsizlikdan keyin uxlaydi (birinchi so‘rov ~1 daqiqa).
Server O‘zbekistondan tashqarida, ma’lumotni mahalliy saqlash talabini yurist bilan tekshiring.

## Eng oson yo‘l (test uchun, faqat Render)
1. https://render.com/deploy?repo=https://github.com/maqsudbey7/medFlow sahifasini oching.
2. GitHub orqali kiring.
3. Klinika nomi, email va vaqtinchalik parol (kamida 10 belgi) kiriting, **Apply** ni bosing.
4. Tayyor bo‘lgach Render bergan `https://....onrender.com` manzilini oching. Netlify shart emas.

# Alternativa: sayt Netlify'da
## 1. Render
1. https://render.com da hisob oching, GitHub hisobini ulang.
2. **New → Blueprint**, shu repozitoriyni tanlang (`render.yaml` o‘qiladi).
3. So‘ralganda kiriting: klinika nomi, egasining emaili va vaqtinchalik parol (kamida 10 belgi).
4. Tayyor bo‘lgach `https://<xizmat-nomi>.onrender.com/api/v1/health` → `{"status":"ok"}`.

Baza foydalanuvchisi rol yarata olmasa, ishga tushish ataylab to‘xtaydi (izolyatsiyasiz ishlamaydi).
Bu qadam Render’da hali sinalmagan.

## 2. Netlify
1. https://app.netlify.com → **Add new site → Import from Git**, repozitoriyni tanlang (`netlify.toml` o‘qiladi).
2. Environment variables: `MEDFLOW_API_URL` = Render manzili (`https://...onrender.com`).
3. Deploy. Kirgach vaqtinchalik parolni almashtirasiz.

## Haqiqiy foydalanishdan oldin shart
Pullik baza va avtomatik shifrlangan backup + tiklash sinovi, MFA, monitoring, xavfsizlik ko‘rigi,
Render manzilini to‘g‘ridan-to‘g‘ri ochiqligini hisobga olib IP limitini qayta ko‘rish.
