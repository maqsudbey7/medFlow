# MedFlow — Compliance Checklist

**Not legal advice.** Nothing here is confirmed compliance. A lawyer qualified in Uzbekistan must review every item before real patient data is processed.

## Preliminary web search (17.12.2026, secondary sources)
- The Law "On Personal Data" was amended by Law ZRU-1125, reported in force from 27.03.2026, narrowing mandatory in-country storage to categories including biometric and genetic data and telecom users' data ([Bond Stone](https://bondstonelaw.com/data-localisation-in-uzbekistan/), [Dentons](https://www.dentons.com/en/insights/articles/2026/march/31/uzbekistan-dismantles-strict-data-localization-regime)).
- Sources differ on whether some medical test results count as genetic data ([Settle Advisory](https://settleadvisory.com/news-en/localization-of-personal-data-in-uzbekistan-transition-to-a-more-flexible-regulatory-model/)).
- Cross-border transfer has conditions, an adequacy list and 24-hour breach reporting ([Kun.uz](https://kun.uz/en/news/2026/08/04/uzbekistan-approves-49-countries-for-simplified-personal-data-transfers)).
- The official text on Lex.uz was **not** checked. **Planning assumption:** host production data in Uzbekistan anyway.

## Checklist (all open)
- [ ] Legal basis and consent wording, including minors
- [ ] Location of database, files, backups, logs
- [ ] Cross-border transfer via Telegram, SMS, email, monitoring
- [ ] Database registration obligations
- [ ] Processor agreement between MedFlow and clinics
- [ ] Medical confidentiality and access rights
- [ ] Legal status and content of electronic dental records
- [ ] Retention periods: medical, accounting, audit
- [ ] Electronic signature requirements for consent
- [ ] Fiscal receipt / online cash register duties
- [ ] Electronic prescription requirements
- [ ] Government health system integration duties
- [ ] Data subject requests and breach notification
- [ ] Marketing message rules and SMS sender registration

## Integration verification status

| Integration | Status |
|---|---|
| Click | Public docs describe Prepare and Complete requests with an MD5 signature ([docs.click.uz](https://docs.click.uz/en/?p=15)). No sandbox test, no merchant account. |
| Payme | Official documentation not verified; the callback authentication method must be confirmed before design is final. |
| Telegram Bot API | Verify in Phase 14. A bot can only message users who started it. |
| SMS, email | Provider not chosen. |
| Government health systems | No capability assumed. |
