import { LANGUAGES, useLocale } from "./i18n.jsx";

export default function Sidebar({
  open,
  language,
  onLanguage,
  conversations,
  selectedId,
  onSelect,
  doc,
  onNewChat,
  onOpenChat,
  onOpenConversation,
  onDeleteConversation,
  onClearDocument,
}) {
  const { t } = useLocale();
  const labelFor = (c) => `${c.title} — ${c.document_title} · ${String(c.updated_at).slice(0, 16).replace('T', ' ')}`;

  return (
    <aside className={`sidebar ${open ? "is-open" : ""}`} aria-label="Navigation">
      <div className="sidebar-inner">
        <button type="button" className="side-btn side-btn-primary" onClick={onNewChat}>
          <span aria-hidden="true">＋</span> {t("new_chat")}
        </button>

        <section className="side-section">
          <h3>{t("language_heading")}</h3>
          <label className="side-label" htmlFor="language-select">
            {t("language_select")}
          </label>
          <select
            id="language-select"
            className="side-select"
            value={language}
            onChange={(e) => onLanguage(e.target.value)}
          >
            {LANGUAGES.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </section>

        <button type="button" className="side-btn" onClick={onOpenChat}>
          <span aria-hidden="true">💬</span> {t("nav_chat")}
        </button>

        <section className="side-section">
          <h3>{t("history_heading")}</h3>
          {conversations.length ? (
            <>
              <label className="side-label" htmlFor="history-select">
                {t("history_select")}
              </label>
              <select
                id="history-select"
                className="side-select"
                value={selectedId || ""}
                onChange={(e) => onSelect(e.target.value)}
              >
                {conversations.map((c) => (
                  <option key={c.id} value={c.id}>
                    {labelFor(c)}
                  </option>
                ))}
              </select>
              <div className="side-row">
                <button type="button" className="side-btn" onClick={onOpenConversation}>
                  {t("open_conversation")}
                </button>
                <button
                  type="button"
                  className="side-btn side-btn-danger"
                  title={t("history_delete_confirm")}
                  onClick={onDeleteConversation}
                >
                  {t("delete_conversation")}
                </button>
              </div>
            </>
          ) : (
            <p className="side-text">{t("history_empty")}</p>
          )}
          <p className="side-text">{t("history_local_notice")}</p>
        </section>

        <hr className="side-divider" />

        <section className="side-section">
          <h3>{t("current_document")}</h3>
          {doc ? (
            <>
              <p className="side-text strong">{doc.title}</p>
              <p className="side-text">{doc.source_name}</p>
              {doc.metadata?.issuing_authority && <p className="side-text">{doc.metadata.issuing_authority}</p>}
              {doc.metadata?.publication_date && <p className="side-text">{doc.metadata.publication_date}</p>}
              {doc.metadata?.official_source_url && (
                <a className="side-link" href={doc.metadata.official_source_url} target="_blank" rel="noreferrer">
                  {t("official_source")}
                </a>
              )}
              <button type="button" className="side-btn" onClick={onClearDocument}>
                {t("clear_document")}
              </button>
            </>
          ) : (
            <p className="side-text">{t("no_document")}</p>
          )}
        </section>
      </div>
    </aside>
  );
}
