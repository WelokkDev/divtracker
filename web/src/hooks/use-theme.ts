import { useSyncExternalStore } from "react";

export type ThemePreference = "light" | "dark" | "system";

// index.html reads the same key to apply the theme before first paint.
const STORAGE_KEY = "divtracker.theme";
const systemDark = window.matchMedia("(prefers-color-scheme: dark)");
const listeners = new Set<() => void>();

const stored = localStorage.getItem(STORAGE_KEY);
let preference: ThemePreference = stored === "light" || stored === "dark" ? stored : "system";

function isDark(): boolean {
  return preference === "dark" || (preference === "system" && systemDark.matches);
}

function applyTheme(): void {
  document.documentElement.classList.toggle("dark", isDark());
  for (const listener of listeners) {
    listener();
  }
}

/** Follow the OS setting while "system" is chosen. Call once at startup. */
export function syncTheme(): void {
  systemDark.addEventListener("change", applyTheme);
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

function setPreference(next: ThemePreference): void {
  preference = next;
  localStorage.setItem(STORAGE_KEY, next);
  applyTheme();
}

export function useTheme() {
  const current = useSyncExternalStore(subscribe, () => preference);
  const dark = useSyncExternalStore(subscribe, isDark);
  return { preference: current, dark, setPreference };
}
