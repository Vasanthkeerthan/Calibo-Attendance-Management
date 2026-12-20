import { IconSend, IconSparkles } from "@tabler/icons-react";
import React, { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api/client";

interface Message {
  role: "user" | "assistant";
  text: string;
  source?: string;
  data_period?: string | null;
  links?: { label: string; to: string }[];
}

export function AssistantPanel({ close }: { close: () => void }) {
  const feed = useRef<HTMLDivElement>(null);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiRequest<{ suggestions: string[] }>("/api/assistant/suggestions")
      .then((res) => setSuggestions(res.suggestions))
      .catch(() => undefined);
  }, []);

  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [messages, busy]);

  const send = async (text: string) => {
    const q = text.trim();
    if (!q || busy) return;
    setError("");
    setInput("");
    setMessages((prev) => [...prev, { role: "user", text: q }]);
    setBusy(true);
    try {
      const res = await apiRequest<any>("/api/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: q }),
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          text: res.answer,
          source: res.source,
          data_period: res.data_period,
          links: res.links,
        },
      ]);
    } catch (e: any) {
      setError(e.message || "Unable to reach assistant");
    } finally {
      setBusy(false);
    }
  };

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    send(input);
  };

  return (
    <div className="panel">
      <div className="card-header">
        <IconSparkles size={18} className="text-primary" />
        <h2 className="m-0">Calibo Academy Assistant</h2>
        <button aria-label="Close" className="btn-close ms-auto" onClick={close} />
      </div>
      <div className="card-body">
        <p className="small text-muted mb-2">
          Deterministic, permission-aware answers from your authorized academy records.
        </p>

        {suggestions.length > 0 && (
          <div className="d-flex flex-wrap gap-1 mb-3">
            {suggestions.map((s) => (
              <button
                key={s}
                type="button"
                className="btn btn-sm btn-outline-primary"
                disabled={busy}
                onClick={() => send(s)}
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <div ref={feed} className="assistant-feed mb-3" role="log" aria-live="polite">
          {messages.length === 0 ? (
            <p className="text-muted small mb-0">
              Select a suggested question above or ask about attendance, leaves, or batch status.
            </p>
          ) : (
            messages.map((m, idx) => (
              <div key={idx} className={`assistant-msg ${m.role}`}>
                <div className="small fw-semibold mb-1">{m.role === "user" ? "You" : "Calibo Assistant"}</div>
                <div>{m.text}</div>
                {m.source && (
                  <div className="text-muted small mt-1">
                    Source: {m.source}{m.data_period ? ` · Period: ${m.data_period}` : ""}
                  </div>
                )}
                {m.links && m.links.length > 0 && (
                  <div className="d-flex flex-wrap gap-2 mt-2">
                    {m.links.map((lk) => (
                      <Link key={lk.to} to={lk.to} className="btn btn-sm btn-outline-secondary" onClick={close}>
                        {lk.label}
                      </Link>
                    ))}
                  </div>
                )}
              </div>
            ))
          )}
          {busy && <div className="text-muted small">Checking authorized records…</div>}
        </div>

        {error && <div role="alert" className="alert alert-danger py-2 small">{error}</div>}

        <form onSubmit={onSubmit} className="d-flex gap-2">
          <input
            type="text"
            aria-label="Ask Calibo Assistant"
            className="form-control"
            placeholder="Ask about attendance, leaves, or batches…"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            maxLength={400}
            required
          />
          <button type="submit" className="btn btn-primary" disabled={busy || !input.trim()} aria-label="Send">
            <IconSend size={16} />
          </button>
        </form>
      </div>
    </div>
  );
}
