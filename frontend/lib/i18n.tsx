"use client";

import { createContext, useContext, useEffect, useState } from "react";

type Lang = "fa" | "en";

type I18nValue = {
  lang: Lang;
  setLang: (lang: Lang) => void;
  t: (fa: string, en: string) => string;
};

const I18nContext = createContext<I18nValue>({
  lang: "fa",
  setLang: () => undefined,
  t: (fa) => fa,
});

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [lang, setLangState] = useState<Lang>("fa");

  useEffect(() => {
    const saved = localStorage.getItem("fatemap-lang");
    if (saved === "en" || saved === "fa") setLangState(saved);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "fa" ? "rtl" : "ltr";
    localStorage.setItem("fatemap-lang", lang);
  }, [lang]);

  const value: I18nValue = {
    lang,
    setLang: setLangState,
    t: (fa, en) => (lang === "fa" ? fa : en),
  };
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  return useContext(I18nContext);
}
