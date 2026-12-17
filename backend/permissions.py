"""Single source of truth for permissions and default role templates.

Only permissions for features that exist are listed. Templates are copied into each
clinic on creation; clinics may then change them (except the owner role).
"""

PERMISSIONS = [
    "dashboard.view",
    "patients.view",
    "patients.create",
    "patients.edit",
    "patients.archive",
    "medical.view",
    "medical.edit",
    "branches.view",
    "branches.manage",
    "users.view",
    "users.manage",
    "roles.manage",
    "audit.view",
    "appointments.view",
    "appointments.manage",
    "schedule.manage",
    "services.view",
    "services.manage",
    "finance.view",
    "finance.collect",
    "finance.approve",
    "inventory.view",
    "inventory.manage",
    "inventory.consume",
    "lab.view",
    "lab.manage",
    "reports.view",
]

_STAFF = ["dashboard.view", "branches.view"]
_FRONT_DESK = [*_STAFF, "patients.view", "patients.create", "patients.edit",
               "appointments.view", "appointments.manage"]

ROLE_TEMPLATES: dict[str, tuple[str, str, list[str]]] = {
    "owner": ("Klinika egasi", "Владелец клиники", list(PERMISSIONS)),
    "admin": ("Administrator", "Администратор", [p for p in PERMISSIONS if p != "roles.manage"]),
    "receptionist": ("Registrator", "Регистратор", _FRONT_DESK),
    "dentist": ("Stomatolog", "Стоматолог", [*_FRONT_DESK, "medical.view", "medical.edit"]),
    "assistant": ("Stomatolog yordamchisi", "Ассистент", [*_STAFF, "patients.view", "medical.view", "appointments.view"]),
    "cashier": ("Kassir", "Кассир", [*_STAFF, "patients.view", "appointments.view"]),
    "accountant": ("Buxgalter", "Бухгалтер", [*_STAFF, "patients.view"]),
    "inventory_manager": ("Ombor mudiri", "Заведующий складом", _STAFF),
    "lab_employee": ("Laboratoriya xodimi", "Сотрудник лаборатории", _STAFF),
}

# Grants added by the operations modules (mirrors migration 0003).
_EXTRA = {
    "receptionist": ["services.view", "finance.view", "finance.collect"],
    "dentist": ["services.view", "inventory.view", "inventory.consume", "lab.view", "lab.manage"],
    "assistant": ["services.view", "inventory.view", "inventory.consume", "lab.view"],
    "cashier": ["services.view", "finance.view", "finance.collect"],
    "accountant": ["services.view", "finance.view", "finance.collect", "finance.approve",
                   "reports.view"],
    "inventory_manager": ["inventory.view", "inventory.manage", "inventory.consume"],
    "lab_employee": ["lab.view", "lab.manage"],
}
for _code, _extra in _EXTRA.items():
    _uz, _ru, _base = ROLE_TEMPLATES[_code]
    ROLE_TEMPLATES[_code] = (_uz, _ru, [*_base, *_extra])
ROLE_TEMPLATES["admin"] = (*ROLE_TEMPLATES["admin"][:2],
                           [p for p in PERMISSIONS if p != "roles.manage"])
