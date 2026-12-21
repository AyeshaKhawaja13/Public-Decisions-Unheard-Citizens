import { useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import Markdown from "./Markdown.jsx";
import Passages from "./Passages.jsx";
import { ErrorNotice, Notice } from "./Notice.jsx";
import { useLocale } from "./i18n.jsx";

export default function Chat({ doc, consent, language, onMessages, initialQuestion, onInitialConsumed, onActivity }) {
  const { t } = useLocale();
  const messages = doc.messages || [];
  const setMessages = onMessages;
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState(null);
  const endRef = useRef(null);
  const consumed = useRef(false);

  const send = async (question) => {
    const q = question.trim();
    if (!q || sending) return;
    setError(null);
    setText("");
    setSending(true);
    setMessages((m) => [...m, { role: "user", content: q, passages: [] }]);
    try {
      const reply = await api.sendMessage(doc.conversation_id, { question: q, language, consent });
      setMessages((m) => [...m, { role: "assistant", content: reply.answer, passages: reply.passages }]);
      if (reply.error_detail) setError({ errorKey: "ai_error", detail: reply.error_detail });
      onActivity?.();
    } catch (e) {
      setError(e);
    } finally {
      setSending(false);
    }
  };

  useEffect(() => {
    if (initialQuestion && !consumed.current) {
      consumed.current = true;
      onInitialConsumed?.();
      send(initialQuestion);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending]);

  const examples = [t("chat_example_1"), t("chat_example_2"), t("chat_example_3")];

  return (
    <section className="chat">
      <h3>{t("chat_heading")}</h3>
      <p className="caption">{t("chat_grounded")}</p>
      <p className="caption">{t("chat_citation_note")}</p>

      {!messages.length && (
        <div className="chat-welcome">
          <Notice>{t("chat_welcome")}</Notice>
          <p className="field-title">{t("suggested_questions")}</p>
          <div className="example-grid">
            {examples.map((example) => (
              <button key={example} type="button" className="btn btn-secondary example" onClick={() => send(example)}>
                {example}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="messages" aria-live="polite">
        {messages.map((m, i) => (
          <article key={i} className={`bubble bubble-${m.role}`}>
            <span className="avatar" aria-hidden="true">{m.role === "user" ? "🙂" : "🏛️"}</span>
            <div className="bubble-body">
              <Markdown>{m.content}</Markdown>
              <Passages passages={m.passages} />
            </div>
          </article>
        ))}
        {sending && (
          <article className="bubble bubble-assistant">
            <span className="avatar" aria-hidden="true">🏛️</span>
            <div className="bubble-body typing" aria-label={t("processing")}><i /><i /><i /></div>
          </article>
        )}
        <div ref={endRef} />
      </div>

      <ErrorNotice error={error} />

      <form
        className="chat-input"
        onSubmit={(e) => {
          e.preventDefault();
          send(text);
        }}
      >
        <textarea
          rows={1}
          dir="auto"
          value={text}
          placeholder={t("chat_placeholder")}
          aria-label={t("chat_placeholder")}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              send(text);
            }
          }}
        />
        <button type="submit" className="btn btn-primary" disabled={sending || !text.trim()} aria-label={t("send_message")}>
          ➤
        </button>
      </form>
    </section>
  );
}
