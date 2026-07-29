import { useState } from "react";
import { createConversation, rateMessage, sendMessage } from "../api";
import type { MessageDto } from "../types";

type UserMode = "anonymous" | "known";

export function ChatPage() {
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageDto[]>([]);

  const [userMode, setUserMode] = useState<UserMode>("anonymous");
  const [userId, setUserId] = useState("u123");
  const [username, setUsername] = useState("ivan");

  const [input, setInput] = useState("");
  const [isBusy, setIsBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function startConversation() {
    setError(null);
    setIsBusy(true);

    try {
      const payload =
        userMode === "known"
          ? {
              user_id: userId.trim() || null,
              username: username.trim() || null,
            }
          : null;

      const response = await createConversation(payload);

      setConversationId(response.conversation_id);
      setMessages([response.welcome_message]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to start chat.");
    } finally {
      setIsBusy(false);
    }
  }

  async function resetConversation() {
    setConversationId(null);
    setMessages([]);
    setInput("");
    setError(null);
  }

  async function handleSend() {
    if (!conversationId || !input.trim()) return;

    const text = input.trim();

    setInput("");
    setError(null);
    setIsBusy(true);

    try {
      const response = await sendMessage(conversationId, text);

      setMessages((current) => [
        ...current,
        response.user_message,
        response.assistant_message,
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleRating(messageId: string, rating: 0 | 1) {
    try {
      await rateMessage(messageId, rating);

      setMessages((current) =>
        current.map((message) =>
          message.id === messageId ? { ...message, user_rating: rating } : message,
        ),
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to rate message.");
    }
  }

  return (
    <section className="page-grid">
      <aside className="panel">
        <h2>Session</h2>

        <label className="radio-row">
          <input
            type="radio"
            checked={userMode === "anonymous"}
            onChange={() => setUserMode("anonymous")}
          />
          Anonymous user
        </label>

        <label className="radio-row">
          <input
            type="radio"
            checked={userMode === "known"}
            onChange={() => setUserMode("known")}
          />
          Known user
        </label>

        {userMode === "known" && (
          <div className="form-stack">
            <label>
              User ID
              <input
                value={userId}
                onChange={(event) => setUserId(event.target.value)}
                placeholder="u123"
              />
            </label>

            <label>
              Username
              <input
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder="ivan"
              />
            </label>
          </div>
        )}

        <button onClick={startConversation} disabled={isBusy}>
          {conversationId ? "Start new conversation" : "Start conversation"}
        </button>

        <button className="secondary" onClick={resetConversation}>
          Reset local session
        </button>

        {conversationId && (
          <p className="muted">
            Conversation started.
          </p>
        )}
      </aside>

      <section className="chat-card">
        <div className="chat-window">
          {messages.length === 0 && (
            <div className="empty-state">
              Start a conversation to see the welcome message.
            </div>
          )}

          {messages.map((message) => (
            <div
              key={message.id}
              className={`message-row ${
                message.role === "user" ? "from-user" : "from-assistant"
              }`}
            >
              {message.role === "assistant" && (
                <img src="/bank-avatar.png" alt="" className="message-avatar" />
              )}
              <div className="message-bubble">
                <p>{message.content}</p>

                {message.role === "assistant" && message.detected_route_id !== "welcome" && (
                  <div className="rating-row">
                    <button
                      className={message.user_rating === 1 ? "selected" : ""}
                      onClick={() => handleRating(message.id, 1)}
                    >
                      👍
                    </button>
                    <button
                      className={message.user_rating === 0 ? "selected" : ""}
                      onClick={() => handleRating(message.id, 0)}
                    >
                      👎
                    </button>
                  </div>
                )}

                {message.handoff_requested && (
                  <div className="handoff-note">
                    This conversation was marked for human support.
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>

        {error && <div className="error-box">{error}</div>}

        <div className="chat-input-row">
          <input
            value={input}
            disabled={!conversationId || isBusy}
            onChange={(event) => setInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                handleSend();
              }
            }}
            placeholder={
              conversationId
                ? "Type your message..."
                : "Start a conversation first..."
            }
          />

          <button disabled={!conversationId || isBusy} onClick={handleSend}>
            Send
          </button>
        </div>
      </section>
    </section>
  );
}