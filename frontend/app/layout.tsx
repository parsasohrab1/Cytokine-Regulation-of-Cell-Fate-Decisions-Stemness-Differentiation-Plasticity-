import type { Metadata } from "next";
import { Frame } from "../components/Frame";
import { LanguageProvider } from "../lib/i18n";
import "./globals.css";

export const metadata: Metadata = {
  title: "FateMap AI",
  description: "ثبت پیش‌نگر آزمایش اغتشاش سیتوکینی و غربال in silico سرنوشت سلولی",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="fa" dir="rtl">
      <head>
        <link
          rel="stylesheet"
          href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,560;9..144,650&family=IBM+Plex+Mono:wght@450;560&family=Outfit:wght@400;560;650&family=Vazirmatn:wght@400;600&display=swap"
        />
      </head>
      <body>
        <LanguageProvider>
          <Frame>{children}</Frame>
        </LanguageProvider>
      </body>
    </html>
  );
}
