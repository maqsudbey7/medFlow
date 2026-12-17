# MedFlow — Design System

## Colour tokens

| Token | Value | Use |
|---|---|---|
| primary-900 | #0B2447 | sidebar, headings |
| primary-600 | #1D4ED8 | primary buttons, links |
| primary-50 | #EFF4FF | selection |
| bg | #F6F8FB | page |
| surface | #FFFFFF | cards, tables |
| border | #E2E8F0 | dividers |
| text | #0F172A | body |
| text-muted | #475569 | secondary |
| success | #15803D | paid, completed |
| warning | #B45309 | waiting, low stock |
| danger | #B91C1C | errors, allergies |

Text colours meet 4.5:1 on white. Colour is never the only signal. Tokens are CSS variables so a dark theme can follow.

## Type, space, shape
Inter (Latin and Cyrillic), tabular numerals for money. Sizes 12/14/16/20/24/30; body 14 desktop, 16 mobile. 4 px spacing scale. Radius 8 px controls, 12 px cards. Motion 150–200 ms, honouring reduced motion.

## Components
Accessible headless primitives (Radix) with Tailwind: Button, Input, PhoneInput, MoneyInput, Select, Combobox, DatePicker, DataGrid, Card, Modal, Drawer, Tooltip, Tabs, Badge, Dropdown, Pagination, Toast, ConfirmDialog, EmptyState, Skeleton, ErrorState, Chart (Recharts), Calendar, FileUpload, ToothChart.

Each defines hover, focus-visible, disabled, loading and invalid states, has a test and takes text as translation keys.

## Formats
Date `17.12.2026`, 24-hour time, money `1 250 000 soʻm` / `1 250 000 сум`, phone `+998 90 123 45 67`. Uzbek uses ʻ (U+02BB) in oʻ and gʻ; search treats apostrophe variants as equal.
