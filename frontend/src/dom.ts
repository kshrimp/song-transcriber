/** Small DOM helpers shared by the screens. */

export function $<T extends HTMLElement = HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`missing #${id}`);
  return el as T;
}

const SCREENS = ["upload-screen", "processing-screen", "score-screen"] as const;
export type Screen = (typeof SCREENS)[number];

export function showScreen(screen: Screen): void {
  for (const id of SCREENS) $(id).hidden = id !== screen;
}

export function showError(el: HTMLElement, message: string | null): void {
  el.textContent = message ?? "";
  el.hidden = !message;
}

export function formatTime(seconds: number): string {
  if (!Number.isFinite(seconds)) return "0:00";
  const s = Math.floor(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

/** Fill a segmented control with one button per option; returns the buttons. */
export function segmented(
  container: HTMLElement,
  options: { id: string; label: string }[],
  selected: string,
  onSelect: (id: string) => void,
  disabled: { ids: Set<string>; reason: string } = { ids: new Set(), reason: "" },
): HTMLButtonElement[] {
  container.replaceChildren();
  const buttons = options.map(({ id, label }) => {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.dataset.id = id;
    if (disabled.ids.has(id)) {
      button.disabled = true;
      button.title = disabled.reason;
    }
    button.addEventListener("click", () => {
      setPressed(buttons, id);
      onSelect(id);
    });
    container.appendChild(button);
    return button;
  });
  setPressed(buttons, selected);
  return buttons;
}

export function setPressed(buttons: HTMLButtonElement[], id: string): void {
  for (const b of buttons) b.setAttribute("aria-pressed", String(b.dataset.id === id));
}
