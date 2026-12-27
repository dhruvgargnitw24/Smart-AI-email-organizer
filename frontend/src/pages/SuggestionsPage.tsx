import { useEffect, useState } from "react";
import { Check, Pencil, Sparkles, X } from "lucide-react";
import { api } from "../api/client";
import type { EventItem, TaskItem, TaskPriority } from "../types/api";
import {
  formatDateTime,
  fromDatetimeLocalValue,
  toDatetimeLocalValue,
  urgencyBadgeClass,
} from "../utils/format";

interface SuggestionsPageProps {
  refreshSignal: number;
  onReviewed: () => void;
}

export function SuggestionsPage({ refreshSignal, onReviewed }: SuggestionsPageProps) {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Task edit state
  const [editingTaskId, setEditingTaskId] = useState<number | null>(null);
  const [taskTitle, setTaskTitle] = useState("");
  const [taskDeadline, setTaskDeadline] = useState("");
  const [taskPriority, setTaskPriority] = useState<TaskPriority>("medium");

  // Event edit state
  const [editingEventId, setEditingEventId] = useState<number | null>(null);
  const [eventTitle, setEventTitle] = useState("");
  const [eventStart, setEventStart] = useState("");
  const [eventLocation, setEventLocation] = useState("");
  const [eventLink, setEventLink] = useState("");

  const loadSuggestions = () => {
    setLoading(true);
    api
      .getPendingSuggestions()
      .then((res) => {
        setTasks(res.tasks);
        setEvents(res.events);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadSuggestions();
  }, [refreshSignal]);

  const approveTask = async (taskId: number, withEdits = false) => {
    try {
      await api.approveTaskSuggestion(
        taskId,
        withEdits
          ? {
              title: taskTitle.trim(),
              deadline: fromDatetimeLocalValue(taskDeadline),
              priority: taskPriority,
            }
          : undefined
      );
      setEditingTaskId(null);
      loadSuggestions();
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to approve task.");
    }
  };

  const rejectTask = async (taskId: number) => {
    try {
      await api.rejectTaskSuggestion(taskId);
      loadSuggestions();
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reject task.");
    }
  };

  const approveEvent = async (eventId: number, withEdits = false) => {
    try {
      await api.approveEventSuggestion(
        eventId,
        withEdits
          ? {
              title: eventTitle.trim(),
              start_time: fromDatetimeLocalValue(eventStart),
              location: eventLocation.trim() || null,
              meeting_link: eventLink.trim() || null,
            }
          : undefined
      );
      setEditingEventId(null);
      loadSuggestions();
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to approve event.");
    }
  };

  const rejectEvent = async (eventId: number) => {
    try {
      await api.rejectEventSuggestion(eventId);
      loadSuggestions();
      onReviewed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reject event.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Review AI Suggestions</h2>
        <p className="text-xs text-slate-500">
          Approve, edit, or reject extracted items before they become confirmed tasks or events.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading pending suggestions...</div>
      ) : tasks.length === 0 && events.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-slate-500">
          <Sparkles className="mx-auto h-8 w-8 text-indigo-400 mb-2" />
          <p className="text-sm font-medium text-slate-700">All caught up!</p>
          <p className="text-xs text-slate-500 mt-1">
            No pending AI suggestions awaiting your review.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Task Suggestions */}
          {tasks.length > 0 && (
            <section className="space-y-3">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Suggested Tasks ({tasks.length})
              </h3>
              {tasks.map((task) => {
                const isEditing = editingTaskId === task.task_id;
                return (
                  <div
                    key={task.task_id}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                  >
                    {isEditing ? (
                      <div className="space-y-3">
                        <input
                          type="text"
                          value={taskTitle}
                          onChange={(e) => setTaskTitle(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                        />
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <input
                            type="datetime-local"
                            value={taskDeadline}
                            onChange={(e) => setTaskDeadline(e.target.value)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                          />
                          <select
                            value={taskPriority}
                            onChange={(e) => setTaskPriority(e.target.value as TaskPriority)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                          >
                            <option value="high">High</option>
                            <option value="medium">Medium</option>
                            <option value="low">Low</option>
                          </select>
                        </div>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void approveTask(task.task_id, true)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <Check className="h-3.5 w-3.5" /> Save & Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingTaskId(null)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700"
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-start justify-between gap-4">
                        <div className="space-y-1">
                          <div className="flex items-center gap-2">
                            <span className="text-sm font-semibold text-slate-900">
                              {task.title}
                            </span>
                            <span
                              className={`rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${urgencyBadgeClass(
                                task.priority
                              )}`}
                            >
                              {task.priority}
                            </span>
                          </div>
                          <p className="text-xs text-slate-500">
                            Deadline: {formatDateTime(task.deadline)}
                            {task.source_email && (
                              <span>
                                {" "}
                                · From email: &ldquo;{task.source_email.subject}&rdquo;
                              </span>
                            )}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => void approveTask(task.task_id, false)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <Check className="h-3.5 w-3.5" /> Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingTaskId(task.task_id);
                              setTaskTitle(task.title);
                              setTaskDeadline(toDatetimeLocalValue(task.deadline));
                              setTaskPriority(task.priority);
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Pencil className="h-3.5 w-3.5" /> Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => void rejectTask(task.task_id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                          >
                            <X className="h-3.5 w-3.5" /> Reject
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
          )}

          {/* Event Suggestions */}
          {events.length > 0 && (
            <section className="space-y-3">
              <h3 className="text-sm font-semibold uppercase tracking-wider text-slate-500">
                Suggested Events ({events.length})
              </h3>
              {events.map((ev) => {
                const isEditing = editingEventId === ev.event_id;
                return (
                  <div
                    key={ev.event_id}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
                  >
                    {isEditing ? (
                      <div className="space-y-3">
                        <input
                          type="text"
                          value={eventTitle}
                          onChange={(e) => setEventTitle(e.target.value)}
                          className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                        />
                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                          <input
                            type="datetime-local"
                            value={eventStart}
                            onChange={(e) => setEventStart(e.target.value)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                          />
                          <input
                            type="text"
                            placeholder="Location"
                            value={eventLocation}
                            onChange={(e) => setEventLocation(e.target.value)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                          />
                          <input
                            type="url"
                            placeholder="Meeting link"
                            value={eventLink}
                            onChange={(e) => setEventLink(e.target.value)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                          />
                        </div>
                        <div className="flex gap-2">
                          <button
                            type="button"
                            onClick={() => void approveEvent(ev.event_id, true)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <Check className="h-3.5 w-3.5" /> Save & Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingEventId(null)}
                            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700"
                          >
                            Cancel
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="flex flex-wrap items-start justify-between gap-4">
                        <div className="space-y-1">
                          <div className="text-sm font-semibold text-slate-900">{ev.title}</div>
                          <p className="text-xs text-slate-500">
                            When: {formatDateTime(ev.start_time)}
                            {ev.location ? ` · Location: ${ev.location}` : ""}
                            {ev.source_email
                              ? ` · From email: "${ev.source_email.subject}"`
                              : ""}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => void approveEvent(ev.event_id, false)}
                            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                          >
                            <Check className="h-3.5 w-3.5" /> Approve
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditingEventId(ev.event_id);
                              setEventTitle(ev.title);
                              setEventStart(toDatetimeLocalValue(ev.start_time));
                              setEventLocation(ev.location ?? "");
                              setEventLink(ev.meeting_link ?? "");
                            }}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                          >
                            <Pencil className="h-3.5 w-3.5" /> Edit
                          </button>
                          <button
                            type="button"
                            onClick={() => void rejectEvent(ev.event_id)}
                            className="inline-flex items-center gap-1 rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-medium text-rose-700 hover:bg-rose-50"
                          >
                            <X className="h-3.5 w-3.5" /> Reject
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </section>
          )}
        </div>
      )}
    </div>
  );
}
