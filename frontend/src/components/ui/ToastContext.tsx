import React, { createContext, useCallback, useContext, useState } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

type ToastKind = "success" | "error" | "info" | "warning";

export type { ToastKind };

interface ToastItem {
  id: number;
  kind: ToastKind;
  message: string;
}

interface ToastContextValue {
  pushToast: (message: string, kind?: ToastKind) => void;
  showToast: (message: string, kind?: ToastKind) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((message: string, kind: ToastKind = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev, { id, kind, message }]);
    setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const showToast = useCallback((message: string, kind: ToastKind = "info") => {
    pushToast(message, kind);
  }, [pushToast]);

  const dismiss = (id: number) => setToasts((prev) => prev.filter((t) => t.id !== id));

  return (
    <ToastContext.Provider value={{ pushToast, showToast }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={`pointer-events-auto flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 shadow-lg backdrop-blur-md text-sm ${
              t.kind === "success"
                ? "bg-surface/95 border-risk-low/50 text-txt"
                : t.kind === "error"
                ? "bg-surface/95 border-risk-critical/50 text-txt"
                : t.kind === "warning"
                ? "bg-surface/95 border-risk-high/50 text-txt"
                : "bg-surface/95 border-ai/50 text-txt"
            }`}
          >
            {t.kind === "success" && <CheckCircle2 className="w-4 h-4 text-risk-low shrink-0 mt-0.5" />}
            {t.kind === "error" && <AlertCircle className="w-4 h-4 text-risk-critical shrink-0 mt-0.5" />}
            {t.kind === "warning" && <AlertCircle className="w-4 h-4 text-risk-high shrink-0 mt-0.5" />}
            {t.kind === "info" && <Info className="w-4 h-4 text-ai shrink-0 mt-0.5" />}
            <span className="flex-1">{t.message}</span>
            <button
              onClick={() => dismiss(t.id)}
              className="text-muted hover:text-txt p-0.5"
              aria-label="Dismiss notification"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be used inside ToastProvider");
  return ctx;
}
