import { useEffect } from "react";
import { useAppSettings } from "../stores/settings";

export function useDocumentTheme() {
  const theme = useAppSettings((state) => state.theme);
  useEffect(() => {
    const preference = window.matchMedia("(prefers-color-scheme: dark)");
    const apply = () => {
      document.documentElement.dataset.theme =
        theme === "system" ? (preference.matches ? "dark" : "light") : theme;
    };
    apply();
    if (theme === "system") preference.addEventListener("change", apply);
    return () => {
      if (theme === "system") preference.removeEventListener("change", apply);
    };
  }, [theme]);
}
