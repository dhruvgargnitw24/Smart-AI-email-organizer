import type {
  AuthStatus,
  DashboardSummary,
  DisconnectResponse,
  EmailDetail,
  EmailListResponse,
  EmailSyncResponse,
  EventItem,
  EventUpdatePayload,
  MLStatusResponse,
  OAuthLoginResponse,
  PendingSuggestionsResponse,
  ProcessEmailResponse,
  TaskItem,
  TaskUpdatePayload,
} from "../types/api";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/$/, "");

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}`;
    try {
      const errBody = await response.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      }
    } catch {
      // Ignore JSON parse error on non-JSON error responses
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  // Auth & Gmail
  getAuthStatus: () => apiFetch<AuthStatus>("/auth/status"),
  getGoogleLoginUrl: () => apiFetch<OAuthLoginResponse>("/auth/google/login"),
  disconnectGmail: () => apiFetch<DisconnectResponse>("/auth/disconnect", { method: "POST" }),

  // Dashboard
  getDashboardSummary: () => apiFetch<DashboardSummary>("/dashboard/summary"),

  // Emails
  syncEmails: (maxResults = 25, query?: string) => {
    const params = new URLSearchParams({ max_results: String(maxResults) });
    if (query?.trim()) {
      params.set("query", query.trim());
    }
    return apiFetch<EmailSyncResponse>(`/emails/sync?${params.toString()}`, {
      method: "POST",
    });
  },
  listEmails: (limit = 50, offset = 0) =>
    apiFetch<EmailListResponse>(`/emails?limit=${limit}&offset=${offset}`),
  getEmailDetail: (emailId: number) => apiFetch<EmailDetail>(`/emails/${emailId}`),
  processEmail: (emailId: number, force = false) =>
    apiFetch<ProcessEmailResponse>(`/emails/${emailId}/process?force=${force}`, {
      method: "POST",
    }),

  // Suggestions (Human-in-the-Loop)
  getPendingSuggestions: () => apiFetch<PendingSuggestionsResponse>("/suggestions"),
  approveTaskSuggestion: (taskId: number, edits?: TaskUpdatePayload) =>
    apiFetch<TaskItem>(`/suggestions/tasks/${taskId}/approve`, {
      method: "POST",
      body: edits ? JSON.stringify(edits) : undefined,
    }),
  rejectTaskSuggestion: (taskId: number) =>
    apiFetch<TaskItem>(`/suggestions/tasks/${taskId}/reject`, { method: "POST" }),
  approveEventSuggestion: (eventId: number, edits?: EventUpdatePayload) =>
    apiFetch<EventItem>(`/suggestions/events/${eventId}/approve`, {
      method: "POST",
      body: edits ? JSON.stringify(edits) : undefined,
    }),
  rejectEventSuggestion: (eventId: number) =>
    apiFetch<EventItem>(`/suggestions/events/${eventId}/reject`, { method: "POST" }),

  // Tasks
  listTasks: (status?: string, priority?: string) => {
    const params = new URLSearchParams();
    if (status) params.set("status", status);
    if (priority) params.set("priority", priority);
    const qs = params.toString();
    return apiFetch<TaskItem[]>(`/tasks${qs ? `?${qs}` : ""}`);
  },
  updateTask: (taskId: number, payload: TaskUpdatePayload) =>
    apiFetch<TaskItem>(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  completeTask: (taskId: number) =>
    apiFetch<TaskItem>(`/tasks/${taskId}/complete`, { method: "POST" }),
  deleteTask: (taskId: number) =>
    apiFetch<void>(`/tasks/${taskId}`, { method: "DELETE" }),

  // Events
  listEvents: (status?: string, upcomingOnly = false) => {
    const params = new URLSearchParams();
    if (status) params.set("status", status);
    if (upcomingOnly) params.set("upcoming_only", "true");
    const qs = params.toString();
    return apiFetch<EventItem[]>(`/events${qs ? `?${qs}` : ""}`);
  },
  updateEvent: (eventId: number, payload: EventUpdatePayload) =>
    apiFetch<EventItem>(`/events/${eventId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteEvent: (eventId: number) =>
    apiFetch<void>(`/events/${eventId}`, { method: "DELETE" }),

  // ML Status
  getMLStatus: () => apiFetch<MLStatusResponse>("/ml/status"),
  reloadMLModels: () => apiFetch<MLStatusResponse>("/ml/reload", { method: "POST" }),
};
