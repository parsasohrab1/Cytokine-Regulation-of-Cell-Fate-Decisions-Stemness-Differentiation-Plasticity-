"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useI18n } from "../lib/i18n";

const LINKS = [
  { href: "/", fa: "خانه", en: "Home" },
  { href: "/design", fa: "طراحی", en: "Design" },
  { href: "/registry", fa: "ثبت‌ها", en: "Registry" },
  { href: "/grn", fa: "شبکه", en: "GRN" },
  { href: "/benchmark", fa: "سنجش", en: "Benchmark" },
  { href: "/privacy", fa: "حریم", en: "Privacy" },
  { href: "/developers", fa: "API", en: "API" },
];

export function Frame({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { lang, setLang, t } = useI18n();
  return (
    <>
      <a className="skip" href="#content">
        {t("پرش به محتوا", "Skip to content")}
      </a>
      <header className="wrap topbar">
        <Link href="/" className="brand">
          <strong>FateMap AI</strong>
          <span>{t("ثبت پیش‌نگر سرنوشت سلولی", "Cell-fate assay pre-registration")}</span>
        </Link>
        <nav className="nav" aria-label={t("اصلی", "Primary")}>
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              aria-current={pathname === link.href ? "page" : undefined}
            >
              {t(link.fa, link.en)}
            </Link>
          ))}
          <button
            type="button"
            className="lang"
            aria-pressed={lang === "en"}
            onClick={() => setLang(lang === "fa" ? "en" : "fa")}
          >
            {lang === "fa" ? "English" : "فارسی"}
          </button>
        </nav>
      </header>
      <main id="content" className="wrap">
        {children}
      </main>
    </>
  );
}
