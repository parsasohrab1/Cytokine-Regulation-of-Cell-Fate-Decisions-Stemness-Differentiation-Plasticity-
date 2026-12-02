"use client";

import { FormEvent, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { api, translateError } from "../../../lib/api";
import { useI18n } from "../../../lib/i18n";

type Version = {
  version: number;
  state: string;
  payload: { title?: string; hypothesis?: string; arms?: { name: string; primary: boolean }[] };
  content_hash: string | null;
  citation: { text: string } | null;
  prediction: { top_fate: string; confidence: number; narrative: { fa: string; en: string } } | null;
  fit: { total: number; band: string } | null;
};
type AssayRecord = {
  id: string;
  status: string;
  example: boolean;
  investigator_alias: string;
  institution: string;
  citation: { text: string } | null;
  versions: Version[];
  provenance: {
    id: number;
    version: number;
    arm_name: string;
    dataset_ref: string;
    result: { concordance: number; top_match: boolean; predicted_top: string; observed_top: string };
  }[];
};

export default function AssayPage() {
  const params = useParams<{ id: string }>();
  const { lang, t } = useI18n();
  const [record, setRecord] = useState<AssayRecord | null>(null);
  const [error, setError] = useState("");
  const [note, setNote] = useState("");
  const [version, setVersion] = useState(1);
  const [arm, setArm] = useState("");
  const [dataset, setDataset] = useState("");
  const [shares, setShares] = useState("trophoblast 0.62\npluripotency 0.2\nother 0.18");

  function load() {
    api<AssayRecord>(`/assays/${params.id}`, {}, true)
      .then((data) => {
        setRecord(data);
        const locked = [...data.versions].reverse().find((item) => item.state === "locked");
        if (locked) {
          setVersion(locked.version);
          const primary = locked.payload.arms?.find((item) => item.primary) || locked.payload.arms?.[0];
          if (primary) setArm(primary.name);
        }
      })
      .catch((reason: Error) => setError(translateError(reason.message, lang)));
  }

  useEffect(() => {
    load();
    // load is stable enough for this page; id is the dependency that matters.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  async function onProvenance(event: FormEvent) {
    event.preventDefault();
    setError("");
    setNote("");
    const proportions: Record<string, number> = {};
    shares.split("\n").forEach((line) => {
      const [name, raw] = line.trim().split(/\s+/);
      if (name && raw && !Number.isNaN(Number(raw))) proportions[name] = Number(raw);
    });
    try {
      await api(
        `/assays/${params.id}/provenance`,
        {
          method: "POST",
          body: JSON.stringify({
            version,
            arm_name: arm,
            proportions,
            dataset_ref: dataset,
            note: "",
          }),
        },
        true
      );
      setNote(t("پیامد به نسخه قفل‌شده وصل شد.", "The outcome is linked to the locked version."));
      load();
    } catch (reason) {
      setError(translateError((reason as Error).message, lang));
    }
  }

  if (!record && !error) return <p>{t("در حال خواندن پرونده", "Loading the record")}</p>;

  return (
    <div className="stack">
      {error && <p className="alert" role="alert">{error}</p>}
      {record && (
        <>
          <header>
            <p className="kicker">{record.example ? t("نمونه آموزشی", "Worked example") : t("پرونده", "Record")}</p>
            <h1>{record.id}</h1>
            <p>
              {record.status} · {record.investigator_alias}
              {record.institution ? ` · ${record.institution}` : ""}
            </p>
          </header>
          {record.citation && (
            <section className="panel">
              <h2>{t("استناد", "Citation")}</h2>
              <textarea readOnly value={record.citation.text} aria-label={t("متن استناد", "Citation text")} />
            </section>
          )}
          {record.versions.map((item) => (
            <article key={item.version} className="panel">
              <h2>
                v{item.version} · {item.state}
                {item.fit ? ` · SI-2 ${item.fit.total} (${item.fit.band})` : ""}
              </h2>
              <p>{item.payload.hypothesis}</p>
              {item.content_hash && <p className="hash">sha256:{item.content_hash}</p>}
              {item.prediction && (
                <p>
                  {t("سرنوشت مدل", "Modeled fate")}: {item.prediction.top_fate} ·{" "}
                  {t("اطمینان پیشین", "Prior confidence")} {Math.round(item.prediction.confidence * 100)}%
                </p>
              )}
              {item.prediction && <p>{item.prediction.narrative[lang]}</p>}
            </article>
          ))}

          <section className="panel stack">
            <h2>{t("ماژول ۵ — اتصال داده واقعی", "Module 5 — link the real outcome")}</h2>
            <p className="muted">
              {t(
                "فقط سهم تجمعی سرنوشت‌ها. ماتریس خام تک‌سلولی یا شناسه اهداکننده نفرستید.",
                "Aggregate fate shares only. Do not send a raw count matrix or a donor identifier."
              )}
            </p>
            <form className="stack" onSubmit={onProvenance}>
              <div className="grid-3">
                <label>
                  {t("نسخه", "Version")}
                  <input type="number" min={1} value={version} onChange={(event) => setVersion(Number(event.target.value))} />
                </label>
                <label>
                  {t("نام بازو", "Arm name")}
                  <input value={arm} onChange={(event) => setArm(event.target.value)} required />
                </label>
                <label>
                  {t("شناسه مجموعه داده", "Dataset reference")}
                  <input value={dataset} onChange={(event) => setDataset(event.target.value)} required minLength={3} />
                </label>
              </div>
              <label>
                {t("سهم‌ها، هر خط یک نام و یک عدد", "Shares, one name and number per line")}
                <textarea value={shares} onChange={(event) => setShares(event.target.value)} />
              </label>
              <button type="submit">{t("اتصال پیامد", "Link outcome")}</button>
            </form>
            {note && <p className="ok">{note}</p>}
            {record.provenance.length > 0 && (
              <table>
                <thead>
                  <tr>
                    <th>{t("داده", "Data")}</th>
                    <th>{t("بازو", "Arm")}</th>
                    <th>{t("همخوانی", "Concordance")}</th>
                    <th>{t("برچسب", "Label")}</th>
                  </tr>
                </thead>
                <tbody>
                  {record.provenance.map((item) => (
                    <tr key={item.id}>
                      <td>{item.dataset_ref}</td>
                      <td>
                        v{item.version} · {item.arm_name}
                      </td>
                      <td>{Math.round(item.result.concordance * 100)}%</td>
                      <td>
                        {item.result.predicted_top} / {item.result.observed_top}{" "}
                        {item.result.top_match ? t("هم‌خوان", "match") : t("ناهم‌خوان", "mismatch")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
        </>
      )}
    </div>
  );
}
