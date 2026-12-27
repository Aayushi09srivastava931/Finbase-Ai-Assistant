export default function ChatInput({ value, onChange, onSend, disabled }) {
  function submit(event) {
    event.preventDefault();
    onSend(value);
  }

  return (
    <form className="chat-input" onSubmit={submit}>
      <input
        type="text"
        value={value}
        maxLength={500}
        onChange={(event) => onChange(event.target.value)}
        placeholder="Ask your question..."
        aria-label="Your question"
      />
      <button type="submit" className="button-primary" disabled={disabled}>
        Send
      </button>
    </form>
  );
}
