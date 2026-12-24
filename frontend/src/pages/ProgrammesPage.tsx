import { useEffect, useState } from "react";
import { CalendarDays, Megaphone, Phone } from "lucide-react";
import { Link } from "react-router-dom";
import { Alert } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import type { Programme } from "../lib/types";

export default function ProgrammesPage() {
  const { user } = useAuth();
  const [programmes, setProgrammes] = useState<Programme[]>([]);
  const [loadingList, setLoadingList] = useState(true);
  const [selected, setSelected] = useState<Programme | null>(null);
  const [applicationData, setApplicationData] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    api.publicGet<Programme[]>("/programmes/public")
      .then(setProgrammes)
      .catch(() => setError("Published programmes could not be loaded."))
      .finally(() => setLoadingList(false));
  }, []);

  async function apply(event: React.FormEvent) {
    event.preventDefault();
    if (!selected) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      await api.post(`/programmes/${selected.id}/applications`, { application_data: applicationData || null });
      setNotice("Your application was submitted successfully.");
    } catch (caught) {
      setError(errorMessage(caught, "Application could not be submitted."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <section className="programmes-page">
      <header className="programme-heading">
        <div>
          <p className="eyebrow">Government programmes</p>
          <h1>Agricultural programmes</h1>
          <p>Only currently published programmes from authorized administrators appear here.</p>
        </div>
        <span className="programme-count">{programmes.length} active</span>
      </header>

      <Alert kind="error">{error}</Alert>
      <Alert kind="success">{notice}</Alert>

      <div className="programme-layout">
        <div className="programme-list">
          {programmes.map((programme) => (
            <button
              type="button"
              key={programme.id}
              className={`programme-card ${selected?.id === programme.id ? "active" : ""}`}
              onClick={() => { setSelected(programme); setNotice(""); setError(""); }}
            >
              <span className="programme-icon"><Megaphone size={20} /></span>
              <div>
                <small>{programme.responsible_department}</small>
                <strong>{programme.title}</strong>
                <p>{programme.description}</p>
              </div>
            </button>
          ))}
          {loadingList && <p className="inline-loading" role="status">Loading…</p>}
          {!loadingList && !programmes.length && !error && (
            <div className="empty-state"><Megaphone size={30} /><p>No published programmes are currently available.</p></div>
          )}
        </div>

        <aside className="programme-detail">
          {selected ? (
            <>
              <p className="eyebrow">Official programme</p>
              <h2>{selected.title}</h2>
              <p>{selected.description}</p>
              {selected.eligibility && <><h3>Eligibility</h3><p>{selected.eligibility}</p></>}
              {selected.application_instructions && <><h3>Application instructions</h3><p>{selected.application_instructions}</p></>}
              <div className="programme-dates">
                {selected.opening_date && <span><CalendarDays size={16} /> Opens {selected.opening_date}</span>}
                {selected.closing_date && <span><CalendarDays size={16} /> Closes {selected.closing_date}</span>}
                {selected.official_contact && <span><Phone size={16} /> {selected.official_contact}</span>}
              </div>
              {user?.role === "farmer" ? (
                <form className="programme-application" onSubmit={apply}>
                  <label htmlFor="application-data">Application note <span className="optional">(optional)</span></label>
                  <textarea id="application-data" value={applicationData} onChange={(event) => setApplicationData(event.target.value)} maxLength={4000} />
                  <button className="button button-primary" type="submit" disabled={loading}>
                    {loading ? "Submitting..." : "Apply"}
                  </button>
                </form>
              ) : !user ? (
                <p className="muted"><Link to="/login" state={{ from: "/programmes" }}>Sign in</Link> or <Link to="/farmer/register">register</Link> as a farmer to apply.</p>
              ) : null}
            </>
          ) : (
            <div className="empty-state programme-empty"><Megaphone size={32} /><p>Select a programme to view its details.</p></div>
          )}
        </aside>
      </div>
    </section>
  );
}
