import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { ClipboardList, Download, FileCheck2, Printer, Search, Sprout, Users } from "lucide-react";
import CaseActions from "../components/CaseActions";
import ComplaintCase from "../components/ComplaintCase";
import { Alert, Modal, Pager, Spinner, StatusPill } from "../components/ui";
import { api, downloadFile, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useLoad } from "../lib/hooks";
import { COMPLAINT_CATEGORIES, COMPLAINT_STATUSES, ComplaintDetail, ComplaintRow, formatDate, label } from "../lib/types";

type Summary = {
  scope: string;
  lga_name: string | null;
  registered_farmers: number;
  complaints: number;
  pending_complaints: number;
  investigations: number;
  resolved_complaints: number;
  extension_officers: number;
  complaints_by_category: Record<string, number>;
  complaints_by_status: Record<string, number>;
};
type Metrics = {
  resolution_rate_percent: number;
  average_resolution_days: number;
  active_programmes: number;
  complaints_by_lga: Record<string, number>;
  monthly: Array<{ month: string; submitted: number; resolved: number }>;
};
type FarmerRow = {
  id: string;
  farmer_number: string;
  full_name: string;
  phone: string;
  lga_name: string;
  ward_name: string;
  community: string;
  farming_type: string;
  primary_crops: string | null;
  registered_at: string;
};
type LgaRow = { lga_id: string; lga_name: string; is_active: boolean; farmers: number; complaints: number; resolved: number };

const GREEN = "#27783b";
const LIGHT = "#9cc8a7";
const PAGE = 20;
type Tab = "overview" | "complaints" | "farmers" | "lgas";

function toPairs(record: Record<string, number> | undefined, limit = 12) {
  return Object.entries(record ?? {}).slice(0, limit).map(([name, value]) => ({ name: label(name), value }));
}

export default function AdministrationPage({ mode }: { mode: "lga" | "state" }) {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");

  const range = `${dateFrom ? `date_from=${dateFrom}&` : ""}${dateTo ? `date_to=${dateTo}&` : ""}`;
  const summary = useLoad(() => api.get<Summary>("/administration/summary"), []);
  const metrics = useLoad(() => api.get<Metrics>(`/reports/metrics?${range}`), [range]);

  const [exportError, setExportError] = useState("");
  async function exportCsv() {
    setExportError("");
    try {
      await downloadFile(`/reports/complaints.csv?${range}`, "jagric-complaints.csv");
    } catch (caught) {
      setExportError(errorMessage(caught));
    }
  }

  const tabs: Array<[Tab, string]> = [["overview", "Overview"], ["complaints", "Complaints"], ["farmers", "Farmers"]];
  if (mode === "state") tabs.push(["lgas", "Local governments"]);
  const s = summary.data;

  return (
    <section className="dashboard-page">
      <div className="dashboard-heading">
        <div>
          <p className="eyebrow">{mode === "state" ? "State administration" : "LGA administration"}</p>
          <h1>{s?.lga_name ? `${s.lga_name} dashboard` : mode === "state" ? "State agriculture dashboard" : "LGA dashboard"}</h1>
          <p className="muted">Signed in as {user?.full_name}</p>
        </div>
        <div className="dashboard-actions print-hide">
          <button type="button" className="button button-secondary" onClick={() => void exportCsv()}><Download size={18} /> Export CSV</button>
          <button type="button" className="button button-secondary" onClick={() => window.print()}><Printer size={18} /> Print / save PDF</button>
        </div>
      </div>
      <Alert kind="error">{exportError}</Alert>

      <div className="filter-bar print-hide">
        <label>From <input type="date" value={dateFrom} max={dateTo || undefined} onChange={(event) => setDateFrom(event.target.value)} /></label>
        <label>To <input type="date" value={dateTo} min={dateFrom || undefined} onChange={(event) => setDateTo(event.target.value)} /></label>
        {(dateFrom || dateTo) && <button type="button" className="link-button" onClick={() => { setDateFrom(""); setDateTo(""); }}>Clear dates</button>}
        <small className="muted">Dates apply to the charts, report figures and CSV export.</small>
      </div>

      <div className="tabs print-hide" role="tablist">
        {tabs.map(([id, text]) => (
          <button key={id} type="button" role="tab" aria-selected={tab === id} className={tab === id ? "active" : ""} onClick={() => setTab(id)}>{text}</button>
        ))}
      </div>

      {tab === "overview" && (
        <>
          {summary.loading && <Spinner />}
          <Alert kind="error">{summary.error || metrics.error}</Alert>
          {s && (
            <div className="metric-grid">
              <Metric icon={<Users size={20} />} text="Registered farmers" value={s.registered_farmers} />
              <Metric icon={<ClipboardList size={20} />} text="Total complaints" value={s.complaints} />
              <Metric icon={<FileCheck2 size={20} />} text="Pending" value={s.pending_complaints} />
              <Metric icon={<Search size={20} />} text="Under investigation" value={s.investigations} />
              <Metric icon={<FileCheck2 size={20} />} text="Resolved" value={s.resolved_complaints} />
              <Metric icon={<Sprout size={20} />} text="Extension officers" value={s.extension_officers} />
              {metrics.data && <Metric icon={<FileCheck2 size={20} />} text="Resolution rate" value={`${metrics.data.resolution_rate_percent}%`} />}
              {metrics.data && <Metric icon={<ClipboardList size={20} />} text="Avg. days to resolve" value={metrics.data.average_resolution_days} />}
            </div>
          )}
          {s && s.complaints === 0 && <p className="muted">No complaints have been submitted yet, so the charts below are empty.</p>}
          <div className="dashboard-grid">
            <ChartCard title="Complaints by category" data={toPairs(s?.complaints_by_category)} />
            <ChartCard title="Complaints by status" data={toPairs(s?.complaints_by_status)} />
          </div>
          <div className="dashboard-grid">
            <div className="chart-card">
              <h2>Submitted and resolved by month</h2>
              {metrics.data && metrics.data.monthly.length > 0 ? (
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={metrics.data.monthly}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e3ebe5" />
                    <XAxis dataKey="month" />
                    <YAxis allowDecimals={false} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="submitted" name="Submitted" fill={GREEN} radius={[4, 4, 0, 0]} />
                    <Bar dataKey="resolved" name="Resolved" fill={LIGHT} radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              ) : <p className="muted">No data for this period.</p>}
            </div>
            {mode === "state" && <ChartCard title="Complaints by Local Government" data={toPairs(metrics.data?.complaints_by_lga, 15)} />}
          </div>
        </>
      )}

      {tab === "complaints" && <ComplaintsTab dateFrom={dateFrom} dateTo={dateTo} onChanged={() => { summary.reload(); metrics.reload(); }} />}
      {tab === "farmers" && <FarmersTab mode={mode} />}
      {tab === "lgas" && mode === "state" && <LgasTab />}
    </section>
  );
}

