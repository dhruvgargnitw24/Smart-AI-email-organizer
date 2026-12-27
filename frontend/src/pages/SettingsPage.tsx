import { useEffect, useState } from "react";
import { Cpu, Link2, RefreshCw, Unlink } from "lucide-react";
import { api } from "../api/client";
import type { AuthStatus, EmailSyncResponse, MLStatusResponse } from "../types/api";
import { formatDateTime } from "../utils/format";

interface SettingsPageProps {
  authStatus: AuthStatus | null;
  onAuthChanged: () => void;
  onSynced: () => void;
}

export function SettingsPage({ authStatus, onAuthChanged, onSynced }: SettingsPageProps) {
  const [maxResults, setMaxResults] = useState(25);
  const [query, setQuery] = useState("");
  const [syncing, setSyncing] = useState(false);
  const [syncResult, setSyncResult] = useState<EmailSyncResponse | null>(null);
  const [mlStatus, setMlStatus] = useState<MLStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadMLStatus = () => {
    api
      .getMLStatus()
      .then(setMlStatus)
      .catch((err: Error) => setError(err.message));
  };

  useEffect(() => {
    loadMLStatus();
  }, []);

  const handleConnectGmail = async () => {
    setError(null);
    try {
      const res = await api.getGoogleLoginUrl();
      window.location.href = res.authorization_url;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to initiate Google OAuth.");
    }
  };

  const handleDisconnect = async () => {
    setError(null);
    try {
      await api.disconnectGmail();
      onAuthChanged();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to disconnect Gmail.");
    }
  };

  const handleManualSync = async (e: React.FormEvent) => {
    e.preventDefault();
    setSyncing(true);
    setError(null);
    try {
      const res = await api.syncEmails(maxResults, query);
      setSyncResult(res);
      onAuthChanged();
      onSynced();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Gmail sync failed.");
    } finally {
      setSyncing(false);
    }
  };

  const handleReloadModels = async () => {
    try {
      const res = await api.reloadMLModels();
      setMlStatus(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reload ML models.");
    }
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">Settings & Account</h2>
        <p className="text-xs text-slate-500">
          Manage your Gmail OAuth connection, manual synchronization, and local ML models.
        </p>
      </div>

      {error && (
        <div className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Gmail Connection */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-semibold text-slate-900">Gmail Account</h3>
            {authStatus?.connected ? (
              <p className="text-sm text-slate-600 mt-1">
                Connected as <span className="font-medium">{authStatus.name}</span> (
                {authStatus.email})
              </p>
            ) : (
              <p className="text-sm text-slate-500 mt-1">No Gmail account connected.</p>
            )}
            {authStatus?.last_synced_at && (
              <p className="text-xs text-slate-400 mt-0.5">
                Last synced: {formatDateTime(authStatus.last_synced_at)}
              </p>
            )}
          </div>

          {authStatus?.connected ? (
            <button
              type="button"
              onClick={() => void handleDisconnect()}
              className="inline-flex items-center gap-2 rounded-lg border border-rose-200 px-4 py-2 text-sm font-medium text-rose-700 hover:bg-rose-50"
            >
              <Unlink className="h-4 w-4" /> Disconnect
            </button>
          ) : (
            <button
              type="button"
              onClick={() => void handleConnectGmail()}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              <Link2 className="h-4 w-4" /> Connect Gmail
            </button>
          )}
        </div>
      </section>

      {/* Manual Sync */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <h3 className="font-semibold text-slate-900">Manual Email Synchronization</h3>
        <form onSubmit={(e) => void handleManualSync(e)} className="space-y-3">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Max Emails to Fetch
              </label>
              <input
                type="number"
                min={1}
                max={100}
                value={maxResults}
                onChange={(e) => setMaxResults(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">
                Optional Gmail Query (e.g. is:unread)
              </label>
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Leave blank for recent inbox"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={!authStatus?.connected || syncing}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
            {syncing ? "Synchronizing..." : "Sync Now"}
          </button>
        </form>

        {syncResult && (
          <div className="rounded-lg bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">
            Fetched {syncResult.fetched} message(s): {syncResult.new_emails} new,{" "}
            {syncResult.skipped_duplicates} duplicate(s) skipped.
          </div>
        )}
      </section>

      {/* ML Models Status */}
      <section className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Cpu className="h-4 w-4 text-indigo-600" />
            <h3 className="font-semibold text-slate-900">GloVe + LSTM Classifier Status</h3>
          </div>
          <button
            type="button"
            onClick={() => void handleReloadModels()}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            Reload Artifacts
          </button>
        </div>

        {mlStatus && (
          <div className="space-y-2 text-xs">
            <div className="text-slate-600">
              Tokenizer (<code>tokenizer.pkl</code>):{" "}
              <span className={mlStatus.tokenizer_loaded ? "text-emerald-700 font-semibold" : "text-amber-700 font-semibold"}>
                {mlStatus.tokenizer_loaded ? "Loaded" : "Not loaded"}
              </span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-1">
              {mlStatus.models.map((m) => (
                <div key={m.task} className="rounded-lg border border-slate-200 p-3">
                  <div className="font-semibold capitalize text-slate-900">{m.task}</div>
                  <div className="text-slate-500 mt-0.5">{m.artifact_filename}</div>
                  <div
                    className={`mt-1 font-medium ${
                      m.loaded ? "text-emerald-700" : "text-amber-700"
                    }`}
                  >
                    {m.loaded ? "Loaded" : "Missing artifact"}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
