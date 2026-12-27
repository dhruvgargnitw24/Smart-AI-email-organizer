import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import { api } from "./api/client";
import { Layout } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { EventsPage } from "./pages/EventsPage";
import { InboxPage } from "./pages/InboxPage";
import { SettingsPage } from "./pages/SettingsPage";
import { SuggestionsPage } from "./pages/SuggestionsPage";
import { TasksPage } from "./pages/TasksPage";
import type { AuthStatus } from "./types/api";

export function App() {
  const [authStatus, setAuthStatus] = useState<AuthStatus | null>(null);
  const [pendingCount, setPendingCount] = useState(0);
  const [syncing, setSyncing] = useState(false);
  const [refreshSignal, setRefreshSignal] = useState(0);

  const bumpRefresh = useCallback(() => {
    setRefreshSignal((n) => n + 1);
  }, []);

  const loadHeaderState = useCallback(() => {
    api
      .getAuthStatus()
      .then(setAuthStatus)
      .catch(() => setAuthStatus({ connected: false, user_id: null, name: null, email: null, last_synced_at: null }));

    api
      .getPendingSuggestions()
      .then((res) => setPendingCount(res.total_pending))
      .catch(() => setPendingCount(0));
  }, []);

  useEffect(() => {
    loadHeaderState();
  }, [loadHeaderState, refreshSignal]);

  const handleGlobalSync = async () => {
    setSyncing(true);
    try {
      await api.syncEmails(25);
      bumpRefresh();
    } finally {
      setSyncing(false);
    }
  };

  return (
    <BrowserRouter>
      <Layout
        authStatus={authStatus}
        pendingSuggestionsCount={pendingCount}
        syncing={syncing}
        onSync={handleGlobalSync}
      >
        <Routes>
          <Route path="/" element={<DashboardPage refreshSignal={refreshSignal} />} />
          <Route
            path="/inbox"
            element={<InboxPage refreshSignal={refreshSignal} onProcessed={bumpRefresh} />}
          />
          <Route
            path="/tasks"
            element={<TasksPage refreshSignal={refreshSignal} onChanged={bumpRefresh} />}
          />
          <Route
            path="/events"
            element={<EventsPage refreshSignal={refreshSignal} onChanged={bumpRefresh} />}
          />
          <Route
            path="/suggestions"
            element={<SuggestionsPage refreshSignal={refreshSignal} onReviewed={bumpRefresh} />}
          />
          <Route
            path="/settings"
            element={
              <SettingsPage
                authStatus={authStatus}
                onAuthChanged={loadHeaderState}
                onSynced={bumpRefresh}
              />
            }
          />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
