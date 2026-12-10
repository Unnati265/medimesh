import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Sparkles, Eye, EyeOff } from "lucide-react";
import { useAuth } from "../app/auth/AuthContext";
import { useToast } from "../components/ui/ToastContext";

export default function Login() {
  const { login } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await login(username, password);
      showToast("Welcome back!", "success");
      navigate("/");
    } catch (err: any) {
      showToast(err.response?.data?.error?.message || "Login failed", "error");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-ink px-4">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <Link to="/" className="inline-flex items-center gap-2 mb-6">
            <div className="w-12 h-12 rounded-xl bg-ai/20 flex items-center justify-center">
              <Sparkles className="w-7 h-7 text-ai" />
            </div>
            <span className="text-2xl font-bold text-txt">MediMesh</span>
          </Link>
          <h1 className="text-2xl font-semibold text-txt">Sign in to your account</h1>
          <p className="text-muted mt-2">Medicine Supply Intelligence Network</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          <div>
            <label htmlFor="username" className="block text-sm font-medium text-txt mb-1.5">
              Username
            </label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full px-4 py-2.5 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px]"
              placeholder="Enter your username"
              required
              autoComplete="username"
              disabled={loading}
            />
          </div>

          <div>
            <label htmlFor="password" className="block text-sm font-medium text-txt mb-1.5">
              Password
            </label>
            <div className="relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full px-4 py-2.5 rounded-lg border border-hairline bg-ink text-txt placeholder:text-muted focus:outline-none focus:border-ai focus:ring-1 focus:ring-ai transition-colors min-h-[44px] pr-12"
                placeholder="Enter your password"
                required
                autoComplete="current-password"
                disabled={loading}
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                className="absolute right-3 top-1/2 -translate-y-1/2 text-muted hover:text-txt"
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 rounded-lg bg-ai text-ink font-semibold text-sm inline-flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed min-h-[48px]"
          >
            {loading ? (
              <>
                <svg className="animate-spin -ml-1 mr-2 h-5 w-5 text-ink" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                </svg>
                Signing in…
              </>
            ) : (
              "Sign In"
            )}
          </button>
        </form>

        <div className="mt-6 p-4 rounded-lg bg-raised border border-hairline text-xs text-muted space-y-2">
          <p className="font-medium text-txt">Demo Credentials</p>
          <div className="grid grid-cols-2 gap-2 text-left">
            <div className="p-2 bg-ink rounded font-mono text-[11px]">
              <div className="text-ai">admin</div>
              <div>admin123</div>
              <div className="text-muted">Network Admin</div>
            </div>
            <div className="p-2 bg-ink rounded font-mono text-[11px]">
              <div className="text-ai">approver</div>
              <div>approver123</div>
              <div className="text-muted">Approver</div>
            </div>
            <div className="p-2 bg-ink rounded font-mono text-[11px]">
              <div className="text-ai">pharmacist_a</div>
              <div>pharma123</div>
              <div className="text-muted">Pharmacist (F-A)</div>
            </div>
            <div className="p-2 bg-ink rounded font-mono text-[11px]">
              <div className="text-ai">pharmacist_b</div>
              <div>pharma123</div>
              <div className="text-muted">Pharmacist (F-B)</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

// Need to import Link
import { Link } from "react-router-dom";