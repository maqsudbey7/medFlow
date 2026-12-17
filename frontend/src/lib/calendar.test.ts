import { describe, expect, it } from "vitest";
import { addDays, todayIn, toMinutes, toTime, weekday, weekStart } from "./calendar";

describe("calendar dates", () => {
  it("crosses month and year boundaries", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });
  it("starts weeks on Monday", () => {
    expect(weekday("2026-12-17")).toBe(3); // Thursday
    expect(weekStart("2026-12-20")).toBe("2026-12-14"); // Sunday belongs to the previous Monday
  });
  it("takes today from the clinic timezone", () =>
    expect(todayIn("Asia/Tashkent", new Date("2026-12-17T20:00:00Z"))).toBe("2026-12-18"));
  it("converts times", () => expect(toTime(toMinutes("09:05"))).toBe("09:05"));
});
