import { FormEvent, useState } from "react";
import { Megaphone } from "lucide-react";
import { Alert, Modal, Spinner, StatusPill } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useLoad } from "../lib/hooks";
import type { Programme } from "../lib/types";
import { formatDate } from "../lib/types";

type Application = { id: string; status: string; application_data: string | null; farmer_number: string; full_name: string; phone: string; created_at: string };

const EMPTY = { title: "", description: "", eligibility: "", application_instructions: "", opening_date: "", closing_date: "", responsible_department: "", official_contact: "" };

export default function ProgrammeAdminPage() {
  const list = useLoad(() => api.get<Programme[]>("/programmes"), []);
  const [form, setForm] = useState(EMPTY);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [actionError, setActionError] = useState("");
  const [viewing, setViewing] = useState<Programme | null>(null);

  async function create(publish: boolean) {
    setBusy(true);
    setError("");
    setDone("");
    try {
      await api.post("/programmes", {
        title: form.title,
        description: form.description,
        eligibility: form.eligibility || null,
        application_instructions: form.application_instructions || null,
        opening_date: form.opening_date || null,
        closing_date: form.closing_date || null,
        responsible_department: form.responsible_department,
        official_contact: form.official_contact || null,
        publish,
      });
      setDone(publish ? "Programme published. All registered farmers have been notified." : "Draft saved. It is not visible to farmers until you publish it.");
      setForm(EMPTY);
      list.reload();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    void create(true);
  }

  async function act(label: string, run: () => Promise<unknown>) {
    setActionError("");
    if (!window.confirm(`${label}?`)) return;
    try {
      await run();
      list.reload();
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  return (
    <section className="dashboard-page">
      <div className="dashboard-heading"><div><p className="eyebrow">State administration</p><h1>Manage programmes</h1></div></div>
      <p className="muted">Only programmes you publish here appear to farmers as official. Do not publish anything that has not been authorised by the responsible department.</p>

      <form className="table-card form-grid" onSubmit={submit}>
        <h2 className="full-width"><Megaphone size={20} aria-hidden="true" /> New programme</h2>
        <label className="full-width">Title<input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} minLength={5} required /></label>
        <label className="full-width">Description (at least 20 characters)<textarea value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} minLength={20} required /></label>
        <label className="full-width">Eligibility <span className="optional">(optional)</span><textarea value={form.eligibility} onChange={(event) => setForm({ ...form, eligibility: event.target.value })} /></label>
        <label className="full-width">How to apply <span className="optional">(optional)</span><textarea value={form.application_instructions} onChange={(event) => setForm({ ...form, application_instructions: event.target.value })} /></label>
        <label>Opening date <span className="optional">(optional)</span><input type="date" value={form.opening_date} onChange={(event) => setForm({ ...form, opening_date: event.target.value })} /></label>
        <label>Closing date <span className="optional">(optional)</span><input type="date" min={form.opening_date || undefined} value={form.closing_date} onChange={(event) => setForm({ ...form, closing_date: event.target.value })} /></label>
        <label>Responsible department<input value={form.responsible_department} onChange={(event) => setForm({ ...form, responsible_department: event.target.value })} required /></label>
        <label>Official contact <span className="optional">(optional)</span><input value={form.official_contact} onChange={(event) => setForm({ ...form, official_contact: event.target.value })} placeholder="Phone or email" /></label>
        <div className="full-width">
          <Alert kind="error">{error}</Alert>
          <Alert kind="success">{done}</Alert>
          <div className="dashboard-actions">
            <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Publish now"}</button>
            <button className="button button-secondary" type="button" disabled={busy} onClick={() => { if (form.title && form.description && form.responsible_department) void create(false); else setError("Fill in the title, description and department to save a draft."); }}>Save as draft</button>
          </div>
        </div>
      </form>

      <div className="table-card">
        <h2>All programmes</h2>
        {list.loading && <Spinner />}
        <Alert kind="error">{list.error || actionError}</Alert>
        {list.data && list.data.length === 0 && <p className="muted">No programmes yet.</p>}
        {list.data && list.data.length > 0 && (
          <div className="responsive-table">
            <table>
              <thead><tr><th>Title</th><th>Department</th><th>Status</th><th>Closes</th><th /></tr></thead>
              <tbody>
                {list.data.map((programme) => (
                  <tr key={programme.id}>
                    <td>{programme.title}</td><td>{programme.responsible_department}</td>
                    <td><StatusPill status={programme.status} /></td><td>{programme.closing_date ? formatDate(programme.closing_date) : "—"}</td>
                    <td className="row-actions">
                      {programme.status === "draft" && <button type="button" className="link-button" onClick={() => void act("Publish this programme and notify all farmers", () => api.post(`/programmes/${programme.id}/publish`))}>Publish</button>}
                      {programme.status === "published" && <button type="button" className="link-button" onClick={() => void act("Close applications for this programme", () => api.post(`/programmes/${programme.id}/status`, { status: "closed" }))}>Close</button>}
                      {(programme.status === "draft" || programme.status === "published") && <button type="button" className="link-button" onClick={() => void act("Cancel this programme", () => api.post(`/programmes/${programme.id}/status`, { status: "cancelled" }))}>Cancel</button>}
                      <button type="button" className="link-button" onClick={() => setViewing(programme)}>Applications</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {viewing && <Applications programme={viewing} onClose={() => setViewing(null)} />}
    </section>
  );
}

function Applications({ programme, onClose }: { programme: Programme; onClose: () => void }) {
  const list = useLoad(() => api.get<Application[]>(`/programmes/${programme.id}/applications`), [programme.id]);
  const [error, setError] = useState("");
  async function decide(id: string, status: string) {
    setError("");
    try {
      await api.patch(`/programmes/applications/${id}`, { status });
      list.reload();
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }
  return (
    <Modal title={`Applications: ${programme.title}`} onClose={onClose}>
      {list.loading && <Spinner />}
      <Alert kind="error">{list.error || error}</Alert>
      {list.data && list.data.length === 0 && <p className="muted">No applications yet.</p>}
      {list.data?.map((item) => (
        <article className="report-card" key={item.id}>
          <div className="timeline-head"><strong>{item.full_name}</strong><small>{item.farmer_number} · {item.phone}</small><StatusPill status={item.status} /></div>
          {item.application_data && <p>{item.application_data}</p>}
          <small>Applied {formatDate(item.created_at)}</small>
          <div className="dashboard-actions">
            <button type="button" className="button button-secondary" onClick={() => void decide(item.id, "approved")} disabled={item.status === "approved"}>Approve</button>
            <button type="button" className="button button-secondary" onClick={() => void decide(item.id, "rejected")} disabled={item.status === "rejected"}>Reject</button>
          </div>
        </article>
      ))}
    </Modal>
  );
}
