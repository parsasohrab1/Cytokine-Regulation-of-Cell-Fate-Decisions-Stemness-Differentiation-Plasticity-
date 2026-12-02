"use client";

import { FormEvent, useEffect, useState } from "react";
import { api, translateError } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

type Policy = {
  lawful_basis_fa: string;
  lawful_basis_en: string;
  minimisation_fa: string;
  minimisation_en: string;
  retention_fa: string;
  retention_en: string;
  rights: string[];
};

export default function PrivacyPage() {
  const { lang, t } = useI18n();
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [alias, setAlias] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    api<Policy>("/privacy").then(setPolicy).catch((reason: Error) => setError(reason.message));
  }, []);

  async function onExport() {
    setError("");
    try {
      const data = await api<unknown>("/privacy/export", {}, true);
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "fatemap-export.json";
      link.click();
      URL.revokeObjectURL(url);
      setMessage(t("پرونده خروجی ساخته شد.", "The export file is ready."));
    } catch (reason) {
      setError(translateError((reason as Error).message, lang));
    }
  }

  async function onErase(event: FormEvent) {
    event.preventDefault();
    setError("");
    try {
      const data = await api<{ erased_assays: number }>("/privacy/erase", {
        method: "POST",
        body: JSON.stringify({ confirm_alias: alias }),
      }, true);
      setMessage(t(`${data.erased_assays} پرونده بی‌نام شد.`, `${data.erased_assays} records were de-identified.`));
    } catch (reason) {
      setError(translateError((reason as Error).message, lang));
    }
  }

  return (
    <div className="stack">
      <header>
        <p className="kicker">GDPR</p>
        <h1>{t("حریم و کمینه‌سازی داده", "Privacy and data minimisation")}</h1>
      </header>
      {policy && (
        <section className="stack">
          <p>{t(policy.lawful_basis_fa, policy.lawful_basis_en)}</p>
          <p>{t(policy.minimisation_fa, policy.minimisation_en)}</p>
          <p>{t(policy.retention_fa, policy.retention_en)}</p>
          <ul>
            {policy.rights.map((right) => (
              <li key={right}>{right}</li>
            ))}
          </ul>
        </section>
      )}
      <div className="actions">
        <button type="button" onClick={onExport}>
          {t("دریافت نسخه داده‌های من", "Download my data")}
        </button>
      </div>
      <form className="panel stack" onSubmit={onErase}>
        <h2>{t("حذف شناسه", "Erase identity")}</h2>
        <p>
          {t(
            "هش علمی قفل‌شده می‌ماند. نام مستعار، مؤسسه و ایمیل پاک می‌شوند.",
            "The locked scientific hash stays. Alias, institution, and email are removed."
          )}
        </p>
        <label>
          {t("نام مستعار را برای تأیید بنویسید", "Type the alias to confirm")}
          <input value={alias} onChange={(event) => setAlias(event.target.value)} required minLength={3} />
        </label>
        <button type="submit" className="secondary">
          {t("بی‌نام‌سازی", "De-identify")}
        </button>
      </form>
      {message && <p className="ok" role="status">{message}</p>}
      {error && <p className="alert" role="alert">{error}</p>}
    </div>
  );
}
