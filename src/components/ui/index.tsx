import type { LucideIcon } from "lucide-react";
import { cn } from "@/lib/utils";

// ---------- Card ----------
export function Card({ className, children }: { className?: string; children: React.ReactNode }) {
  return (
    <div className={cn("rounded-2xl border border-slate-200 bg-white p-5 shadow-sm", className)}>
      {children}
    </div>
  );
}

export function CardTitle({ children, action }: { children: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="mb-4 flex items-center justify-between gap-2">
      <h2 className="text-sm font-semibold text-slate-900">{children}</h2>
      {action}
    </div>
  );
}

// ---------- Page header ----------
export function PageHeader({ title, description, action }: { title: string; description?: string; action?: React.ReactNode }) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">{title}</h1>
        {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
      </div>
      {action}
    </div>
  );
}

// ---------- Stat card ----------
const accents = {
  blue: "bg-brand-blue/10 text-brand-blue",
  violet: "bg-brand-violet/10 text-brand-violet",
  cyan: "bg-brand-cyan/15 text-sky-600",
  green: "bg-emerald-50 text-emerald-600",
} as const;

export type Accent = keyof typeof accents;

export function StatCard({
  label,
  value,
  icon: Icon,
  hint,
  accent = "blue",
}: {
  label: string;
  value: string | number;
  icon: LucideIcon;
  hint?: string;
  accent?: Accent;
}) {
  return (
    <Card className="flex items-start justify-between">
      <div>
        <p className="text-sm text-slate-500">{label}</p>
        <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
        {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
      </div>
      <span className={cn("flex size-11 items-center justify-center rounded-xl", accents[accent])}>
        <Icon className="size-5" />
      </span>
    </Card>
  );
}

// ---------- Status badge ----------
const badgeColors: Record<string, string> = {
  // good
  Active: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  Online: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  Published: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  Indexed: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  Green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20",
  // info / ready
  Ready: "bg-brand-blue/10 text-brand-blue ring-brand-blue/20",
  Stored: "bg-brand-violet/10 text-brand-violet ring-brand-violet/20",
  // warning
  Degraded: "bg-amber-50 text-amber-700 ring-amber-600/20",
  Draft: "bg-amber-50 text-amber-700 ring-amber-600/20",
  Processing: "bg-amber-50 text-amber-700 ring-amber-600/20",
  Yellow: "bg-amber-50 text-amber-700 ring-amber-600/20",
  // bad / neutral
  Inactive: "bg-slate-100 text-slate-600 ring-slate-500/20",
  Unknown: "bg-slate-100 text-slate-600 ring-slate-500/20",
  Offline: "bg-rose-50 text-rose-700 ring-rose-600/20",
  Failed: "bg-rose-50 text-rose-700 ring-rose-600/20",
  Red: "bg-rose-50 text-rose-700 ring-rose-600/20",
};

export function Badge({ value }: { value: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        badgeColors[value] ?? "bg-brand-blue/10 text-brand-blue ring-brand-blue/20",
      )}
    >
      {value}
    </span>
  );
}

// ---------- Progress bar ----------
export function ProgressBar({ value, className }: { value: number; className?: string }) {
  return (
    <div className={cn("h-2 w-full overflow-hidden rounded-full bg-slate-100", className)}>
      <div
        className="h-full rounded-full bg-linear-to-r from-brand-blue to-brand-violet"
        style={{ width: `${Math.min(100, Math.max(0, value))}%` }}
      />
    </div>
  );
}

// ---------- Simple bar chart (no chart library) ----------
export function BarChart({ data, unit = "" }: { data: { label: string; value: number }[]; unit?: string }) {
  const max = Math.max(...data.map((d) => d.value), 1);
  return (
    <div className="flex h-56 items-end gap-2 sm:gap-4">
      {data.map((d) => (
        <div key={d.label} className="group flex h-full flex-1 flex-col items-center justify-end gap-2">
          <span className="text-xs font-medium text-slate-500 opacity-0 transition-opacity group-hover:opacity-100">
            {d.value.toLocaleString()}
            {unit}
          </span>
          <div
            className="w-full max-w-12 rounded-t-lg bg-linear-to-t from-brand-blue to-brand-cyan transition-opacity group-hover:opacity-80"
            style={{ height: `${(d.value / max) * 100}%` }}
          />
          <span className="text-xs text-slate-500">{d.label}</span>
        </div>
      ))}
    </div>
  );
}

// ---------- Status dot ----------
export function StatusDot({ status }: { status: string }) {
  const color =
    status === "Online" ? "bg-emerald-500" : status === "Degraded" ? "bg-amber-500" : "bg-rose-500";
  return (
    <span className="relative flex size-2.5">
      {status === "Online" && (
        <span className={cn("absolute inline-flex size-full animate-ping rounded-full opacity-60", color)} />
      )}
      <span className={cn("relative inline-flex size-2.5 rounded-full", color)} />
    </span>
  );
}

export function ErrorBanner({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
      <span>{message}</span>
      {onRetry && (
        <button
          onClick={onRetry}
          className="rounded-lg bg-white px-3 py-1 text-xs font-medium text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100"
        >
          Retry
        </button>
      )}
    </div>
  );
}

