import { motion } from "framer-motion";
import {
  LayoutDashboard,
  CalendarCheck,
  BedDouble,
  Bot,
  Hotel,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type View = "overview" | "reservations" | "rooms" | "assistant";

const NAV: { id: View; label: string; icon: typeof LayoutDashboard }[] = [
  { id: "overview", label: "Overview", icon: LayoutDashboard },
  { id: "reservations", label: "Reservations", icon: CalendarCheck },
  { id: "rooms", label: "Rooms & Rates", icon: BedDouble },
  { id: "assistant", label: "AI Assistant", icon: Bot },
];

interface SidebarProps {
  view: View;
  onNavigate: (v: View) => void;
  onClose?: () => void;
}

export function Sidebar({ view, onNavigate, onClose }: SidebarProps) {
  return (
    <div className="flex h-full flex-col gap-2 p-4">
      {/* Brand */}
      <div className="mb-4 flex items-center gap-3 px-2 py-2">
        <div className="relative grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-primary to-accent shadow-glow">
          <Hotel className="h-5 w-5 text-white" />
        </div>
        <div className="leading-tight">
          <div className="text-sm font-semibold tracking-tight">ABC Hotel</div>
          <div className="text-[11px] text-muted-foreground">
            Receptionist Console
          </div>
        </div>
      </div>

      <nav className="flex flex-col gap-1" aria-label="Primary">
        {NAV.map((item) => {
          const active = view === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                onNavigate(item.id);
                onClose?.();
              }}
              aria-current={active ? "page" : undefined}
              className={cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                active
                  ? "text-foreground"
                  : "text-muted-foreground hover:text-foreground hover:bg-secondary/60",
              )}
            >
              {active && (
                <motion.div
                  layoutId="nav-active"
                  className="absolute inset-0 rounded-lg bg-secondary"
                  transition={{ type: "spring", stiffness: 400, damping: 32 }}
                />
              )}
              <item.icon
                className={cn(
                  "relative z-10 h-[18px] w-[18px] transition-colors",
                  active && "text-primary",
                )}
              />
              <span className="relative z-10">{item.label}</span>
              {active && (
                <span className="relative z-10 ml-auto h-1.5 w-1.5 rounded-full bg-primary" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Upsell / status card */}
      <div className="mt-auto">
        <div className="glass relative overflow-hidden rounded-xl p-4">
          <div className="mb-2 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-accent" />
            <span className="text-xs font-semibold">Local & Free</span>
          </div>
          <p className="text-[11px] leading-relaxed text-muted-foreground">
            Running on-device models — no API keys, no per-call cost. Switch to a
            stronger model anytime in <span className="font-mono">.env</span>.
          </p>
        </div>
      </div>
    </div>
  );
}
