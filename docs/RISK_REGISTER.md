# MedFlow — Risk Register

L = likelihood, I = impact.

| ID | Risk | L | I | Mitigation |
|---|---|---|---|---|
| R1 | Cross-tenant leak | Low | High | four-layer isolation, mandatory tests |
| R2 | Legal requirement found late | Medium | High | legal review before Phase 6; host locally |
| R3 | Scope too large for resources | High | High | MVP cut, phase gates |
| R4 | Staff keep using paper | Medium | High | pilot clinic, speed targets, training, import |
| R5 | Odontogram does not match dentists' practice | Medium | High | dentist advisor, prototype first |
| R6 | Money or stock mismatch | Medium | High | ledgers, constraints, concurrency tests |
| R7 | Payment provider onboarding delay | Medium | Medium | cash and terminal first |
| R8 | Poor clinic internet | Medium | Medium | small bundles, retries, offline banner |
| R9 | Data loss | Low | High | WAL archiving, offsite copy, restore drills |
| R10 | Insider misuse | Medium | High | least privilege, read audit |
| R11 | Development without independent human review | Medium | High | code and security review, penetration test |
| R12 | Price not accepted by market | Medium | High | interview clinics early |
| R13 | Poor imported data | Medium | Medium | preview and duplicate report |
