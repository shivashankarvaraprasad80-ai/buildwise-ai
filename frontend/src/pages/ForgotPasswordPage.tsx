import React, { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, Building2, Mail, Send } from "lucide-react";
import { ApiError } from "../api/client";
import { authApi } from "../api/services";
import { StatusAlert } from "../components/ui/Common";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export const ForgotPasswordPage: React.FC = () => {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isSmtpUnconfigured, setIsSmtpUnconfigured] = useState(false);
  const [confirmation, setConfirmation] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setConfirmation(null);
    setIsSmtpUnconfigured(false);

    const trimmed = email.trim().toLowerCase();
    if (!EMAIL_PATTERN.test(trimmed)) {
      setError("Please enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.forgotPassword(trimmed);
      setConfirmation(res.message);
      setEmail("");
    } catch (err) {
      if (err instanceof ApiError && err.code === "email_service_unconfigured") {
        setIsSmtpUnconfigured(true);
      }
      setError(
        err instanceof Error
          ? err.message
          : "Unable to process your password reset request right now."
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
            <h1 className="text-xl font-bold text-navy-900">Forgot Password</h1>
            <p className="text-xs text-slate-500">
              Enter your registered email to receive a secure password reset link
            </p>
          </div>
        </div>

        {confirmation && (
          <div className="mb-5">
            <StatusAlert
              type="success"
              message={confirmation}
              onDismiss={() => setConfirmation(null)}
            />
          </div>
        )}

        {error && (
          <div className="mb-5 space-y-2">
            <StatusAlert type="error" message={error} onDismiss={() => setError(null)} />
            {isSmtpUnconfigured && (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                <p className="font-semibold">Administrator SMTP Setup Required</p>
                <p className="mt-1 text-amber-800">
                  Add <code className="font-mono">SMTP_HOST</code>,{" "}
                  <code className="font-mono">SMTP_PORT</code>,{" "}
                  <code className="font-mono">SMTP_USERNAME</code>,{" "}
                  <code className="font-mono">SMTP_PASSWORD</code>, and{" "}
                  <code className="font-mono">SMTP_FROM_EMAIL</code> in{" "}
                  <code className="font-mono">backend/.env</code>, then restart the backend server.
                </p>
              </div>
            )}
          </div>
        )}

        <form noValidate onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label
              htmlFor="forgot-email"
              className="mb-1.5 block text-xs font-semibold uppercase tracking-wide text-slate-600"
            >
              Registered Email Address
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                id="forgot-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="bw-input pl-10"
                placeholder="architect@buildwise.ai"
              />
            </div>
          </div>

          <button type="submit" disabled={submitting} className="bw-btn-primary w-full py-3">
            <Send className="h-4 w-4" />
            {submitting ? "Sending Reset Link..." : "Send Password Reset Link"}
          </button>
        </form>

        <div className="mt-6 text-center">
          <Link
            to="/login"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-accent-600 hover:underline"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Sign In
          </Link>
        </div>
      </div>
    </div>
  );
};
