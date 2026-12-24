import { useState } from "react";
import { Bell, CheckCheck } from "lucide-react";
import { Alert, Spinner } from "../components/ui";
import { api, errorMessage } from "../lib/api";
import { useLoad } from "../lib/hooks";
import { formatDate } from "../lib/types";

type Notification = {
  id: string;
  title: string;
  message: string;
  read_at: string | null;
  created_at: string;
};

export default function NotificationsPage() {
  const { data, loading, error, reload } = useLoad(() => api.get<Notification[]>("/notifications"), []);
  const [actionError, setActionError] = useState("");

  async function markRead(id: string) {
    setActionError("");
    try {
      await api.patch(`/notifications/${id}/read`);
      reload();
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  async function markAll() {
    setActionError("");
    try {
      await api.post("/notifications/read-all");
      reload();
    } catch (caught) {
      setActionError(errorMessage(caught));
    }
  }

  const unread = data?.filter((item) => !item.read_at).length ?? 0;

  return (
    <section className="notifications-page">
      <div className="notifications-heading">
        <div><p className="eyebrow">Updates</p><h1>Notifications</h1></div>
        {unread > 0 && <button type="button" className="button button-secondary" onClick={() => void markAll()}><CheckCheck size={18} /> Mark all as read</button>}
      </div>
      {loading && <Spinner />}
      <Alert kind="error">{error || actionError}</Alert>
      {data && data.length === 0 && <div className="empty-state"><Bell size={30} aria-hidden="true" /><p>You have no notifications yet.</p></div>}
      <div className="notification-list">
        {data?.map((item) => (
          <article className={`notification-card ${item.read_at ? "read" : ""}`} key={item.id}>
            <span className="notification-icon"><Bell size={18} aria-hidden="true" /></span>
            <div>
              <strong>{item.title}</strong>
              <p>{item.message}</p>
              <small>{formatDate(item.created_at, true)}</small>
            </div>
            {!item.read_at && <button type="button" className="link-button" onClick={() => void markRead(item.id)}>Mark read</button>}
          </article>
        ))}
      </div>
    </section>
  );
}
