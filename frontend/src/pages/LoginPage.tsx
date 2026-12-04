import React, { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Building2, ArrowRight, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { StatusAlert } from "../components/ui/Common";

export const LoginPage: React.FC = () => {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const routeState = (location.state as { resetSuccess?: string } | null) ?? null;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(routeState?.resetSuccess ?? null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <div className="hidden flex-col justify-between bg-navy-900 p-12 text-white lg:flex">
        <div className="flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-accent-500 shadow-lg shadow-accent-500/25">
            <Building2 className="h-6 w-6" />
          </div>
          <div>
            <div className="text-xl font-bold tracking-tight">BuildWise AI</div>
            <div className="text-xs uppercase tracking-widest text-slate-400">Smart Construction Platform</div>
          </div>
        </div>
        <div className="space-y-5">
          <h2 className="text-4xl font-bold leading-tight">
            Plan residential builds with engineering clarity and transparent cost control.
          </h2>
          <p className="max-w-md text-sm leading-relaxed text-slate-300">
            Generate preliminary room layouts, compute editable regional BOQ estimates, compare materials, consult our AI companion, and monitor site progress in one unified workspace.
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <ShieldCheck className="h-4 w-4 text-accent-400" />
          <span>Protected by JWT authentication & PostgreSQL persistence</span>
        </div>
      </div>

      <div className="flex items-center justify-center bg-slate-50 px-6 py-12">
        <div className="w-full max-w-md">
          <div className="bw-card p-8">
            <div className="mb-6">
              <h1 className="text-2xl font-bold text-navy-900">Sign in to BuildWise AI</h1>
              <p className="mt-1 text-sm text-slate-500">Access your construction workspace and saved plans.</p>
            </div>

            {notice && (
              <div className="mb-5">
                <StatusAlert type="success" message={notice} onDismiss={() => setNotice(null)} />
              </div>
            )}

            {error && (
              <div className="mb-5">
                <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />
              </div>
            )}

            <form onSubmit={handleSubmit} className="space-y-4">
              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Email Address
                </label>
                <input
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="bw-input"
                  placeholder="architect@buildwise.ai"
                />
              </div>

              <div>
                <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Password
                </label>
                <input
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="bw-input"
                  placeholder="••••••••"
                />
                <div className="mt-2 flex justify-end">
                  <Link
                    to="/forgot-password"
                    className="text-xs font-semibold text-accent-600 hover:underline focus:outline-none focus:ring-2 focus:ring-accent-500/30 rounded"
                  >
                    Forgot Password?
                  </Link>
                </div>
              </div>

              <button type="submit" disabled={submitting} className="bw-btn-primary w-full py-3">
                {submitting ? "Signing in..." : "Sign In"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </form>

            <p className="mt-6 text-center text-sm text-slate-500">
              New to BuildWise AI?{" "}
              <Link to="/register" className="font-semibold text-accent-600 hover:underline">
                Create an account
              </Link>
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
