import { useEffect, useState } from "react";
import { exportConversations, getConversation, listConversations } from "../api";
import type { ConversationDto, MessageDto } from "../types";

export function HistoryPage() {
  const [conversations, setConversations] = useState<ConversationDto[]>([]);
  const [selected, setSelected] = useState<ConversationDto | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isExporting, setIsExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadConversations() {
    setIsLoading(true);
    setError(null);

    try {
      const data = await listConversations();
      setConversations(data);

      if (data.length > 0 && !selected) {
        setSelected(data[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load history.");
    } finally {
      setIsLoading(false);
    }
  }

  async function selectConversation(id: string) {
    setError(null);

    try {
      const data = await getConversation(id);
      setSelected(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation.");
    }
  }

  async function downloadExport() {
    setIsExporting(true);
    setError(null);

    try {
      await exportConversations();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to export conversations.");
    } finally {
      setIsExporting(false);
    }
  }

  useEffect(() => {
    // Loading on mount intentionally updates this page's local request state.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    loadConversations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <section className="history-layout">
      <aside className="panel conversation-list">
        <div className="panel-header">
          <h2>Conversations</h2>
          <div className="panel-actions">
            <button
              onClick={downloadExport}
              disabled={isExporting}
              title="Download all conversations as an Excel workbook"
            >
              {isExporting ? "Exporting..." : "Export Excel"}
            </button>
            <button className="secondary" onClick={loadConversations}>
              Refresh
            </button>
          </div>
        </div>

        {isLoading && <p className="muted">Loading...</p>}
        {error && <div className="error-box">{error}</div>}

        {conversations.map((conversation) => (
          <button
            key={conversation.id}
            className={`conversation-item ${
              selected?.id === conversation.id ? "active" : ""
            }`}
            onClick={() => selectConversation(conversation.id)}
          >
            <strong>{conversation.user?.username ?? "Anonymous"}</strong>
            <span>{conversation.status}</span>
            <small>{conversation.id.slice(0, 8)}</small>
          </button>
        ))}
      </aside>

      <section className="panel history-detail">
        {!selected && <div className="empty-state">No conversation selected.</div>}

        {selected && (
          <>
            <header className="detail-header">
              <div>
                <h2>Conversation</h2>
                <p className="muted">{selected.id}</p>
              </div>

              <span className={`status-pill status-${selected.status}`}>
                {selected.status}
              </span>
            </header>

            <div className="admin-meta">
              <div>
                <strong>User</strong>
                <p>
                  {selected.user
                    ? `${selected.user.username ?? "-"} / ${
                        selected.user.external_user_id ?? "-"
                      }`
                    : "Anonymous"}
                </p>
              </div>
              <div>
                <strong>Created</strong>
                <p>{new Date(selected.created_at).toLocaleString()}</p>
              </div>
              <div>
                <strong>Updated</strong>
                <p>{new Date(selected.updated_at).toLocaleString()}</p>
              </div>
            </div>

            <div className="admin-messages">
              {selected.messages.map((message) => (
                <AdminMessage key={message.id} message={message} />
              ))}
            </div>
          </>
        )}
      </section>
    </section>
  );
}

function AdminMessage({ message }: { message: MessageDto }) {
  return (
    <article className={`admin-message admin-${message.role}`}>
      <header>
        <strong>{message.role}</strong>
        <span>{new Date(message.created_at).toLocaleString()}</span>
      </header>

      <p className="message-content">{message.content}</p>

      {message.role === "assistant" && (
        <div className="admin-message-details">
          <div>
            <strong>Route</strong>
            <p>
              {message.detected_route_name ?? "-"}{" "}
              {message.detected_route_id ? `(${message.detected_route_id})` : ""}
            </p>
          </div>

          <div>
            <strong>Rating</strong>
            <p>
              {message.user_rating === null
                ? "-"
                : message.user_rating === 1
                  ? "Positive"
                  : "Negative"}
            </p>
          </div>

          <div>
            <strong>Handoff</strong>
            <p>{message.handoff_requested ? "Requested" : "No"}</p>
          </div>

          {message.retrieved_documents.length > 0 && (
            <details>
              <summary>Retrieved documents</summary>
              {message.retrieved_documents.map((document, index) => (
                <div key={`${document.source}-${document.chunk_index}-${index}`} className="doc-card">
                  <strong>{document.source}</strong>
                  <p>Chunk: {document.chunk_index ?? "-"}</p>
                  <small>{document.preview}</small>
                </div>
              ))}
            </details>
          )}

          {message.action_result && (
            <details>
              <summary>Action result</summary>
              <pre>{JSON.stringify(message.action_result, null, 2)}</pre>
            </details>
          )}
        </div>
      )}
    </article>
  );
}
