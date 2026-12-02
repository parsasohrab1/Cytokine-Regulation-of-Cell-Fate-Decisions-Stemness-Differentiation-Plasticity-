"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Catalog = { cytokines: { symbol: string; name_fa: string; name_en: string }[] };
type Graph = {
  backend: string;
  cytokine: { symbol: string; name_fa: string; name_en: string; notes_fa: string; notes_en: string };
  regulations: { symbol: string; sign: number; weight: number; fates: string[] }[];
};

export default function GrnPage() {
  const { t } = useI18n();
  const [symbols, setSymbols] = useState<Catalog["cytokines"]>([]);
  const [symbol, setSymbol] = useState("BMP4");
  const [graph, setGraph] = useState<Graph | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Catalog>("/catalog").then((data) => setSymbols(data.cytokines)).catch((reason: Error) => setError(reason.message));
  }, []);

  useEffect(() => {
    api<Graph>(`/grn/${symbol}`).then(setGraph).catch((reason: Error) => setError(reason.message));
  }, [symbol]);

  const fates = graph ? Array.from(new Set(graph.regulations.flatMap((row) => row.fates))) : [];

  return (
    <div className="stack">
      <header>
        <p className="kicker">Neo4j · GRN</p>
        <h1>{t("همسایگی تنظیمی سیتوکین", "Cytokine regulatory neighborhood")}</h1>
        <p className="lede">
          {t(
            "اگر Neo4j روشن باشد همین یال‌ها از آنجا خوانده می‌شوند. در غیر این صورت پیشین داخل حافظه پاسخ می‌دهد.",
            "When Neo4j is up, these edges are read from it. Otherwise the in-memory prior answers."
          )}
        </p>
      </header>
      <label>
        {t("سیتوکین", "Cytokine")}
        <select value={symbol} onChange={(event) => setSymbol(event.target.value)}>
          {symbols.map((item) => (
            <option key={item.symbol} value={item.symbol}>
              {item.symbol} — {t(item.name_fa, item.name_en)}
            </option>
          ))}
        </select>
      </label>
      {error && <p className="alert" role="alert">{error}</p>}
      {graph && (
        <>
          <p>
            {t(graph.cytokine.notes_fa, graph.cytokine.notes_en)} · backend: {graph.backend}
          </p>
          <svg viewBox={`0 0 760 ${Math.max(graph.regulations.length, fates.length, 1) * 42 + 30}`} role="img" aria-label={t("نمودار یال‌های تنظیمی", "Regulatory edge diagram")} width="100%">
            <text x="20" y="22" fill="#1c1915">{graph.cytokine.symbol}</text>
            {graph.regulations.map((row, index) => {
              const y = 48 + index * 42;
              return (
                <g key={row.symbol}>
                  <line x1="90" y1="18" x2="250" y2={y} stroke={row.sign > 0 ? "#0c5c56" : "#8a4320"} strokeWidth="1.4" />
                  <text x="260" y={y + 4} fill="#1c1915">
                    {row.sign > 0 ? "+" : "−"} {row.symbol} ({row.weight.toFixed(2)})
                  </text>
                </g>
              );
            })}
            {fates.map((fate, index) => (
              <text key={fate} x="520" y={48 + index * 42} fill="#3f3a34">
                {fate}
              </text>
            ))}
          </svg>
          <table>
            <thead>
              <tr>
                <th>{t("عامل", "Factor")}</th>
                <th>{t("جهت", "Sign")}</th>
                <th>{t("وزن", "Weight")}</th>
                <th>{t("سرنوشت‌ها", "Fates")}</th>
              </tr>
            </thead>
            <tbody>
              {graph.regulations.map((row) => (
                <tr key={row.symbol}>
                  <td>{row.symbol}</td>
                  <td>{row.sign > 0 ? t("فعال‌سازی", "activation") : t("سرکوب", "repression")}</td>
                  <td>{row.weight.toFixed(2)}</td>
                  <td>{row.fates.join(", ") || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}
