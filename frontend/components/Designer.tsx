"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { api, translateError } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Dose = { symbol: string; dose_ng_ml: number; start_h: number; duration_h: number };
type Arm = { name: string; primary: boolean; readout_h: number; cytokines: Dose[] };
type Cytokine = {
  symbol: string;
  name_en: string;
  name_fa: string;
  typical: number;
  min: number;
  max: number;
  notes_en: string;
  notes_fa: string;
};
type Template = {
  id: string;
  name_en: string;
  name_fa: string;
  cell_type: string;
  species: string;
  modality: string;
  title_en: string;
  title_fa: string;
  hypothesis_en: string;
  hypothesis_fa: string;
  endpoint_en: string;
  endpoint_fa: string;
  analysis_en: string;
  analysis_fa: string;
  control_en: string;
  control_fa: string;
  arms: Arm[];
};
type Fate = { id: string; label_en: string; label_fa: string; probability: number; program_score: number };
type ArmResult = {
  name: string;
  primary: boolean;
  readout_h: number;
  top_fate: string;
  top_probability: number;
  fates: Fate[];
  scores: { stemness: number; differentiation: number; plasticity: number };
  tfs: { symbol: string; level: number; delta: number }[];
  drivers: { symbol: string; contribution: number; targets: string[] }[];
};
type Prediction = {
  top_fate: string;
  confidence: number;
  narrative: { fa: string; en: string; source: string };
  disclaimer_fa: string;
  disclaimer_en: string;
  arms: ArmResult[];
};
type Fit = {
  total: number;
  band: string;
  axes: { stemness: number; differentiation: number; plasticity: number; rigor: number };
  gaps: { fa: string; en: string }[];
};

const emptyDose = (symbol = "BMP4"): Dose => ({
  symbol,
  dose_ng_ml: 10,
  start_h: 0,
  duration_h: 48,
});

