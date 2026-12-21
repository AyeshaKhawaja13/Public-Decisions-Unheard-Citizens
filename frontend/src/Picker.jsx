import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import { ErrorNotice, Notice } from "./Notice.jsx";
import { useLocale } from "./i18n.jsx";

const CATEGORIES = [
  { key: "pdf", label: "category_pdf", accept: ".pdf", hint: "pdf" },
  { key: "word", label: "category_word", accept: ".docx,.doc", hint: "docx_support_note" },
  { key: "image", label: "category_image", accept: ".png,.jpg,.jpeg,.webp", hint: "image_ocr_notice" },
];

export default function Picker({ language, busy, error, onSubmit }) {
  const { t } = useLocale();
  const [category, setCategory] = useState("pdf");
  const [samples, setSamples] = useState([]);
  const [sample, setSample] = useState("");
  const [file, setFile] = useState(null);
  const [query, setQuery] = useState("");
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef(null);

  useEffect(() => {
    api.samples().then(setSamples).catch(() => setSamples([]));
  }, []);

  const current = CATEGORIES.find((c) => c.key === category);
  const sampleInfo = samples.find((s) => s.filename === sample);

  const choose = (selected) => {
    setFile(selected || null);
    if (selected) setSample("");
  };
  const submit = (event) => {
    event.preventDefault();
    onSubmit({ file, sample: category === "pdf" && !file ? sample : "", query: query.trim() });
  };

  return (
    <form className="picker" onSubmit={submit}>
      <header className="page-head">
        <h2>{t("workspace_heading")}</h2>
        <p className="caption">{t("upload_warning")}</p>
      </header>

      <fieldset className="segmented">
        <legend>{t("document_category")}</legend>
        <div className="segmented-row">
          {CATEGORIES.map((c) => (
            <label key={c.key} className={category === c.key ? "is-selected" : ""}>
              <input
                type="radio"
                name="category"
                checked={category === c.key}
                onChange={() => {
                  setCategory(c.key);
                  setFile(null);
                  setSample("");
                }}
              />
              {t(c.label)}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="card">
        {category === "pdf" ? (
          <>
            <p className="caption">{t("upload_own_description")}</p>
            <p className="caption">{t("local_document_notice")}</p>
            {samples.length ? (
              <div className="field">
                <label htmlFor="sample-select">{t("sample_label")}</label>
                <select
                  id="sample-select"
                  value={sample}
                  onChange={(e) => {
                    setSample(e.target.value);
                    if (e.target.value) setFile(null);
                  }}
                >
                  <option value="" />
                  {samples.map((s) => (
                    <option key={s.filename} value={s.filename}>
                      {s.filename}
                    </option>
                  ))}
                </select>
                {sampleInfo && (
                  <dl className="meta">
                    <div><dt>{t("sample_title")}</dt><dd>{sampleInfo.title || sampleInfo.filename}</dd></div>
                    <div><dt>{t("issuing_authority")}</dt><dd>{sampleInfo.issuing_authority || "—"}</dd></div>
                    <div><dt>{t("official_source")}</dt><dd dir="ltr">{sampleInfo.official_source_url || "—"}</dd></div>
                    <div><dt>{t("publication_date")}</dt><dd>{sampleInfo.publication_date || "—"}</dd></div>
                  </dl>
                )}
              </div>
            ) : (
              <Notice>{t("no_samples")}</Notice>
            )}
          </>
        ) : (
          <p className="caption">{t(current.hint)}</p>
        )}

        <div className="field">
          <label htmlFor="file-input">{t("upload_label")}</label>
          <div
            className={`dropzone ${dragging ? "is-dragging" : ""}`}
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              choose(e.dataTransfer.files?.[0]);
            }}
          >
            <span className="dropzone-icon" aria-hidden="true">⬆</span>
            <div className="dropzone-text">
              <strong>{file ? file.name : t("upload_limit")}</strong>
            </div>
            <button type="button" className="btn btn-secondary" onClick={() => inputRef.current?.click()}>
              {t("choose_file")}
            </button>
            <input
              id="file-input"
              ref={inputRef}
              type="file"
              hidden
              accept={current.accept}
              onChange={(e) => choose(e.target.files?.[0])}
            />
          </div>
        </div>

        <div className="field">
          <label htmlFor="query-input">{t("query_input_label")}</label>
          <textarea
            id="query-input"
            rows={4}
            dir="auto"
            value={query}
            placeholder={t("document_query_placeholder")}
            onChange={(e) => setQuery(e.target.value)}
          />
        </div>

        <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
          {busy ? t("processing") : t("submit_understand")}
        </button>
      </div>
      <ErrorNotice error={error} />
    </form>
  );
}
