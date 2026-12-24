import { FormEvent, useState } from "react";
import { Search } from "lucide-react";
import { Link } from "react-router-dom";
import { Alert, StatusPill } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { formatDate } from "../lib/types";

type Tracked = {
  tracking_number: string;
  title: string;
  category: string;
  status: string;
  lga_name: string | null;
  created_at: string;
  last_updated_at: string;
  timeline: Array<{ status: string | null; created_at: string }>;
};

export default function TrackComplaintPage() {
  const [number, setNumber] = useState("");
  const [result, setResult] = useState<Tracked | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      setResult(await api.publicGet<Tracked>(`/complaints/track/${encodeURIComponent(number.trim())}`));
    } catch (caught) {
      setError(errorMessage(caught, "The complaint could not be found."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="registration-page">
      <div className="registration-card tracking-card">
        <p className="eyebrow">Complaint tracking</p>
        <h1>Track a complaint</h1>
        <form onSubmit={handleSubmit} className="tracking-form">
          <label htmlFor="tracking">Tracking number</label>
          <div className="tracking-row">
            <input id="tracking" value={number} onChange={(event) => setNumber(event.target.value)} placeholder="JAGC-2026-XXXXXXXXXX" required />
            <button className="button button-primary" type="submit" disabled={busy}><Search size={18} /> {busy ? "Searching…" : "Track"}</button>
          </div>
        </form>
        <Alert kind="error">{error}</Alert>

        {result && (
          <div className="tracking-result" aria-live="polite">
            <StatusPill status={result.status} />
            <h2>{result.title}</h2>
            <p className="muted">{result.tracking_number} · {result.category}{result.lga_name ? ` · ${result.lga_name}` : ""}</p>
            <p className="muted">Submitted {formatDate(result.created_at)} · Last update {formatDate(result.last_updated_at)}</p>
            <ol className="timeline">
              {result.timeline.map((entry, index) => (
                <li key={index}>
                  <span className="timeline-dot" aria-hidden="true" />
                  <div className="timeline-head">{entry.status && <StatusPill status={entry.status} />}<small>{formatDate(entry.created_at, true)}</small></div>
                </li>
              ))}
            </ol>
            <p className="muted">Officer notes and attachments are private. <Link to="/login" state={{ from: "/dashboard" }}>Sign in</Link> to see the full case history of your own complaints.</p>
          </div>
        )}
      </div>
    </section>
  );
}
