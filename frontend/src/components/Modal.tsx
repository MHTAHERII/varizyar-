"use client";

import { X } from "lucide-react";
import { useEffect, useId, useRef, type ReactNode } from "react";

import { ErrorAlert } from "@/components/ToastProvider";

interface ModalProps {
  open: boolean;
  title: ReactNode;
  description?: string;
  error?: string | null;
  errorCode?: number;
  onDismissError?: () => void;
  onClose: () => void;
  children: ReactNode;
  maxWidthClass?: string;
}

export function Modal({
  open,
  title,
  description,
  error,
  errorCode,
  onDismissError,
  onClose,
  children,
  maxWidthClass = "max-w-lg",
}: ModalProps) {
  const panel = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  const descriptionId = useId();

  useEffect(() => {
    const dialog = panel.current;
    if (!open || !dialog) return;
    const trigger = document.activeElement;
    dialog.showModal();
    return () => {
      dialog.close();
      if (trigger instanceof HTMLElement && trigger.isConnected) trigger.focus({ preventScroll: true });
    };
  }, [open]);

  return (
    <dialog
      ref={panel}
      aria-labelledby={titleId}
      aria-describedby={description ? descriptionId : undefined}
      onCancel={(event) => {
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      className={`m-auto max-h-[90dvh] w-[calc(100%-2rem)] ${maxWidthClass} overflow-y-auto rounded-2xl border border-slate-200 bg-white p-0 text-slate-900 shadow-elevated backdrop:bg-slate-900/50`}
    >
      {open && <div className="p-4 sm:p-6">
        <div className="mb-4 flex items-start justify-between gap-3 border-b border-slate-100 pb-4">
          <div className="min-w-0 break-words">
            <h2 id={titleId} className="text-lg font-bold">{title}</h2>
            {description && <p id={descriptionId} className="mt-1 text-sm text-slate-600">{description}</p>}
          </div>
          <button type="button" onClick={onClose} aria-label="بستن پنجره" className="grid size-11 shrink-0 place-items-center rounded-lg text-slate-600 hover:bg-slate-100">
            <X className="size-5" aria-hidden="true" />
          </button>
        </div>
        {error && (
          <ErrorAlert
            message={error}
            code={errorCode}
            onDismiss={onDismissError}
            className="mb-4"
          />
        )}
        {children}
      </div>}
    </dialog>
  );
}
