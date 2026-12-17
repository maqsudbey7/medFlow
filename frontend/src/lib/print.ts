/** Prints a simple document. Built with textContent, so names are never parsed as HTML. */
export function printDocument(title: string, lines: string[], head: string[], rows: string[][], totals: [string, string][], note: string) {
  const el = <K extends keyof HTMLElementTagNameMap>(tag: K, text = "") => Object.assign(document.createElement(tag), { textContent: text });
  const area = el("div");
  area.className = "print-area";
  area.append(el("h1", title), ...lines.map((l) => el("p", l)));
  const table = el("table");
  const header = el("tr");
  header.append(...head.map((h) => el("th", h)));
  table.append(header, ...rows.map((cells) => { const tr = el("tr"); tr.append(...cells.map((c) => el("td", c))); return tr; }));
  area.append(table, ...totals.map(([label, value]) => el("p", `${label}: ${value}`)), el("small", note));
  document.body.append(area);
  window.addEventListener("afterprint", () => area.remove(), { once: true });
  window.print();
}
