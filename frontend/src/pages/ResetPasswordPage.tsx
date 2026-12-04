import React, { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, Building2, CheckCircle2, Circle, Eye, EyeOff, KeyRound } from "lucide-react";
import { authApi } from "../api/services";
import { LoadingSpinner, StatusAlert } from "../components/ui/Common";

export const ResetPasswordPage: React.FC = () => {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const token = useMemo(() => (searchParams.get("token") ?? "").trim(), [searchParams]);

  const [checkingToken, setCheckingToken] = useState(true);
  const [tokenValid, setTokenValid] = useState(false);
  const [expiresInMinutes, setExpiresInMinutes] = useState<number | null>(null);
  const [tokenError, setTokenError] = useState<string | null>(null);

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    const verify = async () => {
      if (!token) {
        setTokenValid(false);
        setTokenError("Missing password reset token. Please request a new reset link.");
        setCheckingToken(false);
        return;
      }

      setCheckingToken(true);
      setTokenError(null);
      try {
        const res = await authApi.validateResetToken(token);
        if (!active) return;
        setTokenValid(res.valid);
        setExpiresInMinutes(res.expires_in_minutes ?? null);
      } catch (err) {
        if (!active) return;
        setTokenValid(false);
        setTokenError(
          err instanceof Error ? err.message : "This password reset link is invalid or has expired."
        );
      } finally {
        if (active) setCheckingToken(false);
      }
    };

    void verify();
    return () => {
      active = false;
    };
  }, [token]);

  const rules = useMemo(
    () => [
      { label: "At least 8 characters", met: newPassword.length >= 8 },
      { label: "One uppercase letter (A-Z)", met: /[A-Z]/.test(newPassword) },
      { label: "One lowercase letter (a-z)", met: /[a-z]/.test(newPassword) },
      { label: "One number (0-9)", met: /\d/.test(newPassword) },
      { label: "One special character (!@#$...)", met: /[^A-Za-z0-9]/.test(newPassword) },
      {
        label: "Confirmation password matches",
        met: newPassword.length > 0 && newPassword === confirmPassword,
      },
    ],
    [newPassword, confirmPassword]
  );

  const strengthCount = rules.slice(0, 5).filter((r) => r.met).length;
  const allValid = rules.every((r) => r.met);

  const strengthLabel =
    strengthCount <= 2 ? "Weak" : strengthCount <= 4 ? "Moderate" : "Strong";
  const strengthColor =
    strengthCount <= 2
      ? "bg-red-500"
      : strengthCount <= 4
        ? "bg-amber-500"
        : "bg-emerald-500";

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitError(null);

    if (!allValid) {
      setSubmitError("Please satisfy all password strength requirements and confirm your password.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.resetPassword({
        token,
        new_password: newPassword,
        confirm_password: confirmPassword,
      });
      navigate("/login", {
        replace: true,
        state: { resetSuccess: res.message },
      });
    } catch (err) {
      setSubmitError(
        err instanceof Error ? err.message : "Unable to update your password. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-900 px-4 py-10 sm:px-6">
      <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl sm:p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent-500 text-white">
            <Building2 className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-navy-900">Set New Password</h1>
            <p className="text-xs text-slate-500">
              {expiresInMinutes
                ? `Reset link active (expires in ~${expiresInMinutes} min)`
                : "Choose a strong new password for your BuildWise AI account"}
            </p>
          </div>
        </div>

        {checkingToken ? (
          <LoadingSpinner label="Validating password reset link..." />
        ) : !tokenValid ? (
          <div className="space-y-4">
            <StatusAlert
              type="error"
              message={tokenError ?? "This password reset link is invalid or has expired."}
            />
            <Link to="/forgot-password" className="bw-btn-primary w-full py-2.5 text-center">
              Request a New Reset Link
            </Link>
            <div className="text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy-900"
              >
                <ArrowLeft className="h-4 w-4" />
                Back to Sign In
              </Link>
            </div>
          </div>
        ) : (
          <form noValidate onSubmit={handleSubmit} className="space-y-4">
            {submitError && (
              <StatusAlert
                type="error"
                message={submitError}
                onDismiss={() => setSubmitError(null)}
              />
            )}

            <div>
              <label
                htmlFor="new-password"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
              >
                New Password
              </label>
              <div className="relative">
                <input
                  id="new-password"
                  type={showNewPassword ? "text" : "password"}
                  autoComplete="new-password"
                  required
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="bw-input pr-10"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowNewPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label={showNewPassword ? "Hide new password" : "Show new password"}
                >
                  {showNewPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
              {newPassword.length > 0 && (
                <div className="mt-2 space-y-1">
                  <div className="flex items-center justify-between text-[11px] font-medium text-slate-500">
                    <span>Password strength</span>
                    <span>{strengthLabel}</span>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className={`h-full transition-all duration-200 ${strengthColor}`}
                      style={{ width: `${(strengthCount / 5) * 100}%` }}
                    />
                  </div>
                </div>
              )}
            </div>

            <div>
              <label
                htmlFor="confirm-password"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
              >
                Confirm New Password
              </label>
              <div className="relative">
                <input
                  id="confirm-password"
                  type={showConfirmPassword ? "text" : "password"}
                  autoComplete="new-password"
                  required
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  className="bw-input pr-10"
                  placeholder="••••••••"
                />
                <button
                  type="button"
                  onClick={() => setShowConfirmPassword((v) => !v)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                  aria-label={showConfirmPassword ? "Hide confirm password" : "Show confirm password"}
                >
                  {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                Security Requirements
              </p>
              <ul className="space-y-1.5">
                {rules.map((rule) => (
                  <li
                    key={rule.label}
                    className={`flex items-center gap-2 text-xs ${
                      rule.met ? "text-emerald-700" : "text-slate-500"
                    }`}
                  >
                    {rule.met ? (
                      <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-emerald-600" />
                    ) : (
                      <Circle className="h-3.5 w-3.5 shrink-0 text-slate-300" />
                    )}
                    <span>{rule.label}</span>
                  </li>
                ))}
              </ul>
            </div>

            <button
              type="submit"
              disabled={submitting || !allValid}
              className="bw-btn-primary w-full py-3"
            >
              <KeyRound className="h-4 w-4" />
              {submitting ? "Updating Password..." : "Update Password"}
            </button>

            <div className="pt-2 text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent-600 hover:underline"
              >
                <ArrowLeft className="h-4 w-4" />
                Back to Sign In
              </Link>
            </div>
          </form>
        )}
      </div>
    </div>
  );
};
