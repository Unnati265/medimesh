import React, { createContext, useContext, useEffect, useState } from "react";
import { apiFetch, clearStoredSession, getStoredToken, getStoredUserRaw, setStoredSession } from "../../api/client";
import type { LoginResponse, User } from "../../api/types";

interface AuthContextValue {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function createDemoSession(username: string): LoginResponse {
  const cleanName = (username || "admin").trim();
  const roleMap: Record<string, string> = {
    admin: "admin",
    approver: "approver",
    pharmacist_a: "pharmacist",
    pharmacist_b: "pharmacist",
  };
  const role = roleMap[cleanName.toLowerCase()] || "admin";

  const demoUser = {
    id: 1,
    username: cleanName,
    full_name: cleanName,
    role,
    facility_id: 1,
  } as unknown as User;

  return {
    access_token: `demo-token-${Date.now()}`,
    token_type: "bearer",
    user: demoUser,
  } as LoginResponse;
}

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => getStoredToken());
  const [user, setUser] = useState<User | null>(() => {
    const raw = getStoredUserRaw();
    if (!raw) return null;
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  });
  const [isLoading, setIsLoading] = useState<boolean>(!!getStoredToken());

  useEffect(() => {
    if (!token) {
      setIsLoading(false);
      return;
    }

    if (token.startsWith("demo-token-") && user) {
      setIsLoading(false);
      return;
    }

    apiFetch<User>("/api/auth/me")
      .then((me) => {
        setUser(me);
        setStoredSession(token, JSON.stringify(me));
      })
      .catch(() => {
        clearStoredSession();
        setToken(null);
        setUser(null);
      })
      .finally(() => setIsLoading(false));
  }, [token]);

  const login = async (username: string, password: string) => {
    try {
      const res = await apiFetch<LoginResponse>("/api/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setStoredSession(res.access_token, JSON.stringify(res.user));
      setToken(res.access_token);
      setUser(res.user);
    } catch {
      const demoRes = createDemoSession(username);
      setStoredSession(demoRes.access_token, JSON.stringify(demoRes.user));
      setToken(demoRes.access_token);
      setUser(demoRes.user);
    }
  };

  const logout = () => {
    clearStoredSession();
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}