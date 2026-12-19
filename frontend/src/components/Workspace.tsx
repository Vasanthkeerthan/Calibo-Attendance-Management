import { CaliboLogo } from "./CaliboLogo";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";

export function Dialog({
  children,
  close,
  label,
  kind = "",
}: {
  children: ReactNode;
  close: () => void;
  label: string;
  kind?: string;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useLayoutEffect(() => {
    const dialog = ref.current!;
    const opener = document.activeElement;
    dialog.showModal();
    dialog
      .querySelector<HTMLElement>("[data-initial], input:not([disabled]):not([type=hidden]), textarea")
      ?.focus();
    return () => {
      dialog.close();
      if (opener instanceof HTMLElement) opener.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={label}
      className={"surface " + kind}
      onKeyDown={(e) => {
        if (e.key !== "Tab") return;
        const controls = Array.from(
          e.currentTarget.querySelectorAll<HTMLElement>(
            "a[href],button,input,select,textarea,summary,[tabindex]",
          ),
        ).filter((el) => el.tabIndex >= 0 && !el.matches(":disabled") && el.getClientRects().length);
        const start = controls[0],
          end = controls.at(-1);
        if (e.shiftKey && document.activeElement === start) {
          e.preventDefault();
          end?.focus();
        }
        if (!e.shiftKey && document.activeElement === end) {
          e.preventDefault();
          start?.focus();
        }
      }}
      onCancel={(e) => {
        e.preventDefault();
        close();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div>{children}</div>
    </dialog>
  );
}

export function Loading() {
  return (
    <div className="skeleton-grid" role="status">
      <CaliboLogo size={38} showSubtitle={false} />
      <span className="visually-hidden">Loading</span>
      <i />
      <i />
      <i />
    </div>
  );
}
export function Failure({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="alert alert-danger">
      {message}{" "}
      <button className="btn btn-sm" onClick={retry ?? (() => location.reload())}>
        Retry
      </button>
    </div>
  );
}

export function usePreference(key: string, initial = false) {
  const [value, set] = useState(() =>
    localStorage.getItem(key) === null ? initial : localStorage.getItem(key) === "true",
  );
  return [
    value,
    () => {
      localStorage.setItem(key, String(!value));
      set(!value);
    },
  ] as const;
}
export function localDate(date = new Date()) {
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
}
export function notify(message: string, error = false) {
  window.dispatchEvent(new CustomEvent("academy-feedback", { detail: { message, error } }));
}
export function reportError(error: unknown) {
  notify(error instanceof Error ? error.message : "Unable to complete the request", true);
}
export function Toast() {
  const [notice, set] = useState<{ message: string; error: boolean }>();
  useLayoutEffect(() => {
    let timer: number;
    function show(event: Event) {
      const next = (event as CustomEvent).detail;
      clearTimeout(timer);
      set(next);
      if (!next.error) timer = window.setTimeout(() => set(undefined), 4000);
    }
    window.addEventListener("academy-feedback", show);
    return () => {
      window.removeEventListener("academy-feedback", show);
      clearTimeout(timer);
    };
  }, []);
  if (!notice) return null;
  const target =
    (notice.error && Array.from(document.querySelectorAll("dialog[open]")).at(-1)) || document.body;
  return createPortal(
    <div
      className={"feedback alert " + (notice.error ? "alert-danger" : "alert-success")}
      role={notice.error ? "alert" : "status"}
    >
      {notice.message}
      <button aria-label="Dismiss" className="btn-close ms-auto" onClick={() => set(undefined)} />
    </div>,
    target,
  );
}
export function useConfirmation() {
  const [request, set] = useState<{ question: string; action: () => Promise<void> }>();
  const [busy, wait] = useState(false);
  function close() {
    if (!busy) set(undefined);
  }
  return {
    ask: (question: string, action: () => Promise<void>) => set({ question, action }),
    confirmation: request && (
      <Dialog label="Confirm action" close={close}>
        <div className="card-body">
          <h2>Confirm action</h2>
          <p>{request.question}</p>
          <div className="d-flex justify-content-end gap-2">
            <button className="btn" onClick={close} disabled={busy}>
              Go back
            </button>
            <button
              className="btn btn-danger"
              disabled={busy}
              onClick={async () => {
                wait(true);
                try {
                  await request.action();
                } catch (error) {
                  reportError(error);
                } finally {
                  wait(false);
                  set(undefined);
                }
              }}
            >
              Confirm
            </button>
          </div>
        </div>
      </Dialog>
    ),
  };
}
