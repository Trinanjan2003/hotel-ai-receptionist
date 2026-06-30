import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Moon, Sun, Menu, Search, Activity } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Tooltip,
  TooltipContent,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import { useTheme } from "@/components/theme-provider";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import type { View } from "./sidebar";

const TITLES: Record<View, { title: string; sub: string }> = {
  overview: { title: "Overview", sub: "Live operations & booking analytics" },
  reservations: {
    title: "Reservations",
    sub: "Manage and inspect every booking",
  },
  rooms: { title: "Rooms & Rates", sub: "Inventory, pricing and amenities" },
  assistant: {
    title: "AI Assistant",
    sub: "Talk or chat with the front-desk agent",
  },
};

export function Topbar({
  view,
  onMenu,
}: {
  view: View;
  onMenu: () => void;
}) {
  const { theme, toggleTheme } = useTheme();
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let alive = true;
    const ping = () =>
      api
        .health()
        .then(() => alive && setOnline(true))
        .catch(() => alive && setOnline(false));
    ping();
    const id = setInterval(ping, 15000);
    return () => {
      alive = false;
      clearInterval(id);
    };
  }, []);

  const meta = TITLES[view];

  return (
    <header className="sticky top-0 z-30 glass border-b border-border/60">
      <div className="flex h-16 items-center gap-3 px-4 sm:px-6">
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          onClick={onMenu}
          aria-label="Open navigation"
        >
          <Menu className="h-5 w-5" />
        </Button>

        <AnimatePresence mode="wait">
          <motion.div
            key={view}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -6 }}
            transition={{ duration: 0.2 }}
            className="min-w-0"
          >
            <h1 className="truncate text-base font-semibold tracking-tight sm:text-lg">
              {meta.title}
            </h1>
            <p className="hidden truncate text-xs text-muted-foreground sm:block">
              {meta.sub}
            </p>
          </motion.div>
        </AnimatePresence>

        <div className="ml-auto flex items-center gap-2">
          <div className="relative hidden md:block">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder="Search…"
              className="h-9 w-56 pl-9"
              aria-label="Search"
            />
          </div>

          {/* Backend status pill */}
          <Tooltip>
            <TooltipTrigger asChild>
              <div
                className={cn(
                  "hidden items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-medium sm:flex",
                  online === false
                    ? "border-destructive/30 bg-destructive/10 text-destructive"
                    : "border-success/30 bg-success/10 text-success",
                )}
              >
                <span className="relative flex h-2 w-2">
                  {online !== false && (
                    <span className="absolute inline-flex h-full w-full animate-pulse-ring rounded-full bg-success" />
                  )}
                  <span
                    className={cn(
                      "relative inline-flex h-2 w-2 rounded-full",
                      online === false ? "bg-destructive" : "bg-success",
                    )}
                  />
                </span>
                {online === false ? "API offline" : "API healthy"}
              </div>
            </TooltipTrigger>
            <TooltipContent>
              <span className="flex items-center gap-1.5">
                <Activity className="h-3 w-3" />
                {online === null
                  ? "Checking backend…"
                  : online
                    ? "Backend reachable at /healthz"
                    : "Cannot reach FastAPI backend"}
              </span>
            </TooltipContent>
          </Tooltip>

          <Tooltip>
            <TooltipTrigger asChild>
              <Button
                variant="ghost"
                size="icon"
                onClick={toggleTheme}
                aria-label="Toggle theme"
              >
                <AnimatePresence mode="wait" initial={false}>
                  <motion.span
                    key={theme}
                    initial={{ rotate: -90, opacity: 0 }}
                    animate={{ rotate: 0, opacity: 1 }}
                    exit={{ rotate: 90, opacity: 0 }}
                    transition={{ duration: 0.2 }}
                    className="grid place-items-center"
                  >
                    {theme === "dark" ? (
                      <Sun className="h-5 w-5" />
                    ) : (
                      <Moon className="h-5 w-5" />
                    )}
                  </motion.span>
                </AnimatePresence>
              </Button>
            </TooltipTrigger>
            <TooltipContent>
              Switch to {theme === "dark" ? "light" : "dark"} mode
            </TooltipContent>
          </Tooltip>

          <div className="ml-1 grid h-9 w-9 place-items-center rounded-full bg-gradient-to-br from-primary to-accent text-xs font-semibold text-white">
            FD
          </div>
        </div>
      </div>
    </header>
  );
}
