"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "../lib/api";
import { useI18n } from "../lib/i18n";

type Health = { services: Record<string, string>; model: string };
type Assay = {
  id: string;
  title: string;
  status: string;
  example: boolean;
  cell_type: string;
  species: string;
  fit: number | null;
  top_fate: string | null;
  investigator_alias: string;
};

export default function HomePage() {
  const { t } = useI18n();
  const [health, setHealth] = useState<Health | null>(null);
  const [count, setCount] = useState<number | null>(null);
  const [accuracy, setAccuracy] = useState<number | null>(null);

  useEffect(() => {
    api<Health>("/health").then(setHealth).catch(() => setHealth(null));
    api<{ assays: Assay[] }>("/assays").then((data) => setCount(data.assays.length)).catch(() => setCount(null));
    api<{ accuracy: number }>("/benchmark").then((data) => setAccuracy(data.accuracy)).catch(() => setAccuracy(null));
  }, []);

  return (
    <div className="stack">
      <section className="hero">
        <div>
          <p className="kicker">SI-2 · Stemness · Differentiation · Plasticity</p>
          <h1>{t("سرنوشت سلول را پیش از آزمایش گران ثبت کنید.", "Register cell fate before the expensive experiment.")}</h1>
          <p className="lede">
            {t(
              "FateMap AI آزمایش اغتشاش سیتوکینی را طراحی می‌کند، با یک پیشین GRN سرنوشت را غربال می‌کند، و پروتکل را مثل پیش‌ثبت کارآزمایی — پیش از دیدن داده — قفل می‌کند.",
              "FateMap AI designs a cytokine perturbation, screens fate with a GRN prior, and locks the protocol the way a trial is pre-registered — before anyone sees the data."
            )}
          </p>
          <div className="actions">
            <Link className="button" href="/design">
              {t("شروع طراحی", "Start a design")}
            </Link>
            <Link className="button secondary" href="/registry">
              {t("دفتر ثبت", "Open the registry")}
            </Link>
          </div>
        </div>
        <aside className="panel">
          <p className="kicker">{t("وضعیت سرویس", "Service status")}</p>
          {health ? (
            <ul>
              <li>GRN: {health.services.neo4j}</li>
              <li>Vector: {health.services.weaviate}</li>
              <li>Cache: {health.services.redis}</li>
              <li>LLM: {health.services.llm}</li>
              <li className="mono">{health.model}</li>
            </ul>
          ) : (
            <p>{t("API در دسترس نیست. uvicorn را روی درگاه ۸۰۸۸ روشن کنید.", "The API is not reachable. Start uvicorn on port 8088.")}</p>
          )}
        </aside>
      </section>

      <section className="grid-3">
        <article className="panel stat">
          <b>{accuracy === null ? "—" : `${Math.round(accuracy * 100)}%`}</b>
          <span>{t("بازیابی پروتکل‌های شاخص در پیشین GRN", "Canonical protocols recovered by the GRN prior")}</span>
        </article>
        <article className="panel stat">
          <b>{count === null ? "—" : count}</b>
          <span>{t("پرونده قابل مشاهده در دفتر ثبت", "Records visible in the registry")}</span>
        </article>
        <article className="panel stat">
          <b>≥70%</b>
          <span>{t("آستانه شاخص آینده‌نگر، پس از اتصال پیامد واقعی", "Prospective KPI threshold, after real outcomes are linked")}</span>
        </article>
      </section>

      <section className="modules">
        <h2>{t("پنج ماژول", "Five modules")}</h2>
        {[
          ["01", t("طراح اغتشاش", "Perturbation designer"), t("سیتوکین، دوز، زمان، و ESC / iPSC / MSC.", "Cytokine, dose, timing, and ESC / iPSC / MSC.")],
          ["02", t("پیش‌بینی سرنوشت", "Fate predictor"), t("شبکه تنظیمی به‌علاوه روایت محدودشده به همان اعداد.", "Regulatory prior plus a narrative bound to those numbers.")],
          ["03", t("ثبت پیش‌نگر", "Pre-registration"), t("شناسه FMAP، نسخه، و هش قفل‌شده پیش از اجرا.", "FMAP id, version, and a hash locked before the run.")],
          ["04", t("امتیاز SI-2", "SI-2 fit"), t("پوشش بن‌سلولی، تمایز، پلاستیسیته، و سخت‌گیری طراحی.", "Coverage of stemness, differentiation, plasticity, and design rigor.")],
          ["05", t("زنجیره داده", "Provenance"), t("پس از اجرا، سهم سرنوشت مشاهده‌شده به همان نسخه قفل‌شده وصل می‌شود.", "After the run, observed fate shares attach to that locked version.")],
        ].map(([num, title, body]) => (
          <article className="module" key={num}>
            <span className="num">{num}</span>
            <div>
              <h3>{title}</h3>
              <p>{body}</p>
            </div>
          </article>
        ))}
      </section>
      <p className="note">
        {t(
          "بدون Docker، پایگاه SQLite و گراف داخل حافظه کار می‌کند. Neo4j و Weaviate و Redis با docker compose وصل می‌شوند.",
          "Without Docker the app uses SQLite and an in-memory graph. Neo4j, Weaviate, and Redis attach through docker compose."
        )}
      </p>
    </div>
  );
}
