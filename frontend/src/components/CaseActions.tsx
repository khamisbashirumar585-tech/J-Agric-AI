import { FormEvent, useState } from "react";
import { Alert } from "./ui";
import { api, errorMessage } from "../lib/api";
import { useLoad } from "../lib/hooks";
import { COMPLAINT_STATUSES, ComplaintDetail, Role, label } from "../lib/types";

type Officer = { officer_id: string; full_name: string; employee_number: string };

const OFFICER_STATUSES = ["investigation_in_progress", "action_required", "resolved"];

/** Respond to a complaint, change its status, and (for administrators) assign an officer. */
export default function CaseActions({ complaint, role, onChanged }: { complaint: ComplaintDetail; role: Role; onChanged: () => void }) {
  const isOfficer = role === "extension_officer";
  const statuses = isOfficer ? OFFICER_STATUSES : [...COMPLAINT_STATUSES];

  const [status, setStatus] = useState("");
  const [note, setNote] = useState("");
  const [visible, setVisible] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");

  const [officerId, setOfficerId] = useState("");
  const [assignBusy, setAssignBusy] = useState(false);
  const [assignError, setAssignError] = useState("");
  const [assignDone, setAssignDone] = useState("");
  const officers = useLoad(
    () => (isOfficer ? Promise.resolve<Officer[]>([]) : api.get<Officer[]>(`/officer/officers?lga_id=${complaint.lga_id}`)),
    [complaint.lga_id, isOfficer],
  );

  async function submitNote(event: FormEvent) {
    event.preventDefault();
    setError("");
    setDone("");
    if (status === "rejected" && note.trim().length < 5) {
      setError("Explain why the complaint is rejected.");
      return;
    }
    setBusy(true);
    try {
      await api.patch(`/complaints/${complaint.id}/status`, {
        status: status || null,
        note: note.trim(),
        visible_to_farmer: status === "rejected" ? true : visible,
      });
      setNote("");
      setStatus("");
      setDone("Saved. The farmer has been notified.");
      onChanged();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function assign(event: FormEvent) {
    event.preventDefault();
    setAssignBusy(true);
    setAssignError("");
    setAssignDone("");
    try {
      await api.post(`/officer/complaints/${complaint.id}/assign`, { officer_id: officerId });
      setAssignDone("Officer assigned and notified.");
      onChanged();
    } catch (caught) {
      setAssignError(errorMessage(caught));
    } finally {
      setAssignBusy(false);
    }
  }

  return (
    <div className="case-actions">
      {!isOfficer && (
        <form className="action-box" onSubmit={assign}>
          <h4>Assign to an extension officer</h4>
          {officers.loading && <p className="muted">Loading officers…</p>}
          {officers.data && officers.data.length === 0 && <p className="muted">No active officers are registered for this LGA yet. Add one under Staff.</p>}
          {officers.data && officers.data.length > 0 && (
            <div className="inline-form">
              <select value={officerId} onChange={(event) => setOfficerId(event.target.value)} required aria-label="Extension officer">
                <option value="">Choose an officer</option>
                {officers.data.map((officer) => <option key={officer.officer_id} value={officer.officer_id}>{officer.full_name} ({officer.employee_number})</option>)}
              </select>
              <button className="button button-secondary" type="submit" disabled={assignBusy || !officerId}>{assignBusy ? "Assigning…" : "Assign"}</button>
            </div>
          )}
          <Alert kind="error">{assignError || officers.error}</Alert>
          <Alert kind="success">{assignDone}</Alert>
        </form>
      )}

      <form className="action-box" onSubmit={submitNote}>
        <h4>Respond or update status</h4>
        <label>Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">Keep current ({label(complaint.status)})</option>
            {statuses.map((item) => <option key={item} value={item}>{label(item)}</option>)}
          </select>
        </label>
        <label>{status === "rejected" ? "Reason for rejection (shown to the farmer)" : "Note or response"}
          <textarea value={note} onChange={(event) => setNote(event.target.value)} minLength={5} maxLength={4000} required />
        </label>
        {status !== "rejected" && (
          <label className="check-row">
            <input type="checkbox" checked={visible} onChange={(event) => setVisible(event.target.checked)} />
            Visible to the farmer (untick for an internal note)
          </label>
        )}
        <Alert kind="error">{error}</Alert>
        <Alert kind="success">{done}</Alert>
        <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Save"}</button>
      </form>
    </div>
  );
}
