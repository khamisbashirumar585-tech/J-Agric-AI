import { FormEvent, useState } from "react";
import { Alert } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { ROLE_LABELS } from "../lib/types";

export default function AccountPage() {
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [repeat, setRepeat] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  if (!user) return null;

  async function submit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setDone("");
    if (next !== repeat) {
      setError("The new passwords do not match.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/auth/change-password", { current_password: current, new_password: next });
      setDone("Your password has been changed.");
      setCurrent("");
      setNext("");
      setRepeat("");
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="dashboard-page narrow">
      <div className="dashboard-heading"><h1>My account</h1></div>
      <div className="table-card">
        <h2>Details</h2>
        <dl className="case-grid">
          <div><dt>Name</dt><dd>{user.full_name}</dd></div>
          <div><dt>Phone</dt><dd>{user.phone}</dd></div>
          <div><dt>Account type</dt><dd>{ROLE_LABELS[user.role]}</dd></div>
        </dl>
      </div>
      <form className="table-card form-grid" onSubmit={submit}>
        <h2 className="full-width">Change password</h2>
        <label className="full-width">Current password
          <input type="password" value={current} onChange={(event) => setCurrent(event.target.value)} autoComplete="current-password" required />
        </label>
        <label>New password (at least 8 characters)
          <input type="password" value={next} onChange={(event) => setNext(event.target.value)} minLength={8} autoComplete="new-password" required />
        </label>
        <label>Repeat new password
          <input type="password" value={repeat} onChange={(event) => setRepeat(event.target.value)} minLength={8} autoComplete="new-password" required />
        </label>
        <div className="full-width">
          <Alert kind="error">{error}</Alert>
          <Alert kind="success">{done}</Alert>
          <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Change password"}</button>
        </div>
      </form>
    </section>
  );
}
