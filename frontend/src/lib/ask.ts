/** A translated, styled replacement for window.prompt / window.confirm. */
export function ask(title: string, options: { initial?: string; input?: boolean; type?: string; ok: string; cancel: string }): Promise<string | null> {
  const { initial = "", input = true, type = "text", ok, cancel } = options;
  return new Promise((resolve) => {
    const dialog = document.createElement("dialog");
    dialog.className = "m-auto w-[min(28rem,95vw)] rounded-xl p-5 shadow-xl backdrop:bg-navy-900/50";
    const form = document.createElement("form");
    const label = document.createElement("label");
    label.className = "block text-sm font-medium";
    label.textContent = title; // textContent: patient or branch names are never parsed as HTML
    const field = document.createElement("input");
    field.className = "mt-2 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm";
    field.type = type;
    field.value = initial;
    if (input) label.append(field);
    const row = document.createElement("div");
    row.className = "mt-4 flex justify-end gap-2";
    const no = document.createElement("button");
    no.type = "button";
    no.className = "rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100";
    no.textContent = cancel;
    const yes = document.createElement("button");
    yes.className = "rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700";
    yes.textContent = ok;
    row.append(no, yes);
    form.append(label, row);
    dialog.append(form);
    let answer: string | null = null;
    form.onsubmit = (e) => { e.preventDefault(); answer = input ? field.value : ""; dialog.close(); };
    no.onclick = () => dialog.close();
    dialog.onclose = () => { dialog.remove(); resolve(answer); };
    document.body.append(dialog);
    dialog.showModal();
    (input ? field : yes).focus();
  });
}
