import { useState } from "react";
import { useLocale } from "./i18n.jsx";

export function Notice({ kind = "info", children }) {
  return (
    <div className={`notice notice-${kind}`} role={kind === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

// Shows a translated API error plus optional technical details.
export function ErrorNotice({ error }) {
  const { t } = useLocale();
  const [open, setOpen] = useState(false);
  if (!error) return null;
  const message = error.errorKey === "backend_offline" ? t("backend_offline") : t(error.errorKey);
  const warn = ["consent_required", "topic_required"].includes(error.errorKey);
  return (
    <div>
      <Notice kind={warn ? "warning" : "error"}>{message}</Notice>
      {error.detail ? (
        <div className="details">
          <button type="button" className="link-button" onClick={() => setOpen(!open)}>
            {t("technical_details")}
          </button>
          {open && <pre>{error.detail}</pre>}
        </div>
      ) : null}
    </div>
  );
}
