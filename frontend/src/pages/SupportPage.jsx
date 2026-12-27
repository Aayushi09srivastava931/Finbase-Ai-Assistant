import { useEffect, useRef, useState } from "react";
import ChatInput from "../components/ChatInput.jsx";
import ChatWindow from "../components/ChatWindow.jsx";
import ErrorMessage from "../components/ErrorMessage.jsx";
import Header from "../components/Header.jsx";
import { askQuestion, getHealth, resetConversation } from "../services/api.js";

export default function SupportPage() {
  const [messages, setMessages] = useState([]);
  const [draft, setDraft] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [status, setStatus] = useState("connecting");
  const conversationId = useRef(null);
  // Increases on reset so that a late reply to an old conversation is ignored.
  const session = useRef(0);

  // The server takes a while to start, so keep checking until it answers.
  useEffect(() => {
    let timer;
    let stopped = false;
    const check = () =>
      getHealth()
        .then((health) => {
          if (!stopped) setStatus(health.status === "ok" ? "online" : "limited");
        })
        .catch(() => {
          if (stopped) return;
          setStatus("offline");
          timer = setTimeout(check, 3000);
        });
    check();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  async function send(text) {
    const question = text.trim();
    if (loading) return;
    if (!question) {
      setError("Please enter a question.");
      return;
    }
    const current = session.current;
    setError("");
    setDraft("");
    setLoading(true);
    setMessages((previous) => [...previous, { id: crypto.randomUUID?.() ?? Date.now(), role: "user", text: question }]);

    try {
      const reply = await askQuestion(question, conversationId.current);
      if (current !== session.current) return;
      conversationId.current = reply.conversation_id;
      setStatus("online");
      setMessages((previous) => [
        ...previous,
        {
          id: crypto.randomUUID?.() ?? Date.now() + 1,
          role: "assistant",
          text: reply.answer,
          sources: reply.sources,
          grounded: reply.grounded,
          interpretedAs:
            reply.standalone_question !== question ? reply.standalone_question : "",
        },
      ]);
    } catch (failure) {
      if (current !== session.current) return;
      setError(failure.message);
      setDraft(question);
    } finally {
      if (current === session.current) setLoading(false);
    }
  }

  function reset() {
    session.current += 1;
    if (conversationId.current) resetConversation(conversationId.current).catch(() => {});
    conversationId.current = null;
    setMessages([]);
    setDraft("");
    setError("");
    setLoading(false);
  }

  return (
    <div className="app">
      <Header status={status} onReset={reset} canReset={messages.length > 0} />
      <ChatWindow messages={messages} loading={loading} onAsk={send} />
      <footer className="composer">
        <div className="column">
          <ErrorMessage message={error} onDismiss={() => setError("")} />
          <ChatInput value={draft} onChange={setDraft} onSend={send} disabled={loading} />
          <p className="disclaimer">
            Answers come from FinBase policy documents. Check the cited source before acting on them.
          </p>
        </div>
      </footer>
    </div>
  );
}
