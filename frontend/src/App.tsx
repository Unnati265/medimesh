import React, { useEffect } from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { useAuth } from "./app/auth/AuthContext";
import { useToast } from "./components/ui/ToastContext";
import { apiFetch, clearStoredSession } from "./api/client";
import type { User } from "./api/types";
import Layout from "./components/Layout";
import CommandCenter from "./pages/CommandCenter";
import Inventory from "./pages/Inventory";
import Detail from "./pages/Detail";
import Stockout from "./pages/Stockout";
import Expiry from "./pages/Expiry";
import Redistribution from "./pages/Redistribution";
import Simulation from "./pages/Simulation";
import ModelAssumptions from "./pages/ModelAssumptions";
import DataEntry from "./pages/DataEntry";
import Procurement from "./pages/Procurement";
import Login from "./pages/Login";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) return <div className="min-h-screen flex items-center justify-center text-muted">Loading…</div>;
  return user ? <>{children}</> : <Navigate to="/login" replace />;
}

function PublicRoute({ children }: { children: React.ReactNode }) {
  const { user, isLoading } = useAuth();
  if (isLoading) return <div className="min-h-screen flex items-center justify-center text-muted">Loading…</div>;
  return user ? <Navigate to="/" replace /> : <>{children}</>;
}

export default function App() {
  const { user, isLoading } = useAuth();
  const { showToast } = useToast();

  useEffect(() => {
    if (isLoading) {
      apiFetch<User>("/api/auth/me")
        .then((me) => {
          // User loaded successfully - state updated via useAuth
        })
        .catch(() => {
          clearStoredSession();
          // setToken(null); would need dispatch
          // setUser(null); would need dispatch
        })
        .finally(() => {});
    }
  }, [isLoading]);

  return (
    <Routes>
      <Route path="/login" element={<PublicRoute><Login /></PublicRoute>} />
      <Route element={<ProtectedRoute><Layout /></ProtectedRoute>}>
        <Route path="/" element={<CommandCenter />} />
        <Route path="/inventory" element={<Inventory />} />
        <Route path="/inventory/:facilityId/:medicineId" element={<Detail />} />
        <Route path="/stockout" element={<Stockout />} />
        <Route path="/expiry" element={<Expiry />} />
        <Route path="/redistribution" element={<Redistribution />} />
        <Route path="/procurement" element={<Procurement />} />
        <Route path="/simulation" element={<Simulation />} />
        <Route path="/model-assumptions" element={<ModelAssumptions />} />
        <Route path="/data-entry" element={<DataEntry />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
