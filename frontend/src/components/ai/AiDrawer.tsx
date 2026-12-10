import React, { useState } from "react";
import { Send, Sparkles, X } from "lucide-react";
import { useChatAI } from "../../api/hooks";
import type { AIResponse } from "../../api/types";
import { AiBriefPanel } from "./AiBriefPanel";

interface AiDrawerProps {
  open: boolean;
  onClose: () => void;
  initialPrompt?: string;
}

const SAMPLE_QUESTIONS = [
  "Why is Hunsur F-A at risk for Amoxicillin?",
  "Which facilities have expiry wastage risk?",
  "Why is Periyapatna Ceftriaxone unmatched?",
];

export const AiDrawer: React.FC<AiDrawerProps> = ({ open, onClose }) => {
  const [question, setQuestion] = useState("");
  const [history, setHistory] = useState<{ q: string; res: AIResponse }[]>([]);
  const chatMut = useChatAI();

  if (!open) return null;

  const submitQuestion = async (qText: string) => {
    const trimmed = qText.trim();
    if (!trimmed) return;
    setQuestion("");
    try {
      const res = await chatMut.mutateAsync([{ role: "user", content: trimmed }]);
      setHistory((prev) => [...prev, { q: trimmed, res }]);
    } catch {
      // handled by mutation error banner
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-black/60 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label="AI Decision Assistant">
      <div className="w-full max-w-lg bg-surface border-l border-hairline h-full flex flex-col shadow-2xl">
        <div className="px-4 py-3.5 border-b border-hairline flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Sparkles className="w-4 h-4 text-ai" />
            <div>
              <div className="text-sm font-semibold text-txt">MediMesh AI Decision Assistant</div>
              <div className="text-[11px] text-muted">Explains verified engine outputs · never invents numbers</div>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-muted hover:text-txt hover:bg-raised min-w-[44px] min-h-[44px] flex items-center justify-center"
            aria-label="Close AI Assistant"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {history.length === 0 && (
            <div className="space-y-3">
              <div className="text-xs text-muted">
                Ask about any facility, medicine, stockout alert, transfer constraint, or network KPI. Every answer is verified against a live FactPack.
              </div>
              <div className="flex flex-wrap gap-2">
                {SAMPLE_QUESTIONS.map((sq) => (
                  <button
                    key={sq}
                    type="button"
                    onClick={() => submitQuestion(sq)}
                    className="text-left text-xs px-3 py-2 rounded-lg border border-ai/35 bg-ai/10 text-ai hover:bg-ai/20"
                  >
                    {sq}
                  </button>
                ))}
              </div>
            </div>
          )}

          {history.map((item, idx) => (
            <div key={idx} className="space-y-2.5">
              <div className="flex justify-end">
                <div className="rounded-xl bg-raised border border-hairline px-3.5 py-2 text-xs text-txt max-w-[85%]">
                  {item.q}
                </div>
              </div>
              <AiBriefPanel data={item.res} />
            </div>
          ))}

          {chatMut.isPending && (
            <div className="text-xs text-ai animate-pulse">Building verified FactPack and grounding explanation...</div>
          )}
          {chatMut.isError && (
            <div className="text-xs text-risk-critical bg-risk-critical/10 border border-risk-critical/40 rounded-lg p-3">
              {(chatMut.error as Error).message}
            </div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitQuestion(question);
          }}
          className="p-3 border-t border-hairline flex gap-2"
        >
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask about risks, transfers, expiry, or procurement..."
            className="flex-1 rounded-lg border border-hairline bg-ink px-3 py-2 text-sm text-txt placeholder:text-muted focus:outline-none focus:border-ai"
          />
          <button
            type="submit"
            disabled={chatMut.isPending || !question.trim()}
            className="px-4 py-2 min-h-[44px] rounded-lg bg-ai text-ink font-semibold text-xs inline-flex items-center gap-1.5 disabled:opacity-50"
          >
            <Send className="w-3.5 h-3.5" />
            <span>Ask</span>
          </button>
        </form>
      </div>
    </div>
  );
};
