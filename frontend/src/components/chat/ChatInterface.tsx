"use client";

import * as React from "react";
import { Send } from "lucide-react";
import { MessageBubble } from "@/components/chat/MessageBubble";
import { TypingIndicator } from "@/components/chat/TypingIndicator";
import { Button } from "@/components/ui/button";
import type { ChatMessage } from "@/types/interview";

export interface ChatInterfaceProps {
  messages: ChatMessage[];
  isStreaming: boolean;
  isComplete: boolean;
  error?: string | null;
  onSendMessage: (message: string) => Promise<void> | void;
}

export function ChatInterface({
  messages,
  isStreaming,
  isComplete,
  error,
  onSendMessage,
}: ChatInterfaceProps): React.ReactElement {
  const [draft, setDraft] = React.useState("");
  const endRef = React.useRef<HTMLDivElement | null>(null);

  React.useEffect(() => {
    const reduceMotion =
      typeof window !== "undefined" &&
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (typeof endRef.current?.scrollIntoView === "function") {
      endRef.current.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth" });
    }
  }, [messages.length, isStreaming]);

  const handleSubmit = async (event?: React.FormEvent) => {
    event?.preventDefault();
    const trimmed = draft.trim();
    if (!trimmed || isStreaming || isComplete) {
      return;
    }
    setDraft("");
    await onSendMessage(trimmed);
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void handleSubmit();
    }
  };

  return (
    <div className="flex h-full min-h-[420px] flex-col rounded-xl border border-border bg-surface shadow-sm">
      <div className="border-b border-border px-4 py-3">
        <h2 className="text-sm font-semibold text-ink">Interview Conversation</h2>
        <p className="text-xs text-muted">
          Explain your reasoning clearly. Press Enter to send, Shift+Enter for a newline.
        </p>
      </div>

      <div
        aria-live="polite"
        aria-relevant="additions"
        className="flex-1 space-y-4 overflow-y-auto p-4"
      >
        {messages.length === 0 ? (
          <p className="text-sm text-muted">
            Session initialized. Preparing opening question...
          </p>
        ) : (
          messages.map((msg) => <MessageBubble key={msg.id} message={msg} />)
        )}

        {isStreaming ? <TypingIndicator /> : null}

        {error ? (
          <div
            role="alert"
            className="rounded-lg border border-status-danger/30 bg-status-danger-bg px-3 py-2 text-xs text-status-danger"
          >
            {error}
          </div>
        ) : null}

        <div ref={endRef} />
      </div>

      <form
        onSubmit={(e) => {
          void handleSubmit(e);
        }}
        className="border-t border-border p-3"
      >
        <div className="flex items-end gap-2">
          <textarea
            aria-label="Interview response"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isStreaming || isComplete}
            rows={3}
            placeholder={
              isComplete
                ? "Interview complete. View your scorecard in the header."
                : "Type your answer..."
            }
            className="min-h-[72px] flex-1 resize-none rounded-lg border border-border bg-canvas px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-60"
          />
          <Button
            type="submit"
            disabled={!draft.trim() || isStreaming || isComplete}
            className="h-[72px] px-4"
            aria-label="Send response"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Send</span>
          </Button>
        </div>
      </form>
    </div>
  );
}
