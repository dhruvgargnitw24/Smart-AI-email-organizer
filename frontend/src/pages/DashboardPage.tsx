import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, Calendar, CheckCircle2, Mail, Sparkles } from "lucide-react";
import { api } from "../api/client";
import type { DashboardSummary } from "../types/api";
import { formatDateTime, statusBadgeClass, urgencyBadgeClass } from "../utils/format";

interface DashboardPageProps {
  refreshSignal: number;
}

export function DashboardPage({ refreshSignal }: DashboardPageProps) {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    api
      .getDashboardSummary()
      .then((data) => {
        if (active) {
          setSummary(data);
          setError(null);
        }
      })
      .catch((err: Error) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [refreshSignal]);

  if (loading) {
    return <div className="text-sm text-slate-500">Loading dashboard overview...</div>;
  }

  if (error || !summary) {
    return (
      <div className="rounded-lg border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
        {error ?? "Unable to load dashboard summary."}
      </div>
    );
  }

  const stats = [
    {
      label: "Pending Tasks",
      value: summary.pending_tasks_count,
      sub: `${summary.completed_tasks_count} completed`,
      icon: CheckCircle2,
      color: "text-indigo-600 bg-indigo-50",
      to: "/tasks",
    },
    {
      label: "Upcoming Events",
      value: summary.upcoming_events_count,
      sub: "Confirmed schedule",
      icon: Calendar,
      color: "text-emerald-600 bg-emerald-50",
      to: "/events",
    },
    {
      label: "High-Priority Emails",
      value: summary.high_urgency_emails_count,
      sub: `${summary.total_emails} total synced`,
      icon: AlertCircle,
      color: "text-rose-600 bg-rose-50",
      to: "/inbox",
    },
    {
      label: "Pending AI Suggestions",
      value: summary.pending_suggestions_count,
      sub: `${summary.unprocessed_emails} emails unprocessed`,
      icon: Sparkles,
      color: "text-amber-600 bg-amber-50",
      to: "/suggestions",
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => {
          const Icon = s.icon;
          return (
            <Link
              key={s.label}
              to={s.to}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm hover:border-indigo-300 transition"
            >
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium text-slate-500">{s.label}</span>
                <span className={`rounded-lg p-2 ${s.color}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <div className="mt-3 text-3xl font-bold text-slate-900">{s.value}</div>
              <div className="mt-1 text-xs text-slate-500">{s.sub}</div>
            </Link>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Pending Tasks */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-slate-900">Pending Tasks</h2>
            <Link to="/tasks" className="text-xs font-medium text-indigo-600 hover:underline">
              View all
            </Link>
          </div>
          {summary.pending_tasks.length === 0 ? (
            <p className="text-sm text-slate-500">No approved pending tasks yet.</p>
          ) : (
            <ul className="space-y-3">
              {summary.pending_tasks.map((task) => (
                <li key={task.task_id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">{task.title}</span>
                    <span
                      className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium capitalize ${urgencyBadgeClass(
                        task.priority
                      )}`}
                    >
                      {task.priority}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    Deadline: {formatDateTime(task.deadline)}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* Upcoming Events */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-slate-900">Upcoming Events</h2>
            <Link to="/events" className="text-xs font-medium text-indigo-600 hover:underline">
              View all
            </Link>
          </div>
          {summary.upcoming_events.length === 0 ? (
            <p className="text-sm text-slate-500">No upcoming approved events.</p>
          ) : (
            <ul className="space-y-3">
              {summary.upcoming_events.map((ev) => (
                <li key={ev.event_id} className="rounded-lg border border-slate-100 p-3">
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-medium text-slate-900">{ev.title}</span>
                    <span
                      className={`shrink-0 rounded-full px-2 py-0.5 text-xs font-medium capitalize ${statusBadgeClass(
                        ev.status
                      )}`}
                    >
                      {ev.status}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">{formatDateTime(ev.start_time)}</div>
                  {ev.location && (
                    <div className="mt-0.5 text-xs text-slate-500 truncate">{ev.location}</div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>

        {/* High-Priority Emails */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-semibold text-slate-900">High-Priority Emails</h2>
            <Link to="/inbox" className="text-xs font-medium text-indigo-600 hover:underline">
              Open inbox
            </Link>
          </div>
          {summary.high_priority_emails.length === 0 ? (
            <p className="text-sm text-slate-500 flex items-center gap-2">
              <Mail className="h-4 w-4 text-slate-400" />
              No high-urgency emails classified yet.
            </p>
          ) : (
            <ul className="space-y-3">
              {summary.high_priority_emails.map((email) => (
                <li key={email.email_id} className="rounded-lg border border-slate-100 p-3">
                  <div className="text-sm font-medium text-slate-900 truncate">{email.subject}</div>
                  <div className="mt-0.5 text-xs text-slate-500 truncate">{email.sender}</div>
                  <div className="mt-1.5 flex items-center gap-2 text-xs">
                    {email.prediction?.category && (
                      <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                        {email.prediction.category}
                      </span>
                    )}
                    <span className="text-slate-400">{formatDateTime(email.received_at)}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
