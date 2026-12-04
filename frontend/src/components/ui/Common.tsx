import React from "react";
import { AlertCircle, CheckCircle2, Info, Loader2 } from "lucide-react";

export const PageHeader: React.FC<{
  title: string;
  subtitle: string;
  badge?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, badge, actions }) => (
  <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
    <div>
      <div className="flex items-center gap-2.5">
        <h1 className="text-2xl font-bold tracking-tight text-navy-900">{title}</h1>
        {badge && (
          <span className="rounded-full bg-accent-50 px-2.5 py-0.5 text-xs font-semibold text-accent-600 ring-1 ring-accent-500/20">
            {badge}
          </span>
        )}
      </div>
      <p className="mt-1 text-sm text-slate-500">{subtitle}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
  </div>
);

export const LoadingSpinner: React.FC<{ label?: string }> = ({ label = "Loading..." }) => (
  <div className="flex items-center justify-center gap-2.5 py-12 text-sm font-medium text-slate-500">
    <Loader2 className="h-5 w-5 animate-spin text-accent-500" />
    <span>{label}</span>
  </div>
);

export const StatusAlert: React.FC<{
  type?: "error" | "success" | "info" | "warning";
  message: string;
  onDismiss?: () => void;
}> = ({ type = "info", message, onDismiss }) => {
  const styles = {
    error: "border-red-200 bg-red-50 text-red-800",
    success: "border-emerald-200 bg-emerald-50 text-emerald-800",
    info: "border-sky-200 bg-sky-50 text-sky-900",
    warning: "border-amber-200 bg-amber-50 text-amber-900",
  }[type];

  const Icon = type === "success" ? CheckCircle2 : type === "info" ? Info : AlertCircle;

  return (
    <div className={`flex items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm ${styles}`}>
      <div className="flex items-start gap-2.5">
        <Icon className="mt-0.5 h-4 w-4 shrink-0" />
        <span>{message}</span>
      </div>
      {onDismiss && (
        <button onClick={onDismiss} className="text-xs font-semibold underline opacity-80 hover:opacity-100">
          Dismiss
        </button>
      )}
    </div>
  );
};

export const Badge: React.FC<{
  children: React.ReactNode;
  variant?: "navy" | "orange" | "emerald" | "amber" | "slate" | "red";
}> = ({ children, variant = "slate" }) => {
  const classes = {
    navy: "bg-navy-900 text-white",
    orange: "bg-accent-50 text-accent-600 ring-1 ring-accent-500/20",
    emerald: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-500/20",
    amber: "bg-amber-50 text-amber-700 ring-1 ring-amber-500/20",
    slate: "bg-slate-100 text-slate-700",
    red: "bg-red-50 text-red-700 ring-1 ring-red-500/20",
  }[variant];
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-semibold ${classes}`}>
      {children}
    </span>
  );
};
