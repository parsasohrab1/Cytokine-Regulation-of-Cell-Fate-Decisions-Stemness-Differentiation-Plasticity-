"use client";

import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Report = {
  n: number;
  hits: number;
  accuracy: number;
  passes_acceptance: boolean;
  interpretation_fa: string;
  interpretation_en: string;
  cases: { id: string; expected: string; predicted: string; probability: number; match: boolean }[];
};
type Kpi = {
  prospective: { n: number; mean_concordance: number | null; meets_kpi: boolean | null; note_fa: string; note_en: string };
};

export default function BenchmarkPage() {
  const { t } = useI18n();
  const [report, setReport] = useState<Report | null>(null);
  const [kpi, setKpi] = useState<Kpi | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<Report>("/benchmark").then(setReport).catch((reason: Error) => setError(reason.message));
    api<Kpi>("/kpi").then(setKpi).catch(() => setKpi(null));
  }, []);

  return (
    <div className="stack">
      <header>
        <p className="kicker">{t("شاخص", "KPI")}</p>
        <h1>{t("سنجش پیشین و سنجش آینده‌نگر", "Prior acceptance and prospective score")}</h1>
      </header>
      {error && <p className="alert" role="alert">{error}</p>}
      {report && (
        <>
          <p className="lede">{t(report.interpretation_fa, report.interpretation_en)}</p>
          <p>
            {report.hits}/{report.n} · {Math.round(report.accuracy * 100)}% ·{" "}
            {report.passes_acceptance ? t("از آستانه پذیرش ۷۰٪ عبور کرد", "Clears the 70% acceptance threshold") : t("زیر آستانه پذیرش ۷۰٪", "Below the 70% acceptance threshold")}
          </p>
          <table>
            <thead>
              <tr>
                <th>{t("مورد", "Case")}</th>
                <th>{t("انتظار", "Expected")}</th>
                <th>{t("مدل", "Model")}</th>
                <th>{t("احتمال", "Probability")}</th>
              </tr>
            </thead>
            <tbody>
              {report.cases.map((row) => (
                <tr key={row.id}>
                  <td>{row.id}</td>
                  <td>{row.expected}</td>
                  <td>
                    {row.predicted} {row.match ? "· ok" : "· miss"}
                  </td>
                  <td>{Math.round(row.probability * 100)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      {kpi && <p>{t(kpi.prospective.note_fa, kpi.prospective.note_en)}</p>}
      {kpi && (
        <p>
          {t("پیامدهای غیرنمونه", "Non-example outcomes")}: {kpi.prospective.n}
          {kpi.prospective.mean_concordance !== null
            ? ` · ${Math.round(kpi.prospective.mean_concordance * 100)}%`
            : ""}
        </p>
      )}
    </div>
  );
}
