import { useState } from "react";
import { FileText, Image as ImageIcon } from "lucide-react";
import { ApiError, errorMessage, openFile } from "../lib/api";
import { ComplaintDetail, formatBytes, formatDate, label } from "../lib/types";
import { Alert, StatusPill } from "./ui";

export function Timeline({ updates, showVisibility = false }: { updates: ComplaintDetail["updates"]; showVisibility?: boolean }) {
  if (!updates.length) return <p className="muted">No updates yet.</p>;
  return (
    <ol className="timeline">
      {updates.map((item) => (
        <li key={item.id}>
          <span className="timeline-dot" aria-hidden="true" />
          <div>
            <div className="timeline-head">
              {item.status && <StatusPill status={item.status} />}
              <small>{formatDate(item.created_at, true)}</small>
              {showVisibility && !item.is_visible_to_farmer && <small className="private-tag">Internal note</small>}
            </div>
            <p>{item.note}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}

export function Attachments({ complaint }: { complaint: ComplaintDetail }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  if (!complaint.attachments.length) return <p className="muted">No attachments.</p>;

  async function open(id: string) {
    setError("");
    setBusy(id);
    try {
      await openFile(`/complaints/${complaint.id}/attachments/${id}`);
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : errorMessage(caught, "The file could not be opened."));
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <ul className="attachment-list">
        {complaint.attachments.map((file) => (
          <li key={file.id}>
            <button type="button" onClick={() => void open(file.id)} disabled={busy === file.id}>
              {file.content_type === "application/pdf" ? <FileText size={18} /> : <ImageIcon size={18} />}
              <span>{file.file_name}</span>
              <small>{formatBytes(file.file_size)}</small>
            </button>
          </li>
        ))}
      </ul>
      <Alert kind="error">{error}</Alert>
    </>
  );
}

/** Read-only case file shared by the farmer dashboard, officer portal and administrators. */
export default function ComplaintCase({ complaint, staff = false }: { complaint: ComplaintDetail; staff?: boolean }) {
  return (
    <div className="case-file">
      <div className="case-meta">
        <StatusPill status={complaint.status} />
        <small>{complaint.tracking_number}</small>
        <small>Submitted {formatDate(complaint.created_at)}</small>
      </div>
      <h3>{complaint.title}</h3>
      <dl className="case-grid">
        <div><dt>Category</dt><dd>{complaint.category}</dd></div>
        <div><dt>Local Government</dt><dd>{complaint.lga_name ?? "—"}</dd></div>
        <div><dt>Ward</dt><dd>{complaint.ward_name ?? "—"}</dd></div>
        <div><dt>Community</dt><dd>{complaint.community ?? "—"}</dd></div>
        {complaint.location && <div className="wide"><dt>Location</dt><dd>{complaint.location}</dd></div>}
      </dl>
      <p className="case-description">{complaint.description}</p>
      {complaint.rejection_reason && <Alert kind="error">Reason given: {complaint.rejection_reason}</Alert>}

      {staff && complaint.farmer && (
        <section className="case-section">
          <h4>Farmer</h4>
          <p>
            {complaint.farmer.full_name ?? "—"} · {complaint.farmer.farmer_number ?? "—"}
            <br />
            {complaint.farmer.phone ? <a href={`tel:${complaint.farmer.phone}`}>{complaint.farmer.phone}</a> : "No phone on file"}
            {complaint.farmer.community ? ` · ${complaint.farmer.community}` : ""}
          </p>
        </section>
      )}
      {staff && (
        <section className="case-section">
          <h4>Assigned officer</h4>
          <p>{complaint.assigned_officer ? `${complaint.assigned_officer.full_name ?? "Officer"} (${complaint.assigned_officer.employee_number})` : "Not assigned yet."}</p>
        </section>
      )}

      <section className="case-section">
        <h4>Attachments</h4>
        <Attachments complaint={complaint} />
      </section>

      {staff && complaint.field_reports && complaint.field_reports.length > 0 && (
        <section className="case-section">
          <h4>Field reports</h4>
          {complaint.field_reports.map((report) => (
            <article className="report-card" key={report.id}>
              <small>Inspected {formatDate(report.inspection_date)}</small>
              <p><strong>Findings:</strong> {report.findings}</p>
              <p><strong>Recommendations:</strong> {report.recommendations}</p>
              {report.resolution_summary && <p><strong>Resolution:</strong> {report.resolution_summary}</p>}
            </article>
          ))}
        </section>
      )}

      <section className="case-section">
        <h4>History</h4>
        <Timeline updates={complaint.updates} showVisibility={staff} />
      </section>
      <p className="muted print-hide">Status: {label(complaint.status)}</p>
    </div>
  );
}
