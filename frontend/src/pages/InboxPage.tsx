import { useEffect, useState } from "react";
import { Cpu, MailOpen } from "lucide-react";
import { api } from "../api/client";
import type { EmailDetail, EmailSummary } from "../types/api";
import { formatConfidence, formatDateTime, urgencyBadgeClass } from "../utils/format";

interface InboxPageProps {
  refreshSignal: number;
  onProcessed: () => void;
}

export function InboxPage({ refreshSignal, onProcessed }: InboxPageProps) {
  const [emails, setEmails] = useState<EmailSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [selected, setSelected] = useState<EmailDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [detailLoading, setDetailLoading] = useState(false);
  const [processingId, setProcessingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadEmails = () => {
    setLoading(true);
    api
      .listEmails(50, 0)
      .then((res) => {
        setEmails(res.items);
        setTotal(res.total);
        setError(null);
      })
      .catch((err: Error) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    loadEmails();
  }, [refreshSignal]);

  const openEmail = (emailId: number) => {
    setDetailLoading(true);
    api
      .getEmailDetail(emailId)
      .then((detail) => setSelected(detail))
      .catch((err: Error) => setError(err.message))
      .finally(() => setDetailLoading(false));
  };

  const runProcessing = async (emailId: number) => {
    setProcessingId(emailId);
    setError(null);
    try {
      await api.processEmail(emailId, false);
      loadEmails();
      openEmail(emailId);
      onProcessed();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to process email.");
    } finally {
      setProcessingId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">Synchronized Inbox</h2>
          <p className="text-xs text-slate-500">{total} message(s) stored in PostgreSQL</p>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Email List */}
        <div className="lg:col-span-5 rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
          {loading ? (
            <div className="p-6 text-sm text-slate-500">Loading emails...</div>
          ) : emails.length === 0 ? (
            <div className="p-6 text-sm text-slate-500">
              No synchronized emails yet. Connect Gmail in Settings and click Sync Gmail.
            </div>
          ) : (
            <ul className="divide-y divide-slate-100 max-h-[70vh] overflow-y-auto">
              {emails.map((email) => {
                const isSelected = selected?.email_id === email.email_id;
                return (
                  <li key={email.email_id}>
                    <button
                      type="button"
                      onClick={() => openEmail(email.email_id)}
                      className={`w-full text-left p-4 hover:bg-slate-50 transition ${
                        isSelected ? "bg-indigo-50/70" : ""
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-sm font-semibold text-slate-900 line-clamp-1">
                          {email.subject || "(No Subject)"}
                        </span>
                        {email.prediction?.urgency && (
                          <span
                            className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium ${urgencyBadgeClass(
                              email.prediction.urgency
                            )}`}
                          >
                            {email.prediction.urgency}
                          </span>
                        )}
                      </div>
                      <div className="mt-1 text-xs text-slate-600 truncate">{email.sender}</div>
                      <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                        {email.prediction?.category && (
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                            {email.prediction.category}
                          </span>
                        )}
                        <span className="text-slate-400">{formatDateTime(email.received_at)}</span>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </div>

        {/* Email Inspector */}
        <div className="lg:col-span-7 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
          {detailLoading ? (
            <div className="text-sm text-slate-500">Loading message...</div>
          ) : !selected ? (
            <div className="flex flex-col items-center justify-center py-16 text-center text-slate-400">
              <MailOpen className="h-10 w-10 mb-2" />
              <p className="text-sm">Select an email to inspect its body and AI predictions.</p>
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                <div>
                  <h3 className="text-lg font-semibold text-slate-900">{selected.subject}</h3>
                  <p className="mt-1 text-sm text-slate-600">From: {selected.sender}</p>
                  <p className="mt-0.5 text-xs text-slate-400">
                    Received: {formatDateTime(selected.received_at)} · Thread: {selected.thread_id}
                  </p>
                </div>

                {!selected.processed_at && (
                  <button
                    type="button"
                    disabled={processingId === selected.email_id}
                    onClick={() => void runProcessing(selected.email_id)}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    <Cpu className="h-3.5 w-3.5" />
                    {processingId === selected.email_id ? "Analyzing..." : "Run AI Analysis"}
                  </button>
                )}
              </div>

              {selected.prediction && (
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 rounded-lg bg-slate-50 p-3 text-xs">
                  <div>
                    <span className="text-slate-500">Category</span>
                    <div className="mt-0.5 font-semibold text-slate-900">
                      {selected.prediction.category ?? "N/A"}{" "}
                      <span className="text-slate-500 font-normal">
                        {formatConfidence(selected.prediction.category_confidence)}
                      </span>
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Urgency</span>
                    <div className="mt-0.5 font-semibold text-slate-900">
                      {selected.prediction.urgency ?? "N/A"}{" "}
                      <span className="text-slate-500 font-normal">
                        {formatConfidence(selected.prediction.urgency_confidence)}
                      </span>
                    </div>
                  </div>
                  <div>
                    <span className="text-slate-500">Reply Required</span>
                    <div className="mt-0.5 font-semibold text-slate-900">
                      {selected.prediction.reply_required ?? "N/A"}{" "}
                      <span className="text-slate-500 font-normal">
                        {formatConfidence(selected.prediction.reply_confidence)}
                      </span>
                    </div>
                  </div>
                </div>
              )}

              <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-800 max-h-[45vh] overflow-y-auto">
                {selected.body || "(Empty email body)"}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
