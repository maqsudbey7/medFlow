# Zaxira nusxasi va tiklash
**Holat:** vazifa yozilgan, lekin maxfiy sozlamalar kiritilmaguncha **nusxa olinmaydi**.

## Yoqish
GitHub → repo → Settings → Secrets and variables → Actions:
`BACKUP_DATABASE_URL` (Render bazasining External URL) va `BACKUP_PASSPHRASE` (uzun parol, GitHub’dan tashqarida ham saqlang).
Repo yopiq bo‘lsin. Keyin Actions → backup → Run workflow bilan sinang.

## Tiklash
```
gpg --decrypt medflow.dump.gpg > medflow.dump
pg_restore --exit-on-error -d <bo‘sh baza URL> medflow.dump
```
Keyin `medflow_app` roli yarating (server birinchi ishga tushishda o‘zi qiladi).

## Sinov
Har CI ishida vaqtinchalik bazadan nusxa olinadi, shifrlanadi, tiklanadi va yozuvlar soni solishtiriladi.
Bu haqiqiy production nusxasining sinovi emas: har oy haqiqiy nusxani alohida bazaga tiklab ko‘ring.

## Maqsad (tasdiqlanmagan)
RPO 24 soat, RTO 4 soat. GitHub artifact 30 kun saqlanadi. Haqiqiy klinika uchun boshqa joyda ham nusxa kerak.
