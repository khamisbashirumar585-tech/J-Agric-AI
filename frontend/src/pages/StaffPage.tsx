import { FormEvent, useState } from "react";
import { KeyRound, UserPlus } from "lucide-react";
import { Alert, Modal, Spinner } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useLgas, useLoad } from "../lib/hooks";
import { ROLE_LABELS, Role } from "../lib/types";

type Staff = {
  id: string;
  full_name: string;
  phone: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  lga_name: string | null;
  employee_number: string | null;
};

const CREATABLE: Record<string, Role[]> = {
  super_admin: ["extension_officer", "lga_admin", "state_admin", "super_admin"],
  state_admin: ["extension_officer", "lga_admin"],
  lga_admin: ["extension_officer"],
};

export default function StaffPage() {
  const { user } = useAuth();
  const list = useLoad(() => api.get<Staff[]>("/staff"), []);
  const { lgas } = useLgas();
  const roles = CREATABLE[user?.role ?? ""] ?? [];
  const [form, setForm] = useState({ full_name: "", phone: "", password: "", role: roles[0] ?? "extension_officer", lga_id: "", email: "", department: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [resetFor, setResetFor] = useState<Staff | null>(null);
  const [actionError, setActionError] = useState("");

  const needsLga = form.role === "extension_officer" || form.role === "lga_admin";
  const lgaScoped = user?.role === "lga_admin";

  async function create(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setDone("");
    try {
      await api.post("/staff", {
        full_name: form.full_name,
        phone: form.phone,
        password: form.password,
        role: form.role,
        lga_id: needsLga && !lgaScoped ? form.lga_id : null,
        email: form.email || null,
        department: form.department || null,
      });
      setDone(`Account created for ${form.full_name}. Share the initial password with them privately and ask them to change it after signing in.`);
      setForm({ ...form, full_name: "", phone: "", password: "", email: "", department: "" });
      list.reload();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  async function setActive(person: Staff) {
    setActionError("");
    try {
      await api.patch(`/staff/${person.id}`, { is_active: !person.is_active });
      list.reload();
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  return (
    <section className="dashboard-page">
      <div className="dashboard-heading"><div><p className="eyebrow">Administration</p><h1>Staff accounts</h1></div></div>

      <form className="table-card form-grid" onSubmit={create}>
        <h2 className="full-width"><UserPlus size={20} aria-hidden="true" /> Add a staff member</h2>
        <label>Full name<input value={form.full_name} onChange={(event) => setForm({ ...form, full_name: event.target.value })} minLength={2} required /></label>
        <label>Phone number<input type="tel" value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} placeholder="08012345678" required /></label>
        <label>Role
          <select value={form.role} onChange={(event) => setForm({ ...form, role: event.target.value as Role })}>
            {roles.map((role) => <option key={role} value={role}>{ROLE_LABELS[role]}</option>)}
          </select>
        </label>
        {needsLga && !lgaScoped && (
          <label>Local Government Area
            <select value={form.lga_id} onChange={(event) => setForm({ ...form, lga_id: event.target.value })} required>
              <option value="">Select LGA</option>
              {lgas.map((lga) => <option key={lga.id} value={lga.id}>{lga.name}</option>)}
            </select>
          </label>
        )}
        <label>Initial password (at least 10 characters)<input type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} minLength={10} autoComplete="new-password" required /></label>
        <label>Email <span className="optional">(optional)</span><input type="email" value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
        {form.role === "extension_officer" && <label>Department <span className="optional">(optional)</span><input value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })} /></label>}
        <div className="full-width">
          <Alert kind="error">{error}</Alert>
          <Alert kind="success">{done}</Alert>
          <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
        </div>
      </form>

      <div className="table-card">
        <h2>Existing staff</h2>
        {list.loading && <Spinner />}
        <Alert kind="error">{list.error || actionError}</Alert>
        {list.data && list.data.length === 0 && <p className="muted">No staff accounts yet.</p>}
        {list.data && list.data.length > 0 && (
          <div className="responsive-table">
            <table>
              <thead><tr><th>Name</th><th>Role</th><th>Phone</th><th>LGA</th><th>Employee no.</th><th>Status</th><th /></tr></thead>
              <tbody>
                {list.data.map((person) => (
                  <tr key={person.id}>
                    <td>{person.full_name}</td><td>{ROLE_LABELS[person.role]}</td><td>{person.phone}</td><td>{person.lga_name ?? "—"}</td><td>{person.employee_number ?? "—"}</td>
                    <td>{person.is_active ? <span className="status-pill">active</span> : <span className="status-pill status-rejected">disabled</span>}</td>
                    <td className="row-actions">
                      {person.id !== user?.id && <button type="button" className="link-button" onClick={() => void setActive(person)}>{person.is_active ? "Disable" : "Enable"}</button>}
                      {person.id !== user?.id && <button type="button" className="link-button" onClick={() => setResetFor(person)}><KeyRound size={14} /> Reset password</button>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {resetFor && <ResetPassword person={resetFor} onClose={() => setResetFor(null)} />}
    </section>
  );
}

function ResetPassword({ person, onClose }: { person: Staff; onClose: () => void }) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);
  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.patch(`/staff/${person.id}`, { new_password: password });
      setDone(true);
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={`Reset password for ${person.full_name}`} onClose={onClose}>
      {done ? (
        <>
          <Alert kind="success">The password was reset. Give the new password to {person.full_name} privately.</Alert>
          <button type="button" className="button button-primary" onClick={onClose}>Done</button>
        </>
      ) : (
        <form className="form-grid" onSubmit={submit}>
          <label className="full-width">New password (at least 10 characters)<input type="password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} autoComplete="new-password" required /></label>
          <div className="full-width">
            <Alert kind="error">{error}</Alert>
            <button className="button button-primary" type="submit" disabled={busy}>{busy ? "Saving…" : "Reset password"}</button>
          </div>
        </form>
      )}
    </Modal>
  );
}
