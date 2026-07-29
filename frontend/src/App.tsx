import { useState } from "react";
import { ChatPage } from "./pages/ChatPage";
import { HistoryPage } from "./pages/HistoryPage";
import "./styles.css";

type Page = "chat" | "history";

export default function App() {
  const [page, setPage] = useState<Page>("chat");

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-block">
          <img src="/bank-avatar.png" alt="Demo bank logo" className="brand-logo" />
          <div>
            <h1>Demo Bank Assistant</h1>
            <p>Local semantic routing, RAG, actions, and handoff.</p>
          </div>
        </div>

        <nav className="tabs">
          <button
            className={page === "chat" ? "active" : ""}
            onClick={() => setPage("chat")}
          >
            Chat
          </button>
          <button
            className={page === "history" ? "active" : ""}
            onClick={() => setPage("history")}
          >
            History
          </button>
        </nav>
      </header>

      <main>{page === "chat" ? <ChatPage /> : <HistoryPage />}</main>
    </div>
  );
}