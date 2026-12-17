import { describe, expect, it } from "vitest";
import { PERMANENT, PRIMARY, sortSurfaces, surfaceLabel, surfaceRegions, toothKind } from "./teeth";

describe("FDI teeth", () => {
  it("has 32 permanent and 20 primary teeth without repeats", () => {
    for (const [set, count] of [[PERMANENT, 32], [PRIMARY, 20]] as const) {
      const all = [...set.upper, ...set.lower].flat();
      expect(all).toHaveLength(count);
      expect(new Set(all).size).toBe(count);
    }
  });
  it("classifies teeth, with no premolars in primary dentition", () => {
    expect([11, 13, 14, 16].map(toothKind)).toEqual(["incisor", "canine", "premolar", "molar"]);
    expect(toothKind(54)).toBe("molar");
  });
  it("keeps mesial towards the midline and buccal outward", () => {
    expect(surfaceRegions(16)).toMatchObject({ right: "M", left: "D", top: "V", bottom: "L" });
    expect(surfaceRegions(26)).toMatchObject({ left: "M", right: "D" });
    expect(surfaceRegions(36)).toMatchObject({ left: "M", top: "L", bottom: "V" });
    expect(surfaceRegions(46)).toMatchObject({ right: "M", bottom: "V" });
  });
  it("labels the incisal edge and orders surfaces as the server expects", () => {
    expect(surfaceLabel(11, "O")).toBe("I");
    expect(surfaceLabel(16, "O")).toBe("O");
    expect(sortSurfaces(["L", "M", "O", "M"])).toBe("MOL");
  });
});
