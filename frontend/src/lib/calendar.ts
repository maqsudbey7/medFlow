/** Date maths on "YYYY-MM-DD" strings in UTC, so the browser timezone can never shift a day. */
const toUtc = (day: string) => new Date(`${day}T00:00:00Z`);

export function addDays(day: string, amount: number): string {
  const date = toUtc(day);
  date.setUTCDate(date.getUTCDate() + amount);
  return date.toISOString().slice(0, 10);
}

/** 0 = Monday, matching the API. */
export const weekday = (day: string) => (toUtc(day).getUTCDay() + 6) % 7;

export const weekStart = (day: string) => addDays(day, -weekday(day));

export function todayIn(timeZone: string, now = new Date()): string {
  return new Intl.DateTimeFormat("en-CA", { timeZone, year: "numeric", month: "2-digit", day: "2-digit" }).format(now);
}

export const toMinutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));

export const toTime = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
