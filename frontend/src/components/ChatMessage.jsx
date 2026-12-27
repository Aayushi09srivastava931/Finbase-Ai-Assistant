import SourceReferences from "./SourceReferences.jsx";

function withBold(text) {
  return text
    .split(/\*\*(.+?)\*\*/g)
    .map((part, index) => (index % 2 ? <strong key={index}>{part}</strong> : part));
}

// Renders paragraphs and "- " lists without injecting any HTML.
function AnswerText({ text }) {
  const groups = [];
  for (const line of text.split("\n")) {
    if (!line.trim()) continue;
    const item = line.match(/^\s*[-•*]\s+(.*)$/);
    const last = groups[groups.length - 1];
    if (item && last?.type === "list") last.lines.push(item[1]);
    else if (item) groups.push({ type: "list", lines: [item[1]] });
    else groups.push({ type: "text", lines: [line] });
  }
  return groups.map((group, index) =>
    group.type === "list" ? (
      <ul key={index}>
        {group.lines.map((line, i) => (
          <li key={i}>{withBold(line)}</li>
        ))}
      </ul>
    ) : (
      <p key={index}>{withBold(group.lines[0])}</p>
    ),
  );
}

export default function ChatMessage({ message }) {
  if (message.role === "user") {
    return (
      <div className="message message-user">
        <div className="bubble">{message.text}</div>
      </div>
    );
  }
  return (
    <div className="message message-assistant">
      <div className={`bubble ${message.grounded ? "" : "bubble-unavailable"}`}>
        <div className="author">
          FinBase assistant
          {!message.grounded && <span className="badge">Not found in knowledge base</span>}
        </div>
        {message.interpretedAs && (
          <p className="interpreted">Understood as: {message.interpretedAs}</p>
        )}
        <AnswerText text={message.text} />
        <SourceReferences sources={message.sources} />
      </div>
    </div>
  );
}
