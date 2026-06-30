import { motion } from "framer-motion";
import {
  CalendarCheck,
  DollarSign,
  Gauge,
  Users,
  Moon,
  TrendingUp,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { StatCard } from "@/components/dashboard/stat-card";
import {
  CheckinTimelineChart,
  RatePlanChart,
  RevenueByRoomChart,
} from "@/components/dashboard/charts";
import { ErrorState } from "@/components/dashboard/states";
import { api } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { formatCurrency, formatNumber } from "@/lib/utils";

const stagger = {
  hidden: { opacity: 0 },
  show: { opacity: 1, transition: { staggerChildren: 0.05 } },
};
const item = {
  hidden: { opacity: 0, y: 16 },
  show: { opacity: 1, y: 0 },
};

export function OverviewView() {
  const { data, loading, error, reload } = useAsync(() => api.stats());

  if (error) return <ErrorState message={error} onRetry={reload} />;

  if (loading || !data) {
    return (
      <div className="space-y-6">
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
        <div className="grid gap-4 lg:grid-cols-3">
          <Skeleton className="h-80 lg:col-span-2" />
          <Skeleton className="h-80" />
        </div>
      </div>
    );
  }

  const k = data.kpis;

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard
          index={0}
          label="Total Revenue"
          value={formatCurrency(k.total_revenue)}
          icon={DollarSign}
          accent="primary"
          delta={{ value: "Booked", positive: true }}
          hint="confirmed stays"
        />
        <StatCard
          index={1}
          label="Active Reservations"
          value={formatNumber(k.active_reservations)}
          icon={CalendarCheck}
          accent="accent"
          hint={`${k.cancelled_reservations} cancelled`}
        />
        <StatCard
          index={2}
          label="Occupancy (30d)"
          value={`${k.occupancy_pct}%`}
          icon={Gauge}
          accent="success"
          hint={`${formatNumber(k.room_nights)} room-nights`}
        />
        <StatCard
          index={3}
          label="Avg. Nightly Rate"
          value={formatCurrency(k.avg_nightly_rate)}
          icon={TrendingUp}
          accent="warning"
          hint={`${k.avg_length_of_stay} nights avg stay`}
        />
      </div>

      <motion.div
        variants={stagger}
        initial="hidden"
        animate="show"
        className="grid gap-4 lg:grid-cols-3"
      >
        <motion.div variants={item} className="lg:col-span-2">
          <Card glass className="h-full">
            <CardHeader className="flex-row items-center justify-between">
              <div>
                <CardTitle>Revenue by Room Type</CardTitle>
                <CardDescription>
                  Confirmed booking value across the inventory
                </CardDescription>
              </div>
              <div className="hidden items-center gap-1.5 rounded-full bg-secondary px-2.5 py-1 text-xs text-muted-foreground sm:flex">
                <Users className="h-3.5 w-3.5" />
                {formatNumber(k.total_guests)} guests
              </div>
            </CardHeader>
            <CardContent>
              <RevenueByRoomChart data={data.revenue_by_room} />
            </CardContent>
          </Card>
        </motion.div>

        <motion.div variants={item}>
          <Card glass className="h-full">
            <CardHeader>
              <CardTitle>Rate Plan Mix</CardTitle>
              <CardDescription>Flexible vs. non-refundable</CardDescription>
            </CardHeader>
            <CardContent>
              <RatePlanChart data={data.rate_plan_breakdown} />
            </CardContent>
          </Card>
        </motion.div>
      </motion.div>

      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.15 }}
      >
        <Card glass>
          <CardHeader className="flex-row items-center justify-between">
            <div>
              <CardTitle>Upcoming Check-ins</CardTitle>
              <CardDescription>
                Arrivals timeline from confirmed reservations
              </CardDescription>
            </div>
            <Moon className="h-4 w-4 text-muted-foreground" />
          </CardHeader>
          <CardContent>
            <CheckinTimelineChart data={data.checkin_timeline} />
          </CardContent>
        </Card>
      </motion.div>
    </div>
  );
}
