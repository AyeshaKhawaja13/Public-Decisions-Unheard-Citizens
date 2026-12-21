import { useRef } from "react";
import { LANGUAGES, useLocale } from "./i18n.jsx";

export default function Landing({ language, onLanguage, onStart }) {
  const { t, dir } = useLocale();
  const cardRef = useRef(null);

  // Mouse-driven 3D tilt (skipped for touch screens and reduced-motion users).
  const tilt = (event) => {
    const card = cardRef.current;
    if (!card || event.pointerType === "touch") return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const box = card.getBoundingClientRect();
    const x = (event.clientX - (box.left + box.width / 2)) / window.innerWidth;
    const y = (event.clientY - (box.top + box.height / 2)) / window.innerHeight;
    card.classList.add("is-tilting");
    card.style.transform = `rotateX(${(-y * 12).toFixed(2)}deg) rotateY(${(x * 16).toFixed(2)}deg)`;
  };
  const reset = () => {
    const card = cardRef.current;
    if (!card) return;
    card.classList.remove("is-tilting");
    card.style.transform = "";
  };

  return (
    <div className="landing">
      <section className="hero-scene" dir={dir} onPointerMove={tilt} onPointerLeave={reset}>
        <span className="orb orb-gold" aria-hidden="true" />
        <span className="orb orb-blue" aria-hidden="true" />
        <div className="hero-card" ref={cardRef}>
          <div className="hero-brand">
            🏛️ <strong>{t("hero_brand")}</strong>
          </div>
          <h1>{t("tagline")}</h1>
          <p className="hero-description">{t("hero_description")}</p>
          <div className="hero-actions">
            <button type="button" className="btn-3d btn-3d-navy" onClick={onStart}>
              {t("understand_decision")}
            </button>
          </div>
        </div>
      </section>

      <div className="landing-controls">
        <button type="button" className="btn btn-start" onClick={onStart}>
          {t("start_now")}
        </button>
        <p className="home-language-label" dir={dir}>
          {t("language_heading")}
        </p>
        <div className="lang-row" role="group" aria-label={t("language_heading")}>
          {LANGUAGES.map((option) => (
            <button
              key={option.value}
              type="button"
              className={`btn btn-glass ${language === option.value ? "is-selected" : ""}`}
              aria-pressed={language === option.value}
              onClick={() => onLanguage(option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
