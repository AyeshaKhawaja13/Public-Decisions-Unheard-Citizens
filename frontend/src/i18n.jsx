import { createContext, useContext, useMemo } from "react";

const LocaleContext = createContext({ t: (key) => key, language: "English", dir: "ltr" });

export const LANGUAGES = [
  { value: "English", label: "English" },
  { value: "Urdu", label: "اردو" },
  { value: "Roman Urdu", label: "Roman Urdu" },
];

export function LocaleProvider({ translations, language, children }) {
  const value = useMemo(() => {
    const table = translations[language] || translations.English || {};
    const fallback = translations.English || {};
    return {
      language,
      dir: language === "Urdu" ? "rtl" : "ltr",
      t: (key) => table[key] ?? fallback[key] ?? key,
    };
  }, [translations, language]);
  return <LocaleContext.Provider value={value}>{children}</LocaleContext.Provider>;
}

export const useLocale = () => useContext(LocaleContext);
