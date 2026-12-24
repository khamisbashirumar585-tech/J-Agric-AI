export type Role = "farmer" | "extension_officer" | "lga_admin" | "state_admin" | "super_admin";

export type User = {
  id: string;
  full_name: string;
  phone: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  managed_lga_id: string | null;
};

export type Lga = { id: string; name: string; code: string };
export type Ward = { id: string; name: string };

export type Update = {
  id: string;
  status: string | null;
  note: string;
  is_visible_to_farmer: boolean;
  created_at: string;
};

export type Attachment = { id: string; file_name: string; content_type: string; file_size: number };

export type ComplaintDetail = {
  id: string;
  tracking_number: string;
  title: string;
  category: string;
  description: string;
  lga_id: string;
  lga_name: string | null;
  ward_name: string | null;
  community: string | null;
  location: string | null;
  status: string;
  rejection_reason: string | null;
  created_at: string;
  updates: Update[];
  attachments: Attachment[];
  farmer?: { farmer_number: string | null; full_name: string | null; phone: string | null; community: string | null };
  assigned_officer?: { officer_id: string; full_name: string | null; employee_number: string } | null;
  field_reports?: Array<{
    id: string;
    findings: string;
    recommendations: string;
    inspection_date: string;
    resolution_summary: string | null;
  }>;
};

export type ComplaintRow = {
  id: string;
  tracking_number: string;
  title: string;
  category: string;
  status: string;
  created_at: string;
  lga_name?: string;
};

export type Programme = {
  id: string;
  title: string;
  description: string;
  eligibility: string | null;
  application_instructions: string | null;
  opening_date: string | null;
  closing_date: string | null;
  responsible_department: string;
  official_contact: string | null;
  status: string;
  published_at: string | null;
};

export const COMPLAINT_STATUSES = [
  "submitted",
  "under_review",
  "assigned",
  "investigation_in_progress",
  "action_required",
  "resolved",
  "rejected",
] as const;

export const COMPLAINT_CATEGORIES = [
  "Fertilizer distribution",
  "Seed distribution",
  "Poor-quality inputs",
  "Delayed support",
  "Irrigation infrastructure",
  "Water shortage",
  "Damaged facility",
  "Extension service",
  "Farm infrastructure",
  "Other",
] as const;

export const ROLE_LABELS: Record<Role, string> = {
  farmer: "Farmer",
  extension_officer: "Extension officer",
  lga_admin: "LGA administrator",
  state_admin: "State administrator",
  super_admin: "Super administrator",
};

export const label = (value: string | null | undefined): string => (value ? value.replace(/_/g, " ") : "");

export function formatDate(value: string | null | undefined, withTime = false): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return withTime ? date.toLocaleString() : date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
