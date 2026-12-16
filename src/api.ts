export type RemotePreference = "any" | "remote" | "hybrid" | "on-site";
export type ApplicationStatus =
  | "saved"
  | "applied"
  | "interview"
  | "offer"
  | "rejected"
  | "withdrawn";

export interface StudentProfile {
  id: number;
  degree: string;
  field_of_study: string;
  graduation_year: number | null;
  skills: string[];
  experience: string;
  preferred_roles: string[];
  locations: string[];
  remote_preference: RemotePreference;
  weekly_availability_hours: number | null;
  work_authorization: string | null;
  updated_at: string;
}

export type ProfileInput = Omit<StudentProfile, "id" | "updated_at">;

export interface Job {
  id: number;
  source: string;
  external_id: string;
  title: string;
  company: string;
  description: string;
  location: string;
  work_mode: string;
  employment_type: string;
  salary: string | null;
  requirements: string[];
  deadline: string | null;
  original_url: string;
  application_url: string;
  state: string;
  is_fictional: boolean;
  fetched_at: string;
  student_fit: { category: string; label: string; relevant: boolean; reason: string; degree_completed: boolean };
  description_scope: string | null;
  company_type: "startup" | "established" | "unknown";
}

export interface ApplicationRecord {
  id: number;
  job_id: number;
  status: ApplicationStatus;
  notes: string;
  applied_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface TrackedJob {
  application: ApplicationRecord;
  job: Job;
}

export interface FeedStatus {
  sources: { name: string; url: string; last_success?: string; error?: string | null; count?: number; refresh_interval_hours?: number }[];
  refresh_interval_hours: number;
  background_refresh?: boolean;
}

export interface OpeningNotification {
  id: number; job_id: number; title: string; company: string; source: string; location: string;
  created_at: string; read: boolean; url: string;
}
export interface NotificationInbox { unread_count: number; total_count: number; items: OpeningNotification[] }

export interface Workspace {
  display_name: string; onboarded: boolean; guide_status: "new" | "skipped" | "completed"; avatar: string; avatar_color: "forest" | "indigo" | "amber" | "rose";
  company_priority: "startups" | "established" | "both"; company_overrides: Record<string, "startup" | "established" | "unknown">;
  ai_provider: "rules" | "compatible" | "external_agent"; ai_base_url: string; ai_model: string;
  automatic_enabled: boolean; automatic_mode: "prepare" | "live"; batch_limit: number; connector_url: string;
  ai_ready: boolean; ai_key_present: boolean; connector_configured: boolean; status_sync_configured: boolean;
  career_goals: string; agent_client?: string | null;
}

export interface ApplicationItem {
  id: number; kind: "submission" | "manual"; job_id: number; title: string; company: string; location: string;
  url: string; status: string; transport_status: string; notes: string; created_at: string;
  reference: string | null; message: string; events: { status: string; at: string; source: string }[];
  tailoring: { method: string; audit: Record<string, { included: number; available: number }> } | null;
  tailored_resume: Record<string, unknown> | null;
}

async function checkedResponse(url: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(url, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });

  if (response.status === 428) window.dispatchEvent(new Event("ai-setup-required"));
  if (!response.ok) {
    const detail = await response.json().catch(() => null);
    const message =
      typeof detail?.detail === "string"
        ? detail.detail
        : Array.isArray(detail?.detail)
          ? detail.detail.map((item: { loc?: string[]; msg?: string }) => `${item.loc?.slice(1).join(".") || "Input"}: ${item.msg || "Invalid value"}`).join("; ")
          : `Request failed (${response.status}).`;
    throw new Error(message);
  }

  return response;
}

export async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await checkedResponse(url, init);
  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function downloadFile(url: string, filename: string, init?: RequestInit) {
  const response = await checkedResponse(url, init);
  const blobUrl = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = blobUrl; link.download = filename; link.click();
  window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000);
}

export const api = {
  getWorkspace: () => request<Workspace>("/api/workspace"),
  saveGuideProgress: (status: "skipped" | "completed") => request<Workspace>("/api/workspace/guide", { method: "PATCH", body: JSON.stringify({ status }) }),
  saveWorkspace: (data: Workspace) => request<Workspace>("/api/workspace", { method: "PUT", body: JSON.stringify(data) }),
  getDashboard: () => request<ApplicationItem[]>("/api/application-dashboard"),
  getNotifications: (limit = 50) => request<NotificationInbox>(`/api/notifications?limit=${limit}`),
  readNotification: (id: number) => request(`/api/notifications/${id}/read`, { method: "PATCH" }),
  readAllNotifications: () => request("/api/notifications/read-all", { method: "POST" }),
  getFeedStatus: () => request<FeedStatus>("/api/job-feeds"),
  refreshFeeds: () => request<FeedStatus>("/api/job-feeds/refresh", { method: "POST" }),
  getProfile: () => request<StudentProfile>("/api/profile"),
  saveProfile: (profile: ProfileInput) =>
    request<StudentProfile>("/api/profile", {
      method: "PUT",
      body: JSON.stringify(profile),
    }),
  getJobs: (filters: { q: string; location: string; workMode: string; type: string; stage?: string; opportunity?: string; source?: string }) => {
    const params = new URLSearchParams();
    if (filters.q) params.set("q", filters.q);
    if (filters.location) params.set("location", filters.location);
    if (filters.workMode) params.set("work_mode", filters.workMode);
    if (filters.type) params.set("employment_type", filters.type);
    if (filters.stage) params.set("student_stage", filters.stage);
    if (filters.opportunity) params.set("opportunity", filters.opportunity);
    if (filters.source) params.set("source", filters.source);
    return request<Job[]>(`/api/jobs?${params.toString()}`);
  },
  getApplications: () => request<TrackedJob[]>("/api/applications"),
  saveJob: (jobId: number) =>
    request<ApplicationRecord>(`/api/jobs/${jobId}/applications`, {
      method: "POST",
      body: JSON.stringify({ status: "saved", notes: "" }),
    }),
  updateApplication: (
    applicationId: number,
    status: ApplicationStatus,
    notes: string,
  ) =>
    request<ApplicationRecord>(`/api/applications/${applicationId}`, {
      method: "PATCH",
      body: JSON.stringify({ status, notes }),
    }),
  deleteApplication: (applicationId: number) =>
    request<void>(`/api/applications/${applicationId}`, { method: "DELETE" }),
};
