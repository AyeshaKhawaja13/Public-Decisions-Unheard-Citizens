import { useLocale } from "./i18n.jsx";

export default function Passages({ passages, heading }) {
  const { t } = useLocale();
  if (!passages?.length) return null;
  return (
    <div className="passages">
      <h3>{heading || t("supporting_passages")}</h3>
      {passages.map((p, i) => (
        <figure className="passage" key={i}>
          <figcaption>
            <span>
              <strong>{t("source")}:</strong> <bdi dir="ltr">{p.source}</bdi>
            </span>
            <span>
              <strong>{p.reference_label}:</strong> {p.reference_value}
            </span>
          </figcaption>
          <blockquote dir="auto">{p.text}</blockquote>
        </figure>
      ))}
    </div>
  );
}
