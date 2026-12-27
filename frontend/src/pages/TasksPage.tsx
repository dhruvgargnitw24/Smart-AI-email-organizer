import { useEffect, useState } from "react";
import { Check, Pencil, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import type { TaskItem, TaskPriority, TaskStatus } from "../types/api";
import {
  formatDateTime,
  fromDatetimeLocalValue,
  statusBadgeClass,
  toDatetimeLocalValue,
  urgencyBadgeClass,
} from "../utils/format";

interface TasksPageProps {
  refreshSignal: number;
  onChanged: () => void;
}

export function TasksPage({ refreshSignal, onChanged }: TasksPageProps) {
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [priorityFilter, setPriorityFilter] = useState<string>("");
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDeadline, setEditDeadline] = useState("");
  const [editPriority, setEditPriority] = useState<TaskPriority>("medium");
  const [editStatus, setEditStatus] = useState<TaskStatus>("pending");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTasks = () => {
    setLoading(true);
    api
      .listTasks(statusFilter || undefined, priorityFilter || undefined)
      .then((data) => {
        setTasks(data);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadTasks();
  }, [statusFilter, priorityFilter, refreshSignal]);

  const startEdit = (task: TaskItem) => {
    setEditingId(task.task_id);
    setEditTitle(task.title);
    setEditDeadline(toDatetimeLocalValue(task.deadline));
    setEditPriority(task.priority);
    setEditStatus(task.status);
  };

  const saveEdit = async (taskId: number) => {
    try {
      await api.updateTask(taskId, {
        title: editTitle.trim(),
        deadline: fromDatetimeLocalValue(editDeadline),
        priority: editPriority,
        status: editStatus,
      });
      setEditingId(null);
      loadTasks();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update task.");
    }
  };

  const handleComplete = async (taskId: number) => {
    try {
      await api.completeTask(taskId);
      loadTasks();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to complete task.");
    }
  };

  const handleDelete = async (taskId: number) => {
    try {
      await api.deleteTask(taskId);
      loadTasks();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete task.");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Confirmed Tasks</h2>
          <p className="text-xs text-slate-500">Only human-approved tasks appear here.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="">All Statuses</option>
            <option value="pending">Pending</option>
            <option value="in_progress">In Progress</option>
            <option value="completed">Completed</option>
            <option value="cancelled">Cancelled</option>
          </select>

          <select
            value={priorityFilter}
            onChange={(e) => setPriorityFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700"
          >
            <option value="">All Priorities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading tasks...</div>
      ) : tasks.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No approved tasks match your filters. Check Review Suggestions to approve AI-extracted
          tasks.
        </div>
      ) : (
        <div className="space-y-3">
          {tasks.map((task) => {
            const isEditing = editingId === task.task_id;
            return (
              <div
                key={task.task_id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"
              >
                {isEditing ? (
                  <div className="space-y-3">
                    <input
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                      <input
                        type="datetime-local"
                        value={editDeadline}
                        onChange={(e) => setEditDeadline(e.target.value)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                      <select
                        value={editPriority}
                        onChange={(e) => setEditPriority(e.target.value as TaskPriority)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      >
                        <option value="high">High</option>
                        <option value="medium">Medium</option>
                        <option value="low">Low</option>
                      </select>
                      <select
                        value={editStatus}
                        onChange={(e) => setEditStatus(e.target.value as TaskStatus)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      >
                        <option value="pending">Pending</option>
                        <option value="in_progress">In Progress</option>
                        <option value="completed">Completed</option>
                        <option value="cancelled">Cancelled</option>
                      </select>
                    </div>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void saveEdit(task.task_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                      >
                        <Check className="h-3.5 w-3.5" /> Save
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <X className="h-3.5 w-3.5" /> Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="text-sm font-semibold text-slate-900">{task.title}</h3>
                        <span
                          className={`rounded-full border px-2 py-0.5 text-[11px] font-medium capitalize ${urgencyBadgeClass(
                            task.priority
                          )}`}
                        >
                          {task.priority}
                        </span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${statusBadgeClass(
                            task.status
                          )}`}
                        >
                          {task.status.replace("_", " ")}
                        </span>
                      </div>
                      {task.description && (
                        <p className="text-xs text-slate-600">{task.description}</p>
                      )}
                      <div className="text-xs text-slate-500">
                        Deadline: {formatDateTime(task.deadline)}
                        {task.source_email && (
                          <span> · Source: {task.source_email.subject}</span>
                        )}
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {task.status !== "completed" && (
                        <button
                          type="button"
                          onClick={() => void handleComplete(task.task_id)}
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white hover:bg-emerald-700"
                        >
                          <Check className="h-3.5 w-3.5" /> Complete
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => startEdit(task)}
                        className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                        title="Edit task"
                      >
                        <Pencil className="h-3.5 w-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDelete(task.task_id)}
                        className="rounded-lg border border-slate-200 p-1.5 text-rose-600 hover:bg-rose-50"
                        title="Delete task"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
