import { describe, expect, it } from "vitest";
import { formatDate, formatPhone, normalizePhone } from "./format";
import { messages } from "./i18n";

describe("phone", () => {
  it("accepts common Uzbek spellings", () => {
    for (const raw of ["90 123 45 67", "998901234567", "+998 (90) 123-45-67"])
      expect(normalizePhone(raw)).toBe("+998901234567");
  });
  it("rejects incomplete or non-numeric input", () => {
    for (const raw of ["12345", "+99890", "90123456a", ""]) expect(normalizePhone(raw)).toBeNull();
  });
  it("formats for display", () => expect(formatPhone("+998901234567")).toBe("+998 90 123 45 67"));
});

describe("dates", () => {
  it("keeps a birth date on the same day", () => expect(formatDate("1990-01-05")).toBe("05.01.1990"));
  it("uses the clinic timezone for timestamps", () =>
    expect(formatDate("2026-03-01T20:30:00Z")).toBe("02.03.2026"));
});

describe("translations", () => {
  it("have the same keys and no empty values", () => {
    expect(Object.keys(messages.ru).sort()).toEqual(Object.keys(messages.uz).sort());
    for (const lang of [messages.uz, messages.ru])
      for (const value of Object.values(lang)) expect(value).not.toBe("");
  });
});
