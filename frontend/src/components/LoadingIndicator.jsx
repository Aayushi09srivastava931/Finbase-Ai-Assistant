import { useEffect, useState } from "react";

export default function LoadingIndicator() {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), 8000);
    return () => clearTimeout(timer);
  }, []);

  return (
    <div className="message message-assistant" role="status">
      <div className="bubble loading">
        <span className="spinner" aria-hidden="true" />
        {slow ? "Still working. The server may be waking up." : "Searching the knowledge base…"}
      </div>
    </div>
  );
}
