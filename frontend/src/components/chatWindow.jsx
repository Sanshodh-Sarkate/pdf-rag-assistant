import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { listChatMessages, listChatSessions, streamChat } from "../api/client";

export default function ChatWindow({ kbId, llmConfig }) {
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);

  useEffect(() => {
    setSessionId(null);
    setMessages([]);
    setError("");
    if (!kbId) return;

    listChatSessions(kbId)
      .then(setSessions)
      .catch((err) => setError(err.message));
  }, [kbId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function handleSelectSession(id) {
    if (!id) {
      handleNewChat();
      return;
    }
    setError("");
    setSessionId(id);
    try {
      const history = await listChatMessages(id);
      setMessages(history);
    } catch (err) {
      setError(err.message);
    }
  }

  function handleNewChat() {
    setSessionId(null);
    setMessages([]);
    setError("");
  }

  async function handleSend(e) {
    e.preventDefault();
    const question = input.trim();
    if (!question || streaming) return;

    setInput("");
    setError("");
    setStreaming(true);

    // Show user message + empty assistant bubble right away
    setMessages((prev) => [
      ...prev,
      { role: "user", content: question },
      { role: "assistant", content: "" },
    ]);

    try {
      await streamChat(
        {
          knowledge_base_id: kbId,
          question,
          session_id: sessionId,
          provider: llmConfig?.provider || null,
          model: llmConfig?.model || null,
          api_key: llmConfig?.api_key || null,
        },
        {
          onSession: (newSessionId) => setSessionId(newSessionId),
          onToken: (token) => {
            setMessages((prev) => {
              const updated = [...prev];
              const last = updated[updated.length - 1];
              updated[updated.length - 1] = {
                ...last,
                content: last.content + token,
              };
              return updated;
            });
          },
          onDone: () => {
            listChatSessions(kbId).then(setSessions).catch(() => {});
          },
        }
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setStreaming(false);
    }
  }

  return (
    <section className="chat-window">
      <div className="chat-toolbar">
        <select
          value={sessionId || ""}
          onChange={(e) => handleSelectSession(e.target.value)}
          className="session-select"
        >
          <option value="">New Conversation</option>
          {sessions.map((s) => (
            <option key={s.id} value={s.id}>
              {s.title}
            </option>
          ))}
        </select>
        <button type="button" className="btn-small" onClick={handleNewChat}>
          + New Chat
        </button>
      </div>

      <div className="chat-messages">
        {messages.length === 0 ? (
          <p className="empty-hint">
            Ask any question about the documents or websites in this Knowledge Base.
          </p>
        ) : (
          messages.map((msg, idx) => (
            <div key={idx} className={`chat-bubble ${msg.role}`}>
              <div className="bubble-role">
                {msg.role === "user" ? "You" : "Assistant"}
              </div>
              <div className="bubble-text">
                {msg.role === "assistant" && msg.content ? (
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content}</ReactMarkdown>
                ) : (
                  msg.content || (streaming && idx === messages.length - 1 ? "Thinking..." : "")
                )}
              </div>
            </div>
          ))
        )}
        <div ref={bottomRef} />
      </div>

      {error && <p className="auth-error">{error}</p>}

      <form className="chat-input-form" onSubmit={handleSend}>
        <input
          type="text"
          placeholder="Ask a question..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={streaming}
        />
        <button type="submit" className="btn-primary chat-send-btn" disabled={streaming}>
          {streaming ? "Sending..." : "Send"}
        </button>
      </form>
    </section>
  );
}