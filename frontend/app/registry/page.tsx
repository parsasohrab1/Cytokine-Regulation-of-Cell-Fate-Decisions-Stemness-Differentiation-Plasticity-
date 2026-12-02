"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Row = {
  id: string;
  title: string;
  status: string;
  example: boolean;
  cell_type: string;
  species: string;
  fit: number | null;
  top_fate: string | null;
  investigator_alias: string;
  version: number;
  state: string;
};

export default function RegistryPage() {
  const { t } = useI18n();
  const [rows, setRows] = useState<Row[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<{ assays: Row[] }>("/assays", {}, true)
      .then((data) => setRows(data.assays))
      .catch((reason: Error) => setError(reason.message));
  }, []);

  return (
    <div className="stack">
      <header>
        <p className="kicker">{t("ماژول ۳", "Module 3")}</p>
        <h1>{t("دفتر ثبت پیش‌نگر", "Pre-registration ledger")}</h1>
        <p className="lede">
          {t(
            "پرونده‌های قفل‌شده برای همه خواندنی‌اند. پیش‌نویس فقط برای کلید ثبت‌کننده دیده می‌شود.",
            "Locked records are public. Drafts stay visible only to the registering key."
          )}
        </p>
      </header>
      {error && <p className="alert" role="alert">{error}</p>}
      {rows && rows.length === 0 && <p>{t("هنوز پرونده‌ای نیست.", "No records yet.")}</p>}
      {rows && rows.length > 0 && (
        <table>
          <thead>
            <tr>
              <th>{t("شناسه", "ID")}</th>
              <th>{t("عنوان", "Title")}</th>
              <th>{t("وضعیت", "Status")}</th>
              <th>{t("سرنوشت", "Fate")}</th>
              <th>SI-2</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.id}>
                <td>
                  <Link href={`/registry/${row.id}`}>{row.id}</Link>
                  {row.example ? ` · ${t("نمونه", "example")}` : ""}
                </td>
                <td>
                  {row.title}
                  <div className="muted">
                    {row.cell_type} · {row.species} · {row.investigator_alias}
                  </div>
                </td>
                <td>
                  {row.status} · v{row.version} {row.state}
                </td>
                <td>{row.top_fate || "—"}</td>
                <td>{row.fit ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
