import { useEffect, useRef } from "react";
import ChatMessage from "./ChatMessage.jsx";
import LoadingIndicator from "./LoadingIndicator.jsx";
import SuggestedQuestions from "./SuggestedQuestions.jsx";

export default function ChatWindow({ messages, loading, onAsk }) {
  const end = useRef(null);

  useEffect(() => {
    if (messages.length) end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  return (
    <main className="chat-window">
      <div className="column" aria-live="polite">
        {messages.length === 0 && <SuggestedQuestions onAsk={onAsk} />}
        {messages.map((message) => (
          <ChatMessage key={message.id} message={message} />
        ))}
        {loading && <LoadingIndicator />}
        <div ref={end} />
      </div>
    </main>
  );
}
