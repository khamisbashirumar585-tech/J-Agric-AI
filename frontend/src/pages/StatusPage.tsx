import { useEffect, useState } from "react";
import { API_CONFIGURED, API_URL, API_URL_STORAGE_KEY, NOT_CONFIGURED_MESSAGE } from "../lib/api";

type Check = { label: string; ok: boolean | null; detail: string };

async function probe(path: string): Promise<Check> {
  const label = path === "/health" ? "API is running" : path === "/ready" ? "Database is connected" : "Location data is loaded";
  try {
    const response = await fetch(`${API_URL}${path}`);
    if (!response.ok) return { label, ok: false, detail: `The server answered with status ${response.status}.` };
    if (path === "/locations/lgas") {
      const data = (await response.json()) as unknown[];
      return { label, ok: data.length > 0, detail: `${data.length} local governments found.` };
    }
    return { label, ok: true, detail: "OK" };
  } catch {
    return {
      label,
      ok: false,
      detail:
        "The browser could not reach the API. Either the address is wrong, the API is still starting (free hosting can take a minute), or ALLOWED_ORIGINS on the API does not exactly match this website's address.",
    };
  }
}

export default function StatusPage() {
  const [checks, setChecks] = useState<Check[] | null>(null);
  const [address, setAddress] = useState(API_URL);

  function saveAddress(value: string) {
    try {
      if (value.trim()) localStorage.setItem(API_URL_STORAGE_KEY, value.trim().replace(/\/+$/, ""));
      else localStorage.removeItem(API_URL_STORAGE_KEY);
    } catch {
      // storage blocked: nothing we can do
    }
    window.location.reload();
  }

  useEffect(() => {
    if (!API_CONFIGURED) return;
    let cancelled = false;
    Promise.all(["/health", "/ready", "/locations/lgas"].map(probe)).then((result) => {
      if (!cancelled) setChecks(result);
    });
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <section className="registration-page">
      <div className="registration-card tracking-card">
        <p className="eyebrow">System check</p>
        <h1>Is the website connected?</h1>
        <p><strong>Website address:</strong> {window.location.origin}</p>
        <p><strong>API address:</strong> {API_CONFIGURED ? API_URL : "not set"}</p>
        <form
          onSubmit={(event) => { event.preventDefault(); saveAddress(address); }}
          style={{ display: "grid", gap: 8, margin: "16px 0" }}
        >
          <label htmlFor="api-address"><strong>Set the API address on this device</strong></label>
          <input
            id="api-address"
            type="url"
            inputMode="url"
            placeholder="https://your-api.onrender.com"
            value={address}
            onChange={(event) => setAddress(event.target.value)}
          />
          <div style={{ display: "flex", gap: 8 }}>
            <button type="submit" className="button button-primary">Save and re-check</button>
            <button type="button" className="button button-secondary" onClick={() => saveAddress("")}>Clear</button>
          </div>
        </form>
        {!API_CONFIGURED && <div className="form-message form-error" role="alert">{NOT_CONFIGURED_MESSAGE}</div>}
        {API_CONFIGURED && !checks && <p>Checking…</p>}
        {checks && (
          <ul style={{ listStyle: "none", padding: 0, display: "grid", gap: 12 }}>
            {checks.map((check) => (
              <li key={check.label} className={`form-message ${check.ok ? "form-success" : "form-error"}`}>
                <strong>{check.ok ? "✓" : "✗"} {check.label}</strong>
                <div>{check.detail}</div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
