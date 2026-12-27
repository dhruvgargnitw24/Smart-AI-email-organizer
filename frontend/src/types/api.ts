export interface AuthStatus {
  connected: boolean;
  user_id: number | null;
  name: string | null;
  email: string | null;
  last_synced_at: string | null;
}

export interface OAuthLoginResponse {
  authorization_url: string;
  state: string;
}

export interface DisconnectResponse {
  disconnected: boolean;
  message: string;
}

export interface EmailPrediction {
  category: string | null;
  category_confidence: number | null;
  urgency: string | null;
  urgency_confidence: number | null;
  reply_required: string | null;
  reply_confidence: number | null;
  predicted_at: string;
}

export interface EmailSummary {
  email_id: number;
  user_id: number;
  gmail_message_id: string;
  thread_id: string;
  sender: string;
  subject: string;
  received_at: string;
  processed_at: string | null;
  prediction: EmailPrediction | null;
}

export interface EmailDetail extends EmailSummary {
  body: string;
  created_at: string;
}

export interface EmailListResponse {
  items: EmailSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface EmailSyncResponse {
  user_id: number;
  fetched: number;
  new_emails: number;
  skipped_duplicates: number;
  queued_for_processing: number;
  synced_at: string;
}

export interface ProcessEmailResponse {
  email_id: number;
  already_processed: boolean;
  ml_models_loaded: number;
  llm_executed: boolean;
  tasks_affected: number;
  events_affected: number;
  processed_at: string | null;
}

export interface SourceEmailBrief {
  email_id: number;
  subject: string;
  sender: string;
  thread_id: string;
  received_at: string;
}

export interface HistoryEntry {
  history_id: number;
  entity_type: string;
  task_id: number | null;
  event_id: number | null;
  source_email_id: number | null;
  change_type: string;
  old_value: Record<string, unknown> | null;
  new_value: Record<string, unknown> | null;
  changed_at: string;
}

export type TaskPriority = "high" | "medium" | "low";
export type TaskStatus = "pending" | "in_progress" | "completed" | "cancelled";
export type EventStatus = "confirmed" | "postponed" | "rescheduled" | "cancelled" | "tentative";

export interface TaskItem {
  task_id: number;
  source_email_id: number;
  title: string;
  description: string | null;
  deadline: string | null;
  priority: TaskPriority;
  status: TaskStatus;
  review_status: "pending" | "approved" | "rejected";
  created_at: string;
  updated_at: string;
  source_email: SourceEmailBrief | null;
}

export interface TaskDetail extends TaskItem {
  history_entries: HistoryEntry[];
}

export interface TaskUpdatePayload {
  title?: string;
  description?: string | null;
  deadline?: string | null;
  priority?: TaskPriority;
  status?: TaskStatus;
}

export interface EventItem {
  event_id: number;
  source_email_id: number;
  title: string;
  start_time: string | null;
  end_time: string | null;
  location: string | null;
  meeting_link: string | null;
  status: EventStatus;
  review_status: "pending" | "approved" | "rejected";
  created_at: string;
  updated_at: string;
  source_email: SourceEmailBrief | null;
}

export interface EventDetail extends EventItem {
  history_entries: HistoryEntry[];
}

export interface EventUpdatePayload {
  title?: string;
  start_time?: string | null;
  end_time?: string | null;
  location?: string | null;
  meeting_link?: string | null;
  status?: EventStatus;
}

export interface PendingSuggestionsResponse {
  tasks: TaskItem[];
  events: EventItem[];
  total_pending: number;
}

export interface DashboardSummary {
  total_emails: number;
  unprocessed_emails: number;
  high_urgency_emails_count: number;
  pending_suggestions_count: number;
  pending_tasks_count: number;
  completed_tasks_count: number;
  upcoming_events_count: number;
  pending_tasks: TaskItem[];
  upcoming_events: EventItem[];
  high_priority_emails: EmailSummary[];
}

export interface MLArtifactStatus {
  task: string;
  artifact_filename: string;
  artifact_path: string;
  loaded: boolean;
  expected_labels: string[];
  error: string | null;
}

export interface MLStatusResponse {
  artifacts_dir: string;
  tokenizer_loaded: boolean;
  tokenizer_error: string | null;
  models: MLArtifactStatus[];
}
