import { useEffect, useState } from "react";
import { Calendar, Check, ExternalLink, MapPin, Pencil, Trash2, X } from "lucide-react";
import { api } from "../api/client";
import type { EventItem, EventStatus } from "../types/api";
import {
  formatDateTime,
  fromDatetimeLocalValue,
  statusBadgeClass,
  toDatetimeLocalValue,
} from "../utils/format";

interface EventsPageProps {
  refreshSignal: number;
  onChanged: () => void;
}

export function EventsPage({ refreshSignal, onChanged }: EventsPageProps) {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [upcomingOnly, setUpcomingOnly] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editStart, setEditStart] = useState("");
  const [editEnd, setEditEnd] = useState("");
  const [editLocation, setEditLocation] = useState("");
  const [editLink, setEditLink] = useState("");
  const [editStatus, setEditStatus] = useState<EventStatus>("confirmed");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadEvents = () => {
    setLoading(true);
    api
      .listEvents(undefined, upcomingOnly)
      .then((data) => {
        setEvents(data);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadEvents();
  }, [upcomingOnly, refreshSignal]);

  const startEdit = (ev: EventItem) => {
    setEditingId(ev.event_id);
    setEditTitle(ev.title);
    setEditStart(toDatetimeLocalValue(ev.start_time));
    setEditEnd(toDatetimeLocalValue(ev.end_time));
    setEditLocation(ev.location ?? "");
    setEditLink(ev.meeting_link ?? "");
    setEditStatus(ev.status);
  };

  const saveEdit = async (eventId: number) => {
    try {
      await api.updateEvent(eventId, {
        title: editTitle.trim(),
        start_time: fromDatetimeLocalValue(editStart),
        end_time: fromDatetimeLocalValue(editEnd),
        location: editLocation.trim() || null,
        meeting_link: editLink.trim() || null,
        status: editStatus,
      });
      setEditingId(null);
      loadEvents();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update event.");
    }
  };

  const handleDelete = async (eventId: number) => {
    try {
      await api.deleteEvent(eventId);
      loadEvents();
      onChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete event.");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Confirmed Events</h2>
          <p className="text-xs text-slate-500">
            Meetings, interviews, and scheduled events approved by you.
          </p>
        </div>

        <label className="inline-flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={upcomingOnly}
            onChange={(e) => setUpcomingOnly(e.target.checked)}
            className="rounded border-slate-300 text-indigo-600"
          />
          Upcoming only
        </label>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="text-sm text-slate-500">Loading events...</div>
      ) : events.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          No approved events found.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {events.map((ev) => {
            const isEditing = editingId === ev.event_id;
            return (
              <div
                key={ev.event_id}
                className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"
              >
                {isEditing ? (
                  <div className="space-y-3">
                    <input
                      type="text"
                      value={editTitle}
                      onChange={(e) => setEditTitle(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      <input
                        type="datetime-local"
                        value={editStart}
                        onChange={(e) => setEditStart(e.target.value)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                      <input
                        type="datetime-local"
                        value={editEnd}
                        onChange={(e) => setEditEnd(e.target.value)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                      />
                    </div>
                    <input
                      type="text"
                      placeholder="Location"
                      value={editLocation}
                      onChange={(e) => setEditLocation(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <input
                      type="url"
                      placeholder="Meeting link"
                      value={editLink}
                      onChange={(e) => setEditLink(e.target.value)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    />
                    <select
                      value={editStatus}
                      onChange={(e) => setEditStatus(e.target.value as EventStatus)}
                      className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                    >
                      <option value="confirmed">Confirmed</option>
                      <option value="rescheduled">Rescheduled</option>
                      <option value="postponed">Postponed</option>
                      <option value="tentative">Tentative</option>
                      <option value="cancelled">Cancelled</option>
                    </select>
                    <div className="flex gap-2">
                      <button
                        type="button"
                        onClick={() => void saveEdit(ev.event_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700"
                      >
                        <Check className="h-3.5 w-3.5" /> Save
                      </button>
                      <button
                        type="button"
                        onClick={() => setEditingId(null)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700"
                      >
                        <X className="h-3.5 w-3.5" /> Cancel
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="space-y-2.5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-base font-semibold text-slate-900">{ev.title}</h3>
                        <span
                          className={`mt-1 inline-block rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ${statusBadgeClass(
                            ev.status
                          )}`}
                        >
                          {ev.status}
                        </span>
                      </div>
                      <div className="flex gap-1.5">
                        <button
                          type="button"
                          onClick={() => startEdit(ev)}
                          className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                          title="Edit event"
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(ev.event_id)}
                          className="rounded-lg border border-slate-200 p-1.5 text-rose-600 hover:bg-rose-50"
                          title="Delete event"
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    <div className="space-y-1 text-xs text-slate-600">
                      <div className="flex items-center gap-2">
                        <Calendar className="h-3.5 w-3.5 text-slate-400" />
                        <span>
                          {ev.status === "postponed" && !ev.start_time
                            ? "Postponed (new date TBD)"
                            : formatDateTime(ev.start_time)}
                          {ev.end_time ? ` – ${formatDateTime(ev.end_time)}` : ""}
                        </span>
                      </div>
                      {ev.location && (
                        <div className="flex items-center gap-2">
                          <MapPin className="h-3.5 w-3.5 text-slate-400" />
                          <span>{ev.location}</span>
                        </div>
                      )}
                      {ev.meeting_link && (
                        <a
                          href={ev.meeting_link}
                          target="_blank"
                          rel="noreferrer"
                          className="inline-flex items-center gap-1 text-indigo-600 hover:underline pt-1"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                          Join Meeting
                        </a>
                      )}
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
