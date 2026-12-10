import React, { useState } from "react";
import { Outlet, Link, useLocation, NavLink } from "react-router-dom";
import { LayoutDashboard, PackageSearch, AlertTriangle, CalendarClock, Boxes, Truck, ShoppingCart, FlaskConical, Settings, FileText, LogOut, Menu, X, ChevronDown, Bell, HelpCircle, Sparkles } from "lucide-react";
import { useAuth } from "../app/auth/AuthContext";
import { AiDrawer } from "../components/ai/AiDrawer";
import { useToast, type ToastKind } from "../components/ui/ToastContext";

const navItems = [
  { path: "/", label: "Command Center", icon: LayoutDashboard },
  { path: "/inventory", label: "Inventory", icon: PackageSearch },
  { path: "/stockout", label: "Stockout", icon: AlertTriangle },
  { path: "/expiry", label: "Expiry", icon: CalendarClock },
  { path: "/redistribution", label: "Redistribution", icon: Boxes },
  { path: "/procurement", label: "Procurement", icon: ShoppingCart },
  { path: "/simulation", label: "Simulation", icon: FlaskConical },
  { path: "/model-assumptions", label: "Model & Assumptions", icon: Settings },
  { path: "/data-entry", label: "Data Entry", icon: FileText },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const location = useLocation();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiPrompt, setAiPrompt] = useState("");
  const { showToast } = useToast();

  const handleLogout = () => {
    logout();
    showToast("Logged out successfully", "success");
  };

  const handleAiPrompt = (prompt: string) => {
    setAiPrompt(prompt);
    setAiOpen(true);
  };

  return (
    <div className="min-h-screen bg-ink text-txt">
      {/* Mobile sidebar backdrop */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-40 bg-black/60 lg:hidden" onClick={() => setSidebarOpen(false)} aria-hidden="true" />
      )}

      {/* Sidebar */}
      <aside className={`fixed inset-y-0 left-0 z-50 w-64 bg-surface border-r border-hairline transform transition-transform duration-200 lg:translate-x-0 ${sidebarOpen ? "translate-x-0" : "-translate-x-full"}`}>
        <div className="flex h-full flex-col">
          {/* Header */}
          <div className="flex h-16 items-center justify-between px-4 border-b border-hairline">
            <Link to="/" className="flex items-center gap-2" aria-label="MediMesh Home">
              <div className="w-8 h-8 rounded-lg bg-ai/20 flex items-center justify-center">
                <Sparkles className="w-5 h-5 text-ai" />
              </div>
              <span className="font-semibold text-lg text-txt">MediMesh</span>
            </Link>
            <button
              className="lg:hidden p-2 rounded-lg text-muted hover:text-txt hover:bg-raised"
              onClick={() => setSidebarOpen(false)}
              aria-label="Close sidebar"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Navigation */}
          <nav className="flex-1 p-3 space-y-1 overflow-y-auto" role="navigation" aria-label="Main navigation">
            {navItems.map((item) => {
              const Icon = item.icon;
              const isActive = location.pathname === item.path || (item.path !== "/" && location.pathname.startsWith(item.path));
              return (
                <NavLink
                  key={item.path}
                  to={item.path}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-ai/15 text-ai border border-ai/30"
                        : "text-muted hover:text-txt hover:bg-raised"
                    }`
                  }
                  onClick={() => setSidebarOpen(false)}
                >
                  <Icon className="w-5 h-5 flex-shrink-0" aria-hidden="true" />
                  {item.label}
                </NavLink>
              );
            })}
          </nav>

          {/* Footer */}
          <div className="p-3 border-t border-hairline">
            <div className="flex items-center gap-3 px-3 py-2 text-xs text-muted">
              <div className="w-8 h-8 rounded-full bg-ai/20 flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-ai" />
              </div>
              <div className="flex-1 min-w-0">
                <p className="font-medium text-txt truncate">{user?.full_name}</p>
                <p className="truncate capitalize">{user?.role.replace("_", " ")}</p>
              </div>
            </div>
            <button
              onClick={handleLogout}
              className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium text-muted hover:text-risk-critical hover:bg-risk-critical/10 transition-colors"
            >
              <LogOut className="w-5 h-5" />
              Sign Out
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <main className="lg:ml-64 min-h-screen">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 h-16 bg-ink/80 backdrop-blur-sm border-b border-hairline flex items-center justify-between px-4 lg:px-6">
          <button
            className="lg:hidden p-2 rounded-lg text-muted hover:text-txt hover:bg-raised"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open menu"
          >
            <Menu className="w-6 h-6" />
          </button>

          <div className="flex-1 lg:flex-none" />

          <div className="flex items-center gap-2">
            {/* AI Assistant Trigger */}
            <button
              onClick={() => setAiOpen(true)}
              className="relative hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-lg bg-ai/10 text-ai text-sm font-medium border border-ai/30 hover:bg-ai/20 transition-colors min-w-[44px] min-h-[44px]"
              aria-label="Open AI Decision Assistant"
            >
              <Sparkles className="w-4 h-4" />
              <span>AI Assistant</span>
            </button>

            {/* Quick Actions */}
            <div className="flex items-center gap-1">
              <button
                onClick={() => handleAiPrompt("Which facilities have the highest stockout risk right now?")}
                className="p-2 rounded-lg text-muted hover:text-txt hover:bg-raised min-w-[44px] min-h-[44px] flex items-center justify-center"
                aria-label="Ask about top risks"
              >
                <AlertTriangle className="w-5 h-5" />
              </button>
              <button
                onClick={() => handleAiPrompt("Show me all expiring batches across the network")}
                className="p-2 rounded-lg text-muted hover:text-txt hover:bg-raised min-w-[44px] min-h-[44px] flex items-center justify-center"
                aria-label="Ask about expiry"
              >
                <CalendarClock className="w-5 h-5" />
              </button>
              <button
                onClick={() => handleAiPrompt("What transfers are recommended today?")}
                className="p-2 rounded-lg text-muted hover:text-txt hover:bg-raised min-w-[44px] min-h-[44px] flex items-center justify-center"
                aria-label="Ask about transfers"
              >
                <Truck className="w-5 h-5" />
              </button>
            </div>
          </div>
        </header>

        {/* Page Content */}
        <div className="p-4 lg:p-6">
          <Outlet />
        </div>
      </main>

      {/* AI Drawer */}
      <AiDrawer open={aiOpen} onClose={() => setAiOpen(false)} initialPrompt={aiPrompt} />
    </div>
  );
}