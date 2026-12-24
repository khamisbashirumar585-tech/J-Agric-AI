import { FormEvent, useState } from "react";
import { Link } from "react-router-dom";
import { ClipboardList, MessageSquareText, Pencil, Plus, Sprout } from "lucide-react";
import ComplaintCase from "../components/ComplaintCase";
import ProfileFields, { ProfileValues, profilePayload } from "../components/ProfileFields";
import { Alert, Modal, Spinner, StatusPill } from "../components/ui";
import { ApiError, api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useLoad } from "../lib/hooks";
import { ComplaintDetail, ComplaintRow, formatDate, label } from "../lib/types";

type Profile = {
  farmer_number: string;
  full_name: string;
  phone: string;
  gender: string | null;
  lga_id: string;
  ward_id: string;
  lga_name: string;
  ward_name: string;
  community: string;
  farm_location: string | null;
  farming_type: string;
  farm_size: string | null;
  primary_crops: string | null;
};
type Application = { id: string; programme_id: string; programme_title: string; status: string; created_at: string };

export default function FarmerDashboardPage() {
  const { user } = useAuth();
  const profile = useLoad(async () => {
    try {
      return await api.get<Profile>("/farmers/me");
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 404) return null;
      throw caught;
    }
  }, []);
  const complaints = useLoad(() => api.get<ComplaintRow[]>("/complaints/mine"), []);
  const applications = useLoad(() => api.get<Application[]>("/programmes/applications/mine"), []);

  const [openId, setOpenId] = useState("");
  const [detail, setDetail] = useState<ComplaintDetail | null>(null);
  const [detailError, setDetailError] = useState("");
  const [editing, setEditing] = useState(false);

  async function openComplaint(id: string) {
    setOpenId(id);
    setDetail(null);
    setDetailError("");
    try {
      setDetail(await api.get<ComplaintDetail>(`/complaints/${id}`));
    } catch (caught) {
      setDetailError(errorMessage(caught));
    }
  }

  if (profile.loading) return <Spinner />;
  const me = profile.data;

  return (
    <section className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <p className="eyebrow">Farmer dashboard</p>
          <h1>Welcome, {user?.full_name.split(" ")[0]}</h1>
        </div>
        <div className="dashboard-actions">
          <Link className="button button-primary" to="/complaints/new"><Plus size={18} /> Report a problem</Link>
          <Link className="button button-secondary" to="/ai-assistant"><MessageSquareText size={18} /> Ask the AI assistant</Link>
        </div>
      </div>
      <Alert kind="error">{profile.error}</Alert>

      {!me && !profile.error && (
        <div className="table-card">
          <h2>Complete your farmer profile</h2>
          <p>We need your farm location to route complaints and programmes to the right office.</p>
          <Link className="button button-primary" to="/farmer/register">Complete registration</Link>
        </div>
      )}

      {me && (
        <div className="table-card profile-card">
          <div className="card-head">
            <h2><Sprout size={20} aria-hidden="true" /> My farmer profile</h2>
            <button type="button" className="button button-secondary" onClick={() => setEditing(true)}><Pencil size={16} /> Edit</button>
          </div>
          <dl className="case-grid">
            <div><dt>Farmer ID</dt><dd><strong>{me.farmer_number}</strong></dd></div>
            <div><dt>Phone</dt><dd>{me.phone}</dd></div>
            <div><dt>Local Government</dt><dd>{me.lga_name}</dd></div>
            <div><dt>Ward</dt><dd>{me.ward_name}</dd></div>
            <div><dt>Community</dt><dd>{me.community}</dd></div>
            <div><dt>Farming type</dt><dd>{me.farming_type}</dd></div>
            <div><dt>Farm size</dt><dd>{me.farm_size ?? "—"}</dd></div>
            <div><dt>Primary crops</dt><dd>{me.primary_crops ?? "—"}</dd></div>
          </dl>
        </div>
      )}

      <div className="table-card">
        <h2><ClipboardList size={20} aria-hidden="true" /> My complaints</h2>
        {complaints.loading && <Spinner />}
        <Alert kind="error">{complaints.error}</Alert>
        {complaints.data && complaints.data.length === 0 && (
          <p className="muted">You have not reported any problems yet. <Link to="/complaints/new">Report one now</Link>.</p>
        )}
        {complaints.data && complaints.data.length > 0 && (
          <div className="responsive-table">
            <table>
              <thead><tr><th>Tracking number</th><th>Title</th><th>Category</th><th>Status</th><th>Submitted</th><th /></tr></thead>
              <tbody>
                {complaints.data.map((item) => (
                  <tr key={item.id}>
                    <td>{item.tracking_number}</td>
                    <td>{item.title}</td>
                    <td>{item.category}</td>
                    <td><StatusPill status={item.status} /></td>
                    <td>{formatDate(item.created_at)}</td>
                    <td><button type="button" className="link-button" onClick={() => void openComplaint(item.id)}>View</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      <div className="table-card">
        <h2>My programme applications</h2>
        {applications.loading && <Spinner />}
        {applications.data && applications.data.length === 0 && <p className="muted">No applications yet. <Link to="/programmes">Browse programmes</Link>.</p>}
        {applications.data && applications.data.length > 0 && (
          <ul className="plain-list">
            {applications.data.map((item) => (
              <li key={item.id}><strong>{item.programme_title}</strong> <StatusPill status={item.status} /> <small>{formatDate(item.created_at)}</small></li>
            ))}
          </ul>
        )}
      </div>

      {openId && (
        <Modal title="Complaint details" onClose={() => setOpenId("")}>
          {!detail && !detailError && <Spinner />}
          <Alert kind="error">{detailError}</Alert>
          {detail && <ComplaintCase complaint={detail} />}
        </Modal>
      )}
      {editing && me && (
        <Modal title="Edit farm profile" onClose={() => setEditing(false)}>
          <ProfileEditor
            initial={me}
            onSaved={() => { setEditing(false); profile.reload(); }}
          />
        </Modal>
      )}
      <p className="muted">Status key: {["submitted", "under_review", "assigned", "investigation_in_progress", "action_required", "resolved", "rejected"].map(label).join(" · ")}</p>
    </section>
  );
}

function ProfileEditor({ initial, onSaved }: { initial: Profile; onSaved: () => void }) {
  const [values, setValues] = useState<ProfileValues>({
    gender: initial.gender ?? "",
    lga_id: initial.lga_id,
    ward_id: initial.ward_id,
    community: initial.community,
    farm_location: initial.farm_location ?? "",
    farming_type: initial.farming_type,
    farm_size: initial.farm_size ?? "",
    primary_crops: initial.primary_crops ?? "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api.put("/farmers/me", profilePayload(values));
      onSaved();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="registration-form" onSubmit={save}>
      <ProfileFields values={values} onChange={setValues} />
      <Alert kind="error">{error}</Alert>
      <button className="button button-primary registration-submit" type="submit" disabled={busy || !values.ward_id}>{busy ? "Saving…" : "Save changes"}</button>
    </form>
  );
}