function Metric({ icon, text, value }: { icon: React.ReactNode; text: string; value: number | string }) {
  return <div className="metric-card"><span aria-hidden="true">{icon}</span><div><small>{text}</small><strong>{value}</strong></div></div>;
}

function ChartCard({ title, data }: { title: string; data: Array<{ name: string; value: number }> }) {
  return (
    <div className="chart-card">
      <h2>{title}</h2>
      {data.length === 0 ? <p className="muted">No data yet.</p> : (
        <ResponsiveContainer width="100%" height={Math.max(220, data.length * 34)}>
          <BarChart data={data} layout="vertical" margin={{ left: 8, right: 16 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e3ebe5" horizontal={false} />
            <XAxis type="number" allowDecimals={false} />
            <YAxis type="category" dataKey="name" width={150} tick={{ fontSize: 12 }} />
            <Tooltip />
            <Bar dataKey="value" name="Complaints" fill={GREEN} radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}

function useDebounced(value: string, delay = 350) {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delay);
    return () => window.clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

function ComplaintsTab({ dateFrom, dateTo, onChanged }: { dateFrom: string; dateTo: string; onChanged: () => void }) {
  const { user } = useAuth();
  const [status, setStatus] = useState("");
  const [category, setCategory] = useState("");
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const search = useDebounced(q);
  const query = [
    status && `status=${status}`,
    category && `category=${encodeURIComponent(category)}`,
    search && `q=${encodeURIComponent(search)}`,
    dateFrom && `date_from=${dateFrom}`,
    dateTo && `date_to=${dateTo}`,
    `limit=${PAGE}`,
    `offset=${offset}`,
  ].filter(Boolean).join("&");
  useEffect(() => setOffset(0), [status, category, search, dateFrom, dateTo]);
  const list = useLoad(() => api.getPage<ComplaintRow>(`/administration/complaints?${query}`), [query]);

  const [openId, setOpenId] = useState("");
  const detail = useLoad(() => (openId ? api.get<ComplaintDetail>(`/complaints/${openId}`) : Promise.resolve(null)), [openId]);

  return (
    <>
      <div className="filter-bar print-hide">
        <label>Search <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Tracking number or title" /></label>
        <label>Status
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option value="">All</option>
            {COMPLAINT_STATUSES.map((item) => <option key={item} value={item}>{label(item)}</option>)}
          </select>
        </label>
        <label>Category
          <select value={category} onChange={(event) => setCategory(event.target.value)}>
            <option value="">All</option>
            {COMPLAINT_CATEGORIES.map((item) => <option key={item}>{item}</option>)}
          </select>
        </label>
      </div>
      <div className="table-card">
        <h2>Complaints</h2>
        {list.loading && <Spinner />}
        <Alert kind="error">{list.error}</Alert>
        {list.data && list.data.items.length === 0 && <p className="muted">No complaints match these filters.</p>}
        {list.data && list.data.items.length > 0 && (
          <div className="responsive-table">
            <table>
              <thead><tr><th>Tracking number</th><th>Title</th><th>Category</th><th>LGA</th><th>Status</th><th>Submitted</th><th className="print-hide" /></tr></thead>
              <tbody>
                {list.data.items.map((item) => (
                  <tr key={item.id}>
                    <td>{item.tracking_number}</td><td>{item.title}</td><td>{item.category}</td><td>{item.lga_name}</td>
                    <td><StatusPill status={item.status} /></td><td>{formatDate(item.created_at)}</td>
                    <td className="print-hide"><button type="button" className="link-button" onClick={() => setOpenId(item.id)}>Open</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {list.data && <Pager total={list.data.total} limit={PAGE} offset={offset} onChange={setOffset} />}
      </div>

      {openId && (
        <Modal title="Complaint case file" onClose={() => setOpenId("")}>
          {detail.loading && !detail.data && <Spinner />}
          <Alert kind="error">{detail.error}</Alert>
          {detail.data && user && (
            <>
              <ComplaintCase complaint={detail.data} staff />
              <CaseActions complaint={detail.data} role={user.role} onChanged={() => { detail.reload(); list.reload(); onChanged(); }} />
            </>
          )}
        </Modal>
      )}
    </>
  );
}

function FarmersTab({ mode }: { mode: "lga" | "state" }) {
  const [q, setQ] = useState("");
  const [offset, setOffset] = useState(0);
  const search = useDebounced(q);
  useEffect(() => setOffset(0), [search]);
  const list = useLoad(
    () => api.getPage<FarmerRow>(`/administration/farmers?${search ? `q=${encodeURIComponent(search)}&` : ""}limit=${PAGE}&offset=${offset}`),
    [search, offset],
  );
  return (
    <div className="table-card">
      <h2>Registered farmers</h2>
      <div className="filter-bar print-hide">
        <label>Search <input value={q} onChange={(event) => setQ(event.target.value)} placeholder="Name, phone or farmer ID" /></label>
      </div>
      {list.loading && <Spinner />}
      <Alert kind="error">{list.error}</Alert>
      {list.data && list.data.items.length === 0 && <p className="muted">No farmers found.</p>}
      {list.data && list.data.items.length > 0 && (
        <div className="responsive-table">
          <table>
            <thead><tr><th>Farmer ID</th><th>Name</th><th>Phone</th>{mode === "state" && <th>LGA</th>}<th>Ward</th><th>Community</th><th>Farming</th><th>Crops</th><th>Registered</th></tr></thead>
            <tbody>
              {list.data.items.map((item) => (
                <tr key={item.id}>
                  <td>{item.farmer_number}</td><td>{item.full_name}</td><td><a href={`tel:${item.phone}`}>{item.phone}</a></td>
                  {mode === "state" && <td>{item.lga_name}</td>}
                  <td>{item.ward_name}</td><td>{item.community}</td><td>{item.farming_type}</td><td>{item.primary_crops ?? "—"}</td><td>{formatDate(item.registered_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {list.data && <Pager total={list.data.total} limit={PAGE} offset={offset} onChange={setOffset} />}
    </div>
  );
}

function LgasTab() {
  const list = useLoad(() => api.get<LgaRow[]>("/administration/lgas"), []);
  const [error, setError] = useState("");
  async function toggle(row: LgaRow) {
    setError("");
    try {
      await api.patch(`/administration/lgas/${row.lga_id}`, { is_active: !row.is_active });
      list.reload();
    } catch (caught) {
      setError(errorMessage(caught));
    }
  }
  return (
    <div className="table-card">
      <h2>Local Government Areas</h2>
      <p className="muted">Only active LGAs can be chosen by farmers and receive complaints. Switch an LGA on when its agricultural office joins the platform.</p>
      {list.loading && <Spinner />}
      <Alert kind="error">{error || list.error}</Alert>
      {list.data && (
        <div className="responsive-table">
          <table>
            <thead><tr><th>LGA</th><th>Farmers</th><th>Complaints</th><th>Resolved</th><th>Status</th><th /></tr></thead>
            <tbody>
              {list.data.map((row) => (
                <tr key={row.lga_id}>
                  <td>{row.lga_name}</td><td>{row.farmers}</td><td>{row.complaints}</td><td>{row.resolved}</td>
                  <td>{row.is_active ? <span className="status-pill">active</span> : <span className="status-pill status-rejected">inactive</span>}</td>
                  <td><button type="button" className="link-button" onClick={() => void toggle(row)}>{row.is_active ? "Deactivate" : "Activate"}</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
