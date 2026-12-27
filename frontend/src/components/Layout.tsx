import { useState } from "react";
import { NavLink } from "react-router-dom";
import {
  Calendar,
  CheckSquare,
  Inbox,
  LayoutDashboard,
  Mail,
  Menu,
  RefreshCw,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import type { AuthStatus } from "../types/api";

interface LayoutProps {
  authStatus: AuthStatus | null;
  pendingSuggestionsCount: number;
  syncing: boolean;
  onSync: () => Promise<void>;
  children: React.ReactNode;
}

const navItems = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/inbox", label: "Inbox", icon: Inbox },
  { to: "/tasks", label: "Tasks", icon: CheckSquare },
  { to: "/events", label: "Events", icon: Calendar },
  { to: "/suggestions", label: "Review Suggestions", icon: Sparkles, hasBadge: true },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Layout({
  authStatus,
  pendingSuggestionsCount,
  syncing,
  onSync,
  children,
}: LayoutProps) {
  const [mobileOpen, setMobileOpen] = useState(false);

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-slate-900 text-slate-100 p-4">
      <div>
        <div className="flex items-center gap-2.5 px-2 py-3 mb-6">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-500 text-white">
            <Mail className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-semibold leading-tight">Smart AI</div>
            <div className="text-xs text-slate-400">E-mail Organizer</div>
          </div>
        </div>

        <nav className="space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-indigo-600 text-white"
                      : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4" />
                  {item.label}
                </span>
                {item.hasBadge && pendingSuggestionsCount > 0 && (
                  <span className="rounded-full bg-amber-400 px-2 py-0.5 text-xs font-bold text-slate-900">
                    {pendingSuggestionsCount}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-slate-800 pt-4 text-xs text-slate-400 px-2">
        <div className="flex items-center gap-2">
          <span
            className={`h-2 w-2 rounded-full ${
              authStatus?.connected ? "bg-emerald-400" : "bg-slate-500"
            }`}
          />
          <span className="truncate">
            {authStatus?.connected ? authStatus.email : "Gmail not connected"}
          </span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Desktop Sidebar */}
      <aside className="hidden md:block w-64 shrink-0">{sidebarContent}</aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex md:hidden">
          <div className="w-64">{sidebarContent}</div>
          <div
            className="flex-1 bg-black/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="absolute top-3 right-3 rounded-full bg-white p-2 text-slate-800 shadow"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="md:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>
            <h1 className="text-base sm:text-lg font-semibold text-slate-900">
              Inbox Intelligence Workspace
            </h1>
          </div>

          <div className="flex items-center gap-3">
            <button
              type="button"
              disabled={!authStatus?.connected || syncing}
              onClick={() => void onSync()}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white shadow-sm hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-50 transition"
            >
              <RefreshCw className={`h-4 w-4 ${syncing ? "animate-spin" : ""}`} />
              <span>{syncing ? "Syncing..." : "Sync Gmail"}</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 max-w-7xl w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
