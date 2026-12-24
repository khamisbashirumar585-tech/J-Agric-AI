import { Component, ErrorInfo, ReactNode, useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { X } from "lucide-react";
import { label } from "../lib/types";

export function Alert({ kind, children }: { kind: "error" | "success" | "info"; children: ReactNode }) {
  if (!children) return null;
  return (
    <div className={`form-message ${kind === "error" ? "form-error" : kind === "success" ? "form-success" : "form-info"}`} role={kind === "error" ? "alert" : "status"}>
      {children}
    </div>
  );
}

export function StatusPill({ status }: { status: string }) {
  return <span className={`status-pill status-${status}`}>{label(status)}</span>;
}

export function Spinner({ text = "Loading…" }: { text?: string }) {
  return <p className="inline-loading" role="status">{text}</p>;
}

export function SignInPrompt({ message }: { message: string }) {
  return (
    <section className="notice-page">
      <div className="notice-card">
        <h1>Sign in to continue</h1>
        <p>{message}</p>
        <div className="hero-actions">
          <Link className="button button-primary" to="/login" state={{ from: window.location.pathname }}>Sign in</Link>
          <Link className="button button-secondary" to="/farmer/register">Register as a farmer</Link>
        </div>
      </div>
    </section>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null;
    ref.current?.focus();
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = "";
      previous?.focus();
    };
  }, [onClose]);
  return (
    <div className="modal-backdrop" onMouseDown={(event) => event.target === event.currentTarget && onClose()}>
      <div className="modal-panel" role="dialog" aria-modal="true" aria-label={title} tabIndex={-1} ref={ref}>
        <header className="modal-header">
          <h2>{title}</h2>
          <button type="button" className="icon-button" onClick={onClose} aria-label="Close"><X size={20} /></button>
        </header>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

export function Pager({ total, limit, offset, onChange }: { total: number; limit: number; offset: number; onChange: (offset: number) => void }) {
  if (total <= limit) return null;
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.ceil(total / limit);
  return (
    <div className="pager">
      <button type="button" className="button button-secondary" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>Previous</button>
      <span>Page {page} of {pages} · {total} records</span>
      <button type="button" className="button button-secondary" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>Next</button>
    </div>
  );
}

type BoundaryState = { failed: boolean };
export class ErrorBoundary extends Component<{ children: ReactNode }, BoundaryState> {
  state: BoundaryState = { failed: false };
  static getDerivedStateFromError(): BoundaryState {
    return { failed: true };
  }
  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error("Page error", error, info.componentStack);
  }
  render() {
    if (!this.state.failed) return this.props.children;
    return (
      <section className="notice-page">
        <div className="notice-card">
          <h1>Something went wrong</h1>
          <p>This page could not be displayed. Reloading usually fixes it.</p>
          <button className="button button-primary" type="button" onClick={() => window.location.reload()}>Reload page</button>
        </div>
      </section>
    );
  }
}
