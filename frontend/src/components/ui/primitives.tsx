import React from "react";
import { cn } from "../../lib/utils";

export const Card: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  ...props
}) => (
  <div
    className={cn(
      "rounded-xl border border-slate-800/90 bg-navy-900/80 backdrop-blur-sm shadow-lg shadow-black/20",
      className
    )}
    {...props}
  />
);

export const CardHeader: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  ...props
}) => <div className={cn("px-5 pt-4 pb-2 flex items-center justify-between gap-3", className)} {...props} />;

export const CardTitle: React.FC<React.HTMLAttributes<HTMLHeadingElement>> = ({
  className,
  ...props
}) => <h3 className={cn("text-sm font-semibold text-slate-100 tracking-wide", className)} {...props} />;

export const CardContent: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  ...props
}) => <div className={cn("px-5 pb-4", className)} {...props} />;

export const Badge: React.FC<
  React.HTMLAttributes<HTMLSpanElement> & { variant?: "default" | "cyan" | "green" | "amber" | "red" | "slate" }
> = ({ className, variant = "default", ...props }) => {
  const styles: Record<string, string> = {
    default: "bg-slate-800 text-slate-200 border-slate-700",
    cyan: "bg-cyan-500/15 text-cyan-300 border-cyan-500/35",
    green: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
    amber: "bg-amber-500/15 text-amber-300 border-amber-500/35",
    red: "bg-rose-500/15 text-rose-300 border-rose-500/35",
    slate: "bg-slate-800/70 text-slate-300 border-slate-700/80",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium whitespace-nowrap",
        styles[variant],
        className
      )}
      {...props}
    />
  );
};

export const Button: React.FC<
  React.ButtonHTMLAttributes<HTMLButtonElement> & {
    variant?: "primary" | "secondary" | "ghost" | "danger";
    size?: "sm" | "md";
  }
> = ({ className, variant = "primary", size = "md", ...props }) => {
  const variants: Record<string, string> = {
    primary: "bg-cyan-500 text-slate-950 hover:bg-cyan-400 font-semibold shadow-sm shadow-cyan-500/20",
    secondary: "bg-navy-800 text-slate-100 border border-slate-700 hover:bg-navy-700",
    ghost: "text-slate-300 hover:text-white hover:bg-slate-800/70",
    danger: "bg-rose-500/20 text-rose-200 border border-rose-500/40 hover:bg-rose-500/30",
  };
  const sizes: Record<string, string> = {
    sm: "px-2.5 py-1.5 text-xs rounded-lg",
    md: "px-3.5 py-2 text-xs font-medium rounded-lg",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center gap-1.5 transition-colors disabled:opacity-50 disabled:cursor-not-allowed",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
};

export const MetricTile: React.FC<{
  label: string;
  value: string;
  unit?: string;
  sub?: string;
  accent?: string;
  icon?: React.ReactNode;
}> = ({ label, value, unit, sub, accent = "#22d3ee", icon }) => (
  <Card className="p-3.5 hover:border-slate-700 transition-colors">
    <div className="flex items-start justify-between gap-2">
      <span className="text-[11px] font-medium uppercase tracking-wider text-slate-400">
        {label}
      </span>
      {icon && (
        <span className="opacity-80" style={{ color: accent }}>
          {icon}
        </span>
      )}
    </div>
    <div className="mt-1.5 flex items-baseline gap-1.5">
      <span className="text-xl font-bold font-mono tracking-tight text-slate-50" style={{ color: accent }}>
        {value}
      </span>
      {unit && <span className="text-[11px] text-slate-400">{unit}</span>}
    </div>
    {sub && <div className="mt-1 text-[11px] text-slate-400 truncate">{sub}</div>}
  </Card>
);

export const EmptyNotice: React.FC<{ title: string; body: string; tone?: "info" | "warn" }> = ({
  title,
  body,
  tone = "info",
}) => (
  <div
    className={cn(
      "rounded-xl border px-4 py-3 text-xs",
      tone === "warn"
        ? "border-amber-500/35 bg-amber-500/10 text-amber-200"
        : "border-cyan-500/30 bg-cyan-500/10 text-cyan-100"
    )}
  >
    <div className="font-semibold mb-0.5">{title}</div>
    <div className="opacity-90 leading-relaxed">{body}</div>
  </div>
);
