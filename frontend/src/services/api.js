const API_URL = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/+$/, "");
// Free hosting can take about a minute to wake up.
const TIMEOUT_MS = 90_000;

async function request(path, options = {}) {
  let response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...options,
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (error) {
    throw new Error(
      error.name === "TimeoutError"
        ? "The request took too long. Please try again."
        : "We can't reach the support service. Check your connection and try again.",
    );
  }
  if (response.status === 204) return null;

  const body = await response.json().catch(() => null);
  if (!response.ok) {
    throw new Error(body?.detail || "Something went wrong. Please try again.");
  }
  return body;
}

export function askQuestion(question, conversationId) {
  return request("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, conversation_id: conversationId }),
  });
}

export function resetConversation(conversationId) {
  return request(`/api/chat/${conversationId}`, { method: "DELETE" });
}

export function getHealth() {
  return request("/api/health");
}

export function documentUrl(name, page) {
  return `${API_URL}/api/documents/${encodeURIComponent(name)}#page=${page}`;
}
