import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { TooltipProvider } from "@/components/ui/tooltip";
import { Sidebar, type View } from "@/components/layout/sidebar";
import { Topbar } from "@/components/layout/topbar";
import { OverviewView } from "@/views/overview";
import { ReservationsView } from "@/views/reservations";
import { RoomsView } from "@/views/rooms";
import { AssistantView } from "@/views/assistant";

export default function App() {
  const [view, setView] = useState<View>("overview");
  const [mobileNav, setMobileNav] = useState(false);

  return (
    <TooltipProvider delayDuration={200}>
      <div className="flex min-h-screen">
        {/* Desktop sidebar */}
        <aside className="sticky top-0 hidden h-screen w-64 shrink-0 border-r border-border/60 glass lg:block">
          <Sidebar view={view} onNavigate={setView} />
        </aside>

        {/* Mobile drawer */}
        <AnimatePresence>
          {mobileNav && (
            <>
              <motion.div
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setMobileNav(false)}
                className="fixed inset-0 z-40 bg-black/60 backdrop-blur-sm lg:hidden"
              />
              <motion.aside
                initial={{ x: -300 }}
                animate={{ x: 0 }}
                exit={{ x: -300 }}
                transition={{ type: "spring", stiffness: 360, damping: 36 }}
                className="fixed inset-y-0 left-0 z-50 w-64 border-r border-border glass-strong lg:hidden"
              >
                <Sidebar
                  view={view}
                  onNavigate={setView}
                  onClose={() => setMobileNav(false)}
                />
              </motion.aside>
            </>
          )}
        </AnimatePresence>

        {/* Main column */}
        <div className="flex min-w-0 flex-1 flex-col">
          <Topbar view={view} onMenu={() => setMobileNav(true)} />
          <main className="flex-1 p-4 sm:p-6">
            <AnimatePresence mode="wait">
              <motion.div
                key={view}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
              >
                {view === "overview" && <OverviewView />}
                {view === "reservations" && <ReservationsView />}
                {view === "rooms" && <RoomsView />}
                {view === "assistant" && <AssistantView />}
              </motion.div>
            </AnimatePresence>
          </main>
        </div>
      </div>
    </TooltipProvider>
  );
}
