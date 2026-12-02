"use client";

import { FormEvent, useEffect, useState } from "react";
import { apiKey } from "../../lib/api";
import { useI18n } from "../../lib/i18n";

export default function DevelopersPage() {
  const { t } = useI18n();
  const [key, setKey] = useState("fmap_demo_dev");
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    setKey(apiKey());
  }, []);

  function onSave(event: FormEvent) {
    event.preventDefault();
    localStorage.setItem("fatemap-key", key.trim());
    setSaved(true);
  }

  const sample = `curl -s http://127.0.0.1:8088/predict \\
  -H "Content-Type: application/json" \\
  -H "X-API-Key: ${key || "fmap_demo_dev"}" \\
  -d "{\\"cell_type\\":\\"iPSC\\",\\"species\\":\\"human\\",\\"arms\\":[{\\"name\\":\\"BMP4\\",\\"primary\\":true,\\"readout_h\\":48,\\"cytokines\\":[{\\"symbol\\":\\"BMP4\\",\\"dose_ng_ml\\":50,\\"start_h\\":0,\\"duration_h\\":48}]}]}"`;

  return (
    <div className="stack">
      <header>
        <p className="kicker">SaaS · API</p>
        <h1>{t("دسترسی برنامه‌ای", "Programmatic access")}</h1>
        <p className="lede">
          {t(
            "کلید توسعه محلی fmap_demo_dev است. در استقرار واقعی این کلید را عوض کنید و داخل صفحه وب نگذارید.",
            "The local development key is fmap_demo_dev. Replace it in a real deployment and do not embed it in the web app."
          )}
        </p>
      </header>
      <form className="panel stack" onSubmit={onSave}>
        <label>
          {t("کلید این مرورگر", "Key for this browser")}
          <input value={key} onChange={(event) => setKey(event.target.value)} autoComplete="off" />
        </label>
        <button type="submit">{t("ذخیره کلید", "Save key")}</button>
        {saved && <p role="status">{t("ذخیره شد.", "Saved.")}</p>}
      </form>
      <pre className="panel mono" style={{ whiteSpace: "pre-wrap" }}>{sample}</pre>
      <ul>
        <li>GET /health · GET /catalog · GET /benchmark · GET /grn/{"{symbol}"}</li>
        <li>POST /predict · POST /assays · POST /assays/{"{id}"}/lock · POST /assays/{"{id}"}/provenance</li>
        <li>GET /privacy/export · POST /privacy/erase</li>
      </ul>
      <p>
        <a href="http://127.0.0.1:8088/docs">{t("مستند تعاملی OpenAPI", "Interactive OpenAPI docs")}</a>
      </p>
    </div>
  );
}
