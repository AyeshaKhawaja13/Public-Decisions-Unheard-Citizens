import { useEffect, useState } from "react";
import { api } from "./api.js";
import Markdown from "./Markdown.jsx";
import Passages from "./Passages.jsx";
import { ErrorNotice, Notice } from "./Notice.jsx";
import { useLocale } from "./i18n.jsx";

function useAiAction(run) {
  const [state, setState] = useState({ loading: false, result: null, error: null });
  const start = async () => {
    setState({ loading: true, result: null, error: null });
    try {
      setState({ loading: false, result: await run(), error: null });
    } catch (error) {
      setState({ loading: false, result: null, error });
    }
  };
  return [state, start];
}

export function SummaryPanel({ doc, consent, language }) {
  const { t } = useLocale();
  const [state, start] = useAiAction(() => api.summary(doc.source_id, { language, consent }));
  return (
    <section className="panel">
      <h3>{t("summary_heading")}</h3>
      <Notice kind="warning">{t("ai_disclaimer")}</Notice>
      <div>
        <button type="button" className="btn btn-primary" onClick={start} disabled={state.loading}>
          {state.loading ? t("processing") : t("generate_summary")}
        </button>
      </div>
      <ErrorNotice error={state.error} />
      {state.result ? <Markdown>{state.result.markdown}</Markdown> : !state.error && <Notice>{t("summary_setup")}</Notice>}
    </section>
  );
}

export function ImpactPanel({ doc, consent, language }) {
  const { t } = useLocale();
  const [state, start] = useAiAction(() => api.impact(doc.source_id, { language, consent }));
  return (
    <section className="panel">
      <h3>{t("impact_heading")}</h3>
      <Notice kind="warning">{t("impact_disclaimer")}</Notice>
      <div>
        <button type="button" className="btn btn-primary" onClick={start} disabled={state.loading}>
          {state.loading ? t("processing") : t("analyze_impact")}
        </button>
      </div>
      <ErrorNotice error={state.error} />
      {state.result && (
        <>
          <Markdown>{state.result.markdown}</Markdown>
          <Passages passages={state.result.passages} />
        </>
      )}
    </section>
  );
}

export function ParticipationPanel({ doc, consent, language }) {
  const { t } = useLocale();
  const [procedure, setProcedure] = useState(null);
  const [topic, setTopic] = useState("");
  const [checks, setChecks] = useState({});
  const [state, start] = useAiAction(() => api.feedback(doc.source_id, { language, consent, topic }));

  useEffect(() => {
    api.procedure(doc.source_id, language).then((r) => setProcedure(r.passages)).catch(() => setProcedure([]));
  }, [doc.source_id, language]);

  const questions = ["question_evidence", "question_communities", "question_costs", "question_process", "question_verify"];
  const checklist = ["check_authority", "check_source", "check_dates", "check_facts", "check_privacy"];

  return (
    <section className="panel">
      <h3>{t("participation_heading")}</h3>
      {procedure?.length ? (
        <Passages passages={procedure} heading={t("consultation_passages")} />
      ) : (
        procedure && <Notice>{t("no_procedure")}</Notice>
      )}

      <div className="field">
        <label htmlFor="topic-input">{t("participation_topic")}</label>
        <input
          id="topic-input"
          type="text"
          dir="auto"
          value={topic}
          placeholder={t("participation_topic_placeholder")}
          onChange={(e) => setTopic(e.target.value)}
        />
      </div>
      <div>
        <button type="button" className="btn btn-primary" onClick={start} disabled={state.loading}>
          {state.loading ? t("processing") : t("draft_feedback")}
        </button>
      </div>
      <ErrorNotice error={state.error} />
      {state.result && (
        <div className="draft">
          <h3>{t("draft_heading")}</h3>
          <Markdown>{state.result.markdown}</Markdown>
        </div>
      )}

      <div className="two-col">
        <div>
          <h3>{t("suggested_questions")}</h3>
          <ul className="plain-list">
            {questions.map((k) => <li key={k}>{t(k)}</li>)}
          </ul>
        </div>
        <div>
          <h3>{t("submission_checklist")}</h3>
          <ul className="checklist">
            {checklist.map((k) => (
              <li key={k}>
                <label>
                  <input type="checkbox" checked={!!checks[k]} onChange={(e) => setChecks({ ...checks, [k]: e.target.checked })} />
                  <span>{t(k)}</span>
                </label>
              </li>
            ))}
          </ul>
        </div>
      </div>
      <p className="strong-note">{t("no_submission")}</p>
    </section>
  );
}
