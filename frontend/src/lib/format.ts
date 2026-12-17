/** Mirrors backend utils/phone.py for instant feedback; the server stays authoritative. */
export function normalizePhone(raw: string): string | null {
  const value = raw.trim();
  if (!/^\+?[\d\s()-]+$/.test(value)) return null;
  let digits = value.replace(/\D/g, "");
  if (!value.startsWith("+")) {
    if (digits.length === 9) digits = "998" + digits;
    else if (!(digits.length === 12 && digits.startsWith("998"))) return null;
  }
  if (digits.startsWith("998") && digits.length !== 12) return null;
  return digits.length >= 10 && digits.length <= 15 ? "+" + digits : null;
}

export function formatPhone(phone: string): string {
  const m = phone.match(/^\+998(\d{2})(\d{3})(\d{2})(\d{2})$/);
  return m ? `+998 ${m[1]} ${m[2]} ${m[3]} ${m[4]}` : phone;
}

/** dd.mm.yyyy. Date-only strings are split, never parsed, so timezones cannot shift the day. */
export function formatDate(value: string | null, timeZone = "Asia/Tashkent"): string {
  if (!value) return "—";
  if (/^\d{4}-\d{2}-\d{2}$/.test(value)) return value.split("-").reverse().join(".");
  return new Intl.DateTimeFormat("ru-RU", { timeZone }).format(new Date(value));
}
