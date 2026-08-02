import { motion } from "framer-motion";
import { type LucideIcon, TrendingUp, TrendingDown } from "lucide-react";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

interface StatCardProps {
  label: string;
  value: string;
  icon: LucideIcon;
  hint?: string;
  delta?: { value: string; positive: boolean };
  accent?: "primary" | "accent" | "success" | "warning";
  index?: number;
}

const ACCENT: Record<string, string> = {
  primary: "from-primary/20 text-primary",
  accent: "from-accent/20 text-accent",
  success: "from-success/20 text-success",
  warning: "from-warning/20 text-warning",
};

export function StatCard({
  label,
  value,
  icon: Icon,
  hint,
  delta,
  accent = "primary",
  index = 0,
}: StatCardProps) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: index * 0.06, ease: "easeOut" }}
    >
      <Card
        glass
        className="group relative overflow-hidden p-5 transition-shadow hover:shadow-glow"
      >
        {/* corner glow */}
        <div
          className={cn(
            "pointer-events-none absolute -right-8 -top-8 h-28 w-28 rounded-full bg-gradient-to-br to-transparent blur-2xl opacity-60 transition-opacity group-hover:opacity-100",
            ACCENT[accent],
          )}
        />
        <div className="relative flex items-start justify-between">
          <div className="space-y-1">
            <p className="text-xs font-medium uppercase tracking-wide text-muted-foreground">
              {label}
            </p>
            <p className="text-2xl font-semibold tracking-tight tabular-nums">
              {value}
            </p>
          </div>
          <div
            className={cn(
              "grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br to-transparent",
              ACCENT[accent],
            )}
          >
            <Icon className="h-5 w-5" />
          </div>
        </div>
        <div className="relative mt-3 flex items-center gap-2 text-xs">
          {delta && (
            <span
              className={cn(
                "inline-flex items-center gap-0.5 rounded-full px-1.5 py-0.5 font-medium",
                delta.positive
                  ? "bg-success/15 text-success"
                  : "bg-destructive/15 text-destructive",
              )}
            >
              {delta.positive ? (
                <TrendingUp className="h-3 w-3" />
              ) : (
                <TrendingDown className="h-3 w-3" />
              )}
              {delta.value}
            </span>
          )}
          {hint && <span className="text-muted-foreground">{hint}</span>}
        </div>
      </Card>
    </motion.div>
  );
}