export function Designer() {
  const { lang, t } = useI18n();
  const [cytokines, setCytokines] = useState<Cytokine[]>([]);
  const [templates, setTemplates] = useState<Template[]>([]);
  const [templateId, setTemplateId] = useState("hipsc-bmp4");
  const [title, setTitle] = useState("");
  const [cellType, setCellType] = useState("iPSC");
  const [species, setSpecies] = useState("human");
  const [modality, setModality] = useState("scRNA-seq");
  const [hypothesis, setHypothesis] = useState("");
  const [endpoint, setEndpoint] = useState("");
  const [analysis, setAnalysis] = useState("");
  const [control, setControl] = useState("");
  const [arms, setArms] = useState<Arm[]>([]);
  const [alias, setAlias] = useState("lab.local");
  const [institution, setInstitution] = useState("");
  const [email, setEmail] = useState("");
  const [consent, setConsent] = useState(false);
  const [prediction, setPrediction] = useState<Prediction | null>(null);
  const [fit, setFit] = useState<Fit | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [citation, setCitation] = useState("");
  const [assayId, setAssayId] = useState("");

  function applyTemplate(template: Template, language: "fa" | "en") {
    setTemplateId(template.id);
    setCellType(template.cell_type);
    setSpecies(template.species);
    setModality(template.modality);
    setTitle(language === "fa" ? template.title_fa : template.title_en);
    setHypothesis(language === "fa" ? template.hypothesis_fa : template.hypothesis_en);
    setEndpoint(language === "fa" ? template.endpoint_fa : template.endpoint_en);
    setAnalysis(language === "fa" ? template.analysis_fa : template.analysis_en);
    setControl(language === "fa" ? template.control_fa : template.control_en);
    setArms(template.arms.map((arm) => ({ ...arm, cytokines: arm.cytokines.map((dose) => ({ ...dose })) })));
  }

  useEffect(() => {
    api<{ cytokines: Cytokine[]; templates: Template[] }>("/catalog")
      .then((data) => {
        setCytokines(data.cytokines);
        setTemplates(data.templates);
        const first = data.templates.find((item) => item.id === "hipsc-bmp4") || data.templates[0];
        if (first) applyTemplate(first, lang);
      })
      .catch((reason: Error) => setError(reason.message));
    // The first catalog load chooses the language that is current at mount.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function protocol() {
    return {
      title,
      cell_type: cellType,
      species,
      modality,
      hypothesis,
      primary_endpoint: endpoint,
      analysis_plan: analysis,
      control_description: control,
      arms,
    };
  }

  async function onPredict(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setCitation("");
    try {
      const data = await api<{ prediction: Prediction; fit: Fit }>(
        "/predict",
        { method: "POST", body: JSON.stringify(protocol()) },
        true
      );
      setPrediction(data.prediction);
      setFit(data.fit);
    } catch (reason) {
      setError(translateError((reason as Error).message, lang));
    } finally {
      setBusy(false);
    }
  }

  async function onRegister(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api<{ id: string }>(
        "/assays",
        {
          method: "POST",
          body: JSON.stringify({
            ...protocol(),
            investigator_alias: alias,
            institution,
            email: email || null,
            consent,
          }),
        },
        true
      );
      const locked = await api<{ id: string; citation: { text: string } | null }>(
        `/assays/${created.id}/lock`,
        { method: "POST" },
        true
      );
      setAssayId(locked.id);
      setCitation(locked.citation?.text || "");
    } catch (reason) {
      setError(translateError((reason as Error).message, lang));
    } finally {
      setBusy(false);
    }
  }

  function updateArm(index: number, patch: Partial<Arm>) {
    setArms((current) => current.map((arm, i) => (i === index ? { ...arm, ...patch } : arm)));
  }

  function updateDose(armIndex: number, doseIndex: number, patch: Partial<Dose>) {
    setArms((current) =>
      current.map((arm, i) =>
        i === armIndex
          ? {
              ...arm,
              cytokines: arm.cytokines.map((dose, j) => (j === doseIndex ? { ...dose, ...patch } : dose)),
            }
          : arm
      )
    );
  }

  const primaryArm = arms.find((arm) => arm.primary) || arms[arms.length - 1];
  const selected = cytokines.find((item) => item.symbol === primaryArm?.cytokines[0]?.symbol);

  return (
    <div className="stack">
      <header>
        <p className="kicker">{t("ماژول ۱ و ۲", "Modules 1 and 2")}</p>
        <h1>{t("طراح اغتشاش و پیش‌بینی سرنوشت", "Perturbation designer and fate screen")}</h1>
        <p className="lede">
          {t(
            "سیتوکین، دوز و زمان را بچینید. مدل GRN پیش از آزمایش تک‌سلولی یک غربال سرنوشت می‌دهد.",
            "Set cytokine, dose, and timing. The GRN prior screens fate before the single-cell run."
          )}
        </p>
      </header>

      <div className="chips" role="group" aria-label={t("الگوهای آزمایش", "Assay templates")}>
        {templates.map((template) => (
          <button
            key={template.id}
            type="button"
            className="chip"
            aria-pressed={template.id === templateId}
            onClick={() => applyTemplate(template, lang)}
          >
            {t(template.name_fa, template.name_en)}
          </button>
        ))}
      </div>

      <form className="stack" onSubmit={onPredict}>
        <div className="grid-2">
          <label>
            {t("عنوان", "Title")}
            <input value={title} onChange={(event) => setTitle(event.target.value)} required />
          </label>
          <label>
            {t("مدالیته", "Modality")}
            <select value={modality} onChange={(event) => setModality(event.target.value)}>
              <option value="scRNA-seq">scRNA-seq</option>
              <option value="bulk RNA-seq">bulk RNA-seq</option>
              <option value="flow">flow</option>
              <option value="unspecified">{t("نامشخص", "Unspecified")}</option>
            </select>
          </label>
          <label>
            {t("نوع سلول", "Cell type")}
            <select value={cellType} onChange={(event) => setCellType(event.target.value)}>
              <option value="ESC">ESC</option>
              <option value="iPSC">iPSC</option>
              <option value="MSC">MSC</option>
            </select>
          </label>
          <label>
            {t("گونه", "Species")}
            <select value={species} onChange={(event) => setSpecies(event.target.value)}>
              <option value="human">{t("انسان", "Human")}</option>
              <option value="mouse">{t("موش", "Mouse")}</option>
            </select>
          </label>
        </div>

        {arms.map((arm, armIndex) => (
          <fieldset key={`${arm.name}-${armIndex}`}>
            <legend>
              {t("بازو", "Arm")} {armIndex + 1}
            </legend>
            <div className="grid-3">
              <label>
                {t("نام بازو", "Arm name")}
                <input value={arm.name} onChange={(event) => updateArm(armIndex, { name: event.target.value })} required />
              </label>
              <label>
                {t("زمان خوانش (ساعت)", "Readout (hours)")}
                <input
                  type="number"
                  min={1}
                  step={1}
                  value={arm.readout_h}
                  onChange={(event) => updateArm(armIndex, { readout_h: Number(event.target.value) })}
                  required
                />
              </label>
              <label className="check">
                <input
                  type="checkbox"
                  checked={arm.primary}
                  onChange={(event) => updateArm(armIndex, { primary: event.target.checked })}
                />
                {t("بازوی اصلی", "Primary arm")}
              </label>
            </div>
            {arm.cytokines.map((dose, doseIndex) => (
              <div className="row" key={`${dose.symbol}-${doseIndex}`}>
                <label>
                  {t("سیتوکین", "Cytokine")}
                  <select
                    value={dose.symbol}
                    onChange={(event) => updateDose(armIndex, doseIndex, { symbol: event.target.value })}
                  >
                    {cytokines.map((item) => (
                      <option key={item.symbol} value={item.symbol}>
                        {item.symbol} — {t(item.name_fa, item.name_en)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("دوز ng/mL", "Dose ng/mL")}
                  <input
                    type="number"
                    min={0}
                    step="0.1"
                    value={dose.dose_ng_ml}
                    onChange={(event) => updateDose(armIndex, doseIndex, { dose_ng_ml: Number(event.target.value) })}
                  />
                </label>
                <label>
                  {t("شروع", "Start")}
                  <input
                    type="number"
                    min={0}
                    step={1}
                    value={dose.start_h}
                    onChange={(event) => updateDose(armIndex, doseIndex, { start_h: Number(event.target.value) })}
                  />
                </label>
                <label>
                  {t("مدت", "Duration")}
                  <input
                  type="number"
                  min={0.1}
                  step="any"
                  value={dose.duration_h}
                    onChange={(event) => updateDose(armIndex, doseIndex, { duration_h: Number(event.target.value) })}
                  />
                </label>
                <button
                  type="button"
                  className="secondary"
                  onClick={() =>
                    updateArm(armIndex, { cytokines: arm.cytokines.filter((_, j) => j !== doseIndex) })
                  }
                >
                  {t("حذف", "Remove")}
                </button>
              </div>
            ))}
            <button
              type="button"
              className="secondary"
              onClick={() => updateArm(armIndex, { cytokines: [...arm.cytokines, emptyDose()] })}
            >
              {t("افزودن سیتوکین", "Add cytokine")}
            </button>
          </fieldset>
        ))}
        {arms.length < 3 && (
          <button
            type="button"
            className="secondary"
            onClick={() =>
              setArms((current) => [
                ...current,
                { name: t("بازوی تازه", "New arm"), primary: false, readout_h: 48, cytokines: [emptyDose("FGF2")] },
              ])
            }
          >
            {t("افزودن بازو", "Add arm")}
          </button>
        )}

        <label>
          {t("فرضیه", "Hypothesis")}
          <textarea value={hypothesis} onChange={(event) => setHypothesis(event.target.value)} required />
        </label>
        <label>
          {t("پیامد اصلی", "Primary endpoint")}
          <input value={endpoint} onChange={(event) => setEndpoint(event.target.value)} required />
        </label>
        <label>
          {t("برنامه تحلیل", "Analysis plan")}
          <textarea value={analysis} onChange={(event) => setAnalysis(event.target.value)} />
        </label>
        <label>
          {t("شرح کنترل", "Control description")}
          <textarea value={control} onChange={(event) => setControl(event.target.value)} />
        </label>
        {selected && <p className="muted">{t(selected.notes_fa, selected.notes_en)}</p>}
        <button type="submit" disabled={busy}>
          {busy ? t("در حال محاسبه", "Running") : t("پیش‌بینی in silico", "Run in silico screen")}
        </button>
      </form>

      {error && (
        <p className="alert" role="alert">
          {error}
        </p>
      )}

      {prediction && fit && (
        <section className="stack" aria-live="polite">
          <h2>{t("نتیجه غربال", "Screen")}</h2>
          <p>{prediction.narrative[lang]}</p>
          <p className="muted">
            {t("منبع روایت", "Narrative source")}: {prediction.narrative.source}.{" "}
            {t(prediction.disclaimer_fa, prediction.disclaimer_en)}
          </p>
          {prediction.arms.map((arm) => (
            <article key={arm.name} className="panel">
              <h3>
                {arm.name} {arm.primary ? t("(اصلی)", "(primary)") : ""}
              </h3>
              <div className="bars">
                {arm.fates.map((fate) => (
                  <div className="bar-row" key={fate.id}>
                    <span>{t(fate.label_fa, fate.label_en)}</span>
                    <span className="track">
                      <span style={{ width: `${Math.max(2, fate.probability * 100)}%` }} />
                    </span>
                    <span>{Math.round(fate.probability * 100)}%</span>
                  </div>
                ))}
              </div>
              <p>
                {t("بن‌سلولی", "Stemness")} {Math.round(arm.scores.stemness * 100)}% ·{" "}
                {t("تمایز", "Differentiation")} {Math.round(arm.scores.differentiation * 100)}% ·{" "}
                {t("پلاستیسیته", "Plasticity")} {Math.round(arm.scores.plasticity * 100)}%
              </p>
              <p className="mono">
                {arm.tfs.slice(0, 6).map((tf) => `${tf.symbol} ${tf.delta >= 0 ? "+" : ""}${tf.delta.toFixed(2)}`).join(" · ")}
              </p>
            </article>
          ))}
          <article className="panel">
            <h3>
              {t("امتیاز انطباق SI-2", "SI-2 fit")} {fit.total}/100 · {fit.band}
            </h3>
            <p>
              {t("بن‌سلولی", "Stemness")} {fit.axes.stemness}/25 · {t("تمایز", "Differentiation")}{" "}
              {fit.axes.differentiation}/25 · {t("پلاستیسیته", "Plasticity")} {fit.axes.plasticity}/25 ·{" "}
              {t("سخت‌گیری طراحی", "Design rigor")} {fit.axes.rigor}/25
            </p>
            {fit.gaps.length > 0 && (
              <ul>
                {fit.gaps.map((gap) => (
                  <li key={gap.en}>{t(gap.fa, gap.en)}</li>
                ))}
              </ul>
            )}
          </article>
        </section>
      )}

      <form className="panel stack" onSubmit={onRegister}>
        <h2>{t("ماژول ۳ — ثبت پیش‌نگر", "Module 3 — pre-registration")}</h2>
        <p>
          {t(
            "قفل، هش پروتکل را می‌سازد. بعد از قفل، نتیجه آزمایش این متن را عوض نمی‌کند.",
            "Locking writes the protocol hash. Later results do not rewrite that text."
          )}
        </p>
        <div className="grid-2">
          <label>
            {t("نام مستعار پژوهشگر", "Investigator alias")}
            <input value={alias} onChange={(event) => setAlias(event.target.value)} minLength={3} required />
          </label>
          <label>
            {t("مؤسسه", "Institution")}
            <input value={institution} onChange={(event) => setInstitution(event.target.value)} />
          </label>
          <label>
            {t("ایمیل (اختیاری)", "Email (optional)")}
            <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="email" />
          </label>
        </div>
        <label className="check">
          <input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} required />
          {t(
            "رضایت می‌دهم نام مستعار و پروتکل علمی ذخیره شود. داده شناسایی‌پذیر اهداکننده بارگذاری نمی‌کنم.",
            "I consent to store my alias and the scientific protocol. I will not upload identifiable donor data."
          )}
        </label>
        <button type="submit" disabled={busy}>
          {t("قفل و ثبت", "Lock and register")}
        </button>
      </form>

      {citation && (
        <section className="ok" aria-live="polite">
          <h2>{assayId}</h2>
          <textarea readOnly value={citation} aria-label={t("استناد", "Citation")} />
          <p>
            <Link href={`/registry/${assayId}`}>{t("پرونده ثبت و زنجیره داده", "Open the record and provenance")}</Link>
          </p>
        </section>
      )}
    </div>
  );
}
