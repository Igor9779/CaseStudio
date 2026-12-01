import { create } from "zustand";

export type Theme = "light" | "dark" | "system";
export const settingsKey = "case-studio.web.settings";

export function isTheme(value: unknown): value is Theme {
  return value === "light" || value === "dark" || value === "system";
}

export function readTheme(storage: Pick<Storage, "getItem">): Theme {
  try {
    const value: unknown = JSON.parse(storage.getItem(settingsKey) ?? "null");
    if (
      value &&
      typeof value === "object" &&
      "version" in value &&
      value.version === 1 &&
      "theme" in value &&
      isTheme(value.theme)
    ) {
      return value.theme;
    }
  } catch {
    return "system";
  }
  return "system";
}

function initialTheme(): Theme {
  try {
    return readTheme(window.localStorage);
  } catch {
    return "system";
  }
}

export const useAppSettings = create<{ theme: Theme; setTheme: (theme: Theme) => void }>((set) => ({
  theme: initialTheme(),
  setTheme(theme) {
    set({ theme });
    try {
      window.localStorage.setItem(settingsKey, JSON.stringify({ version: 1, theme }));
    } catch {
      // The in-memory preference also works when browser storage is unavailable.
    }
  },
}));
