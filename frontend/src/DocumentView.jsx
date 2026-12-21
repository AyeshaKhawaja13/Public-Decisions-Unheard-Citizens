import { useState } from "react";
import Chat from "./Chat.jsx";
import { ImpactPanel, ParticipationPanel, SummaryPanel } from "./Panels.jsx";
import { Notice } from "./Notice.jsx";
import { useLocale } from "./i18n.jsx";

const TABS = [
  ["summary", "tab_summary"],
  ["impact", "tab_impact"],
  ["chat", "tab_chat"],
  ["participation", "tab_participation"],
];

export function ConsentBox({ consent, onChange }) {
  const { t } = useLocale();
  return (
    <>
      <Notice>{t("privacy_notice")}</Notice>
      <label className="checkbox">
        <input type="checkbox" checked={consent} onChange={(e) => onChange(e.target.checked)} />
        <span>{t("consent")}</span>
      </label>
    </>
  );
}

// Overview + tabbed tools for the active document (the old "workspace" view).
export function Workspace({ doc, language, consent, onConsent, tab, onTab, chatProps }) {
  const { t } = useLocale();
  const [showText, setShowText] = useState(false);
  const pages = doc.page_count ?? null;

  return (
    <div className="stack">
      <header className="page-head">
        <p className="caption">{t("ready")}: {doc.source_name}</p>
        <h2>{t("overview_heading")}</h2>
      </header>

      <div className="metrics">
        <div className="metric"><span>{t("sample_title")}</span><strong>{doc.title}</strong></div>
        <div className="metric">
          <span>{pages !== null ? t("pages") : t("references")}</span>
          <strong>{pages !== null ? pages : doc.reference_count}</strong>
        </div>
        <div className="metric"><span>{t("characters")}</span><strong>{doc.character_count.toLocaleString()}</strong></div>
      </div>

      {doc.source_kind === "upload" && (
        <p className="caption"><strong>{t("upload_filename")}:</strong> {doc.source_name}</p>
      )}

      <div className="expander">
        <button type="button" aria-expanded={showText} onClick={() => setShowText(!showText)}>
          <span>{showText ? "▾" : "▸"}</span> {t("view_extracted")}
        </button>
        {showText && <textarea readOnly dir="auto" rows={10} aria-label={t("document_text")} value={doc.text_preview} />}
      </div>

      <ConsentBox consent={consent} onChange={onConsent} />

      <div role="tablist" aria-label={t("workspace_navigation")} className="tabs">
        {TABS.map(([key, label]) => (
          <button key={key} role="tab" aria-selected={tab === key} className={tab === key ? "is-active" : ""} onClick={() => onTab(key)}>
            {t(label)}
          </button>
        ))}
      </div>

      {tab === "summary" && <SummaryPanel doc={doc} consent={consent} language={language} />}
      {tab === "impact" && <ImpactPanel doc={doc} consent={consent} language={language} />}
      {tab === "chat" && <Chat key={doc.conversation_id} doc={doc} consent={consent} language={language} {...chatProps} />}
      {tab === "participation" && <ParticipationPanel doc={doc} consent={consent} language={language} />}
    </div>
  );
}
