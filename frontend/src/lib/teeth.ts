/** FDI numbering and surface geometry. Display conventions need a dentist's sign-off. */
export type Surface = "M" | "O" | "D" | "V" | "L";
export const SURFACES: Surface[] = ["M", "O", "D", "V", "L"];

// As seen facing the patient: the patient's right is on the screen's left.
export const PERMANENT = {
  upper: [[18, 17, 16, 15, 14, 13, 12, 11], [21, 22, 23, 24, 25, 26, 27, 28]],
  lower: [[48, 47, 46, 45, 44, 43, 42, 41], [31, 32, 33, 34, 35, 36, 37, 38]],
};
export const PRIMARY = {
  upper: [[55, 54, 53, 52, 51], [61, 62, 63, 64, 65]],
  lower: [[85, 84, 83, 82, 81], [71, 72, 73, 74, 75]],
};

export type ToothKind = "incisor" | "canine" | "premolar" | "molar";

export function toothKind(tooth: number): ToothKind {
  const quadrant = Math.floor(tooth / 10);
  const position = tooth % 10;
  if (position <= 2) return "incisor";
  if (position === 3) return "canine";
  // Primary dentition has no premolars: positions 4 and 5 are molars.
  if (quadrant >= 5) return "molar";
  return position <= 5 ? "premolar" : "molar";
}

export const isUpper = (tooth: number) => [1, 2, 5, 6].includes(Math.floor(tooth / 10));
const onScreenLeft = (tooth: number) => [1, 4, 5, 8].includes(Math.floor(tooth / 10));

/** Which surface each region of the top view stands for. Mesial always faces the midline,
 * buccal faces outward (top of the upper arch, bottom of the lower arch). */
export function surfaceRegions(tooth: number): Record<"top" | "right" | "bottom" | "left" | "center", Surface> {
  return {
    top: isUpper(tooth) ? "V" : "L",
    bottom: isUpper(tooth) ? "L" : "V",
    right: onScreenLeft(tooth) ? "M" : "D",
    left: onScreenLeft(tooth) ? "D" : "M",
    center: "O",
  };
}

/** Front teeth have an incisal edge rather than a chewing surface. */
export const surfaceLabel = (tooth: number, surface: Surface) =>
  surface === "O" && (toothKind(tooth) === "incisor" || toothKind(tooth) === "canine") ? "I" : surface;

export const sortSurfaces = (surfaces: Iterable<Surface>) => {
  const chosen = new Set(surfaces);
  return SURFACES.filter((s) => chosen.has(s)).join("");
};
