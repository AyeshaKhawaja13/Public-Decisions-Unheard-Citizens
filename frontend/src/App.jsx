import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import Chat from "./Chat.jsx";
import { ConsentBox, Workspace } from "./DocumentView.jsx";
import Landing from "./Landing.jsx";
import { LocaleProvider, useLocale } from "./i18n.jsx";
import { ErrorNotice, Notice } from "./Notice.jsx";
import Picker from "./Picker.jsx";
import Sidebar from "./Sidebar.jsx";

const COURT_CANDIDATES = ["/court_bg.jpg", "/court_bg.jpeg", "/court_bg.png", "/court_bg.webp", "/court_bg.svg"];

// Uses the first court image that exists in frontend/public (your own photo wins over the bundled one).
function useCourtBackground() {
  useEffect(() => {
    let cancelled = false;
    (async () => {
      for (const url of COURT_CANDIDATES) {
        const ok = await new Promise((resolve) => {
          const img = new Image();
          img.onload = () => resolve(true);
          img.onerror = () => resolve(false);
          img.src = url;
        });
        if (ok && !cancelled) {
          document.documentElement.style.setProperty("--court-url", `url("${url}")`);
          return;
        }
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);
}

function Shell({ language, setLanguage }) {
  const { t, dir } = useLocale();
  const [view, setView] = useState("welcome"); // welcome | workspace | chat
  const [doc, setDoc] = useState(null);
  const [consent, setConsent] = useState(false);
  const [tab, setTab] = useState("summary");
  const [conversations, setConversations] = useState([]);
  const [selectedId, setSelectedId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  const [pendingQuestion, setPendingQuestion] = useState(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);

  useEffect(() => {
    document.documentElement.lang = { English: "en", Urdu: "ur", "Roman Urdu": "ur-Latn" }[language];
    document.documentElement.dir = dir;
    document.title = t("page_title");
  }, [language, dir, t]);

  const refresh = useCallback(async (preferId) => {
    try {
      const list = await api.conversations();
      setConversations(list);
      setSelectedId((current) => {
        const wanted = preferId || current;
        return list.some((c) => c.id === wanted) ? wanted : list[0]?.id || "";
      });
    } catch {
      setConversations([]);
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const setMessages = useCallback((updater) => {
    setDoc((d) => d && { ...d, messages: typeof updater === "function" ? updater(d.messages || []) : updater });
  }, []);

  const go = (next) => {
    setView(next);
    setSidebarOpen(false);
    setError(null);
  };

  const submitDocument = async ({ file, sample, query }) => {
    setError(null);
    if (!file && !sample) {
      if (doc && query) {
        setPendingQuestion(query);
        setView("chat");
      } else {
        setError({ errorKey: query ? "document_required_for_query" : "no_document" });
      }
      return;
    }
    setBusy(true);
    try {
      const opened = await api.openDocument({ file, sample, language });
      setDoc(opened);
      setConsent(false);
      setTab("summary");
      await refresh(opened.conversation_id);
      if (query) {
        setPendingQuestion(query);
        setView("chat");
      } else {
        setView("workspace");
      }
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  const newChat = async () => {
    setPendingQuestion(null);
    setTab("summary");
    if (doc) {
      try {
        const { id } = await api.newConversation(doc.source_id);
        setDoc({ ...doc, conversation_id: id, messages: [] });
        await refresh(id);
      } catch (e) {
        setError(e);
      }
    }
    go("welcome");
  };

  const openConversation = async () => {
    if (!selectedId) return;
    setError(null);
    try {
      const opened = await api.openConversation(selectedId, language);
      setDoc(opened);
      setConsent(false);
      setPendingQuestion(null);
      go("chat");
    } catch (e) {
      setError(e);
      setView("workspace");
      setSidebarOpen(false);
    }
  };

  const deleteConversation = async () => {
    if (!selectedId) return;
    await api.deleteConversation(selectedId);
    if (doc && selectedId === doc.conversation_id) {
      setDoc(null);
      setConsent(false);
    }
    await refresh();
  };

  const clearDocument = () => {
    setDoc(null);
    setConsent(false);
    setPendingQuestion(null);
  };

  const chatProps = {
    onMessages: setMessages,
    initialQuestion: pendingQuestion,
    onInitialConsumed: () => setPendingQuestion(null),
    onActivity: () => refresh(doc?.conversation_id),
  };

  let content;
  if (view === "welcome") {
    content = (
      <Landing language={language} onLanguage={setLanguage} onStart={() => go("workspace")} />
    );
  } else if (view === "workspace") {
    content = doc ? (
      <Workspace
        doc={doc}
        language={language}
        consent={consent}
        onConsent={setConsent}
        tab={tab}
        onTab={setTab}
        chatProps={chatProps}
      />
    ) : (
      <Picker language={language} busy={busy} error={error} onSubmit={submitDocument} />
    );
  } else {
    content = (
      <div className="stack">
        <header className="page-head">
          <h2>{t("chat_heading")}</h2>
        </header>
        {doc ? (
          <>
            {doc.source_kind === "upload" && (
              <p className="caption">
                <strong>{t("current_document")}:</strong> {doc.title} · {doc.source_name}
              </p>
            )}
            <ConsentBox consent={consent} onChange={setConsent} />
            <Chat key={doc.conversation_id} doc={doc} consent={consent} language={language} {...chatProps} />
          </>
        ) : (
          <Notice>{t("chat_no_document")}</Notice>
        )}
        <ErrorNotice error={error} />
      </div>
    );
  }

  return (
    <div className={`app ${view === "welcome" ? "is-landing" : ""}`} dir={dir}>
      <button
        type="button"
        className="menu-toggle"
        aria-label={t("main_menu")}
        aria-expanded={sidebarOpen}
        onClick={() => setSidebarOpen(!sidebarOpen)}
      >
        ☰
      </button>
      {sidebarOpen && <div className="scrim" onClick={() => setSidebarOpen(false)} />}
      <Sidebar
        open={sidebarOpen}
        language={language}
        onLanguage={setLanguage}
        conversations={conversations}
        selectedId={selectedId}
        onSelect={setSelectedId}
        doc={doc}
        onNewChat={newChat}
        onOpenChat={() => go("chat")}
        onOpenConversation={openConversation}
        onDeleteConversation={deleteConversation}
        onClearDocument={clearDocument}
      />
      <main className="main" id="main">
        <div className="main-panel">{content}</div>
        {view !== "welcome" && <footer className="footer">{t("footer")}</footer>}
      </main>
    </div>
  );
}

export default function App() {
  useCourtBackground();
  const [translations, setTranslations] = useState(null);
  const [offline, setOffline] = useState(false);
  const [language, setLanguageState] = useState(() => localStorage.getItem("language") || "English");
  const setLanguage = (value) => {
    setLanguageState(value);
    try {
      localStorage.setItem("language", value);
    } catch {
      /* storage unavailable */
    }
  };

  useEffect(() => {
    api.translations().then(setTranslations).catch(() => setOffline(true));
  }, []);

  if (offline) {
    return (
      <div className="boot">
        <p>The backend is not running. Start it with <code>uvicorn server:app --port 8000</code> and reload.</p>
      </div>
    );
  }
  if (!translations) return <div className="boot" aria-busy="true" />;
  return (
    <LocaleProvider translations={translations} language={language}>
      <Shell language={language} setLanguage={setLanguage} />
    </LocaleProvider>
  );
}
