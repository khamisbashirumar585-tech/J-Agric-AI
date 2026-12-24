import { FormEvent, useEffect, useState } from "react";
import { CheckCircle2, ClipboardCheck, Copy, Paperclip, X } from "lucide-react";
import { Link } from "react-router-dom";
import { Alert, SignInPrompt, Spinner } from "../components/ui";
import { ApiError, api, errorMessage } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useLgas, useWards } from "../lib/hooks";
import { COMPLAINT_CATEGORIES, formatBytes } from "../lib/types";

const MAX_FILES = 5;
const MAX_BYTES = 5 * 1024 * 1024;
const ACCEPTED = ["image/jpeg", "image/png", "image/webp", "application/pdf"];

type Submitted = { id: string; tracking_number: string; failedFiles: string[] };

export default function ComplaintPage() {
  const { user, loading: authLoading } = useAuth();
  const { lgas } = useLgas();
  const [form, setForm] = useState({ title: "", category: "", description: "", lga_id: "", ward_id: "", community: "", location: "" });
  const [files, setFiles] = useState<File[]>([]);
  const [fileError, setFileError] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Submitted | null>(null);
  const [copied, setCopied] = useState(false);
  const [noProfile, setNoProfile] = useState(false);
  const { wards } = useWards(form.lga_id);

  // Pre-fill the place from the farmer's profile so most people only describe the problem.
  useEffect(() => {
    if (user?.role !== "farmer") return;
    api.get<{ lga_id: string; ward_id: string; community: string }>("/farmers/me")
      .then((profile) => setForm((current) => ({ ...current, lga_id: profile.lga_id, ward_id: profile.ward_id, community: profile.community })))
      .catch((caught) => {
        if (caught instanceof ApiError && caught.status === 404) setNoProfile(true);
      });
  }, [user]);

  const set = (field: keyof typeof form, value: string) =>
    setForm((current) => ({ ...current, [field]: value, ...(field === "lga_id" ? { ward_id: "" } : {}) }));

  function addFiles(selected: FileList | null) {
    setFileError("");
    if (!selected) return;
    const next = [...files];
    for (const file of Array.from(selected)) {
      if (!ACCEPTED.includes(file.type)) {
        setFileError(`"${file.name}" is not a JPG, PNG, WEBP or PDF file.`);
        continue;
      }
      if (file.size > MAX_BYTES) {
        setFileError(`"${file.name}" is larger than 5 MB.`);
        continue;
      }
      if (next.length >= MAX_FILES) {
        setFileError(`You can attach at most ${MAX_FILES} files.`);
        break;
      }
      next.push(file);
    }
    setFiles(next);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await api.post<{ id: string; tracking_number: string }>("/complaints", {
        title: form.title,
        category: form.category,
        description: form.description,
        lga_id: form.lga_id,
        ward_id: form.ward_id || null,
        community: form.community || null,
        location: form.location || null,
      });
      const failedFiles: string[] = [];
      for (const file of files) {
        try {
          await api.upload(`/complaints/${created.id}/attachments`, file);
        } catch {
          failedFiles.push(file.name);
        }
      }
      setResult({ id: created.id, tracking_number: created.tracking_number, failedFiles });
    } catch (caught) {
      setError(errorMessage(caught, "The complaint could not be submitted."));
    } finally {
      setBusy(false);
    }
  }

  async function copy(text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard may be unavailable; the number is shown on screen anyway */
    }
  }

  if (authLoading) return <Spinner />;
  if (!user) return <SignInPrompt message="Sign in with your farmer account to report a problem. Your complaint is linked to your profile so you can follow its progress." />;
  if (user.role !== "farmer") {
    return <section className="notice-page"><div className="notice-card"><h1>Farmers only</h1><p>Complaints are submitted by registered farmers. Staff manage them from their dashboard.</p></div></section>;
  }
  if (noProfile) {
    return (
      <section className="notice-page"><div className="notice-card">
        <h1>Finish your registration first</h1>
        <p>We need your farm location to send the complaint to the right Local Government office.</p>
        <Link className="button button-primary" to="/farmer/register">Complete registration</Link>
      </div></section>
    );
  }

  if (result) {
    return (
      <section className="notice-page">
        <div className="notice-card">
          <CheckCircle2 size={44} className="success-icon" aria-hidden="true" />
          <h1>Complaint submitted</h1>
          <p>Keep this tracking number. You can use it to check progress at any time.</p>
          <p className="tracking-number" aria-live="polite">{result.tracking_number}</p>
          <button type="button" className="button button-secondary" onClick={() => void copy(result.tracking_number)}>
            <Copy size={16} /> {copied ? "Copied" : "Copy number"}
          </button>
          {result.failedFiles.length > 0 && (
            <Alert kind="error">These files could not be attached: {result.failedFiles.join(", ")}. Your complaint itself was received.</Alert>
          )}
          <div className="hero-actions">
            <Link className="button button-primary" to="/dashboard">View my complaints</Link>
            <button type="button" className="button button-secondary" onClick={() => { setResult(null); setFiles([]); setForm((c) => ({ ...c, title: "", category: "", description: "", location: "" })); }}>Report another problem</button>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="registration-page">
      <div className="registration-card">
        <div className="registration-heading">
          <span className="stage-icon"><ClipboardCheck size={28} /></span>
          <div><p className="eyebrow">Complaints</p><h1>Report an agricultural problem</h1></div>
        </div>
        <form className="registration-form" onSubmit={handleSubmit}>
          <fieldset>
            <legend>What happened?</legend>
            <div className="form-grid">
              <label className="full-width">Title
                <input value={form.title} onChange={(event) => set("title", event.target.value)} minLength={5} maxLength={200} placeholder="Short summary, e.g. Fertilizer not delivered" required />
              </label>
              <label className="full-width">Category
                <select value={form.category} onChange={(event) => set("category", event.target.value)} required>
                  <option value="">Select a category</option>
                  {COMPLAINT_CATEGORIES.map((category) => <option key={category}>{category}</option>)}
                </select>
              </label>
              <label className="full-width">Description (at least 20 characters)
                <textarea value={form.description} onChange={(event) => set("description", event.target.value)} minLength={20} maxLength={5000} required />
              </label>
            </div>
          </fieldset>

          <fieldset>
            <legend>Where?</legend>
            <div className="form-grid">
              <label>Local Government Area
                <select value={form.lga_id} onChange={(event) => set("lga_id", event.target.value)} required>
                  <option value="">Select LGA</option>
                  {lgas.map((lga) => <option value={lga.id} key={lga.id}>{lga.name}</option>)}
                </select>
              </label>
              <label>Ward
                <select value={form.ward_id} onChange={(event) => set("ward_id", event.target.value)} disabled={!wards.length}>
                  <option value="">{wards.length ? "Select ward" : "Select LGA first"}</option>
                  {wards.map((ward) => <option value={ward.id} key={ward.id}>{ward.name}</option>)}
                </select>
              </label>
              <label>Community <span className="optional">(optional)</span>
                <input value={form.community} onChange={(event) => set("community", event.target.value)} />
              </label>
              <label>Exact location <span className="optional">(optional)</span>
                <input value={form.location} onChange={(event) => set("location", event.target.value)} placeholder="Landmark or farm description" />
              </label>
            </div>
          </fieldset>

          <fieldset>
            <legend>Photos or documents <span className="optional">(optional)</span></legend>
            <label className="file-drop">
              <Paperclip size={18} aria-hidden="true" />
              <span>Choose files (JPG, PNG, WEBP or PDF · up to {MAX_FILES} files · 5 MB each)</span>
              <input type="file" accept={ACCEPTED.join(",")} multiple onChange={(event) => { addFiles(event.target.files); event.target.value = ""; }} />
            </label>
            {files.length > 0 && (
              <ul className="attachment-list">
                {files.map((file, index) => (
                  <li key={`${file.name}-${index}`}>
                    <span className="file-chip">
                      <Paperclip size={16} /> {file.name} <small>{formatBytes(file.size)}</small>
                      <button type="button" aria-label={`Remove ${file.name}`} onClick={() => setFiles(files.filter((_, i) => i !== index))}><X size={14} /></button>
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <Alert kind="error">{fileError}</Alert>
          </fieldset>

          <Alert kind="error">{error}</Alert>
          <button className="button button-primary registration-submit" type="submit" disabled={busy || !form.lga_id}>
            {busy ? "Submitting…" : "Submit complaint"}
          </button>
        </form>
      </div>
    </section>
  );
}
