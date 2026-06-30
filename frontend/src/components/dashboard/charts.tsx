import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatCurrency, formatDateShort } from "@/lib/utils";
import type { Stats } from "@/lib/api";

// Pull resolved theme colors so charts match the active palette exactly.
function cssVar(name: string) {
  if (typeof window === "undefined") return "";
  return `hsl(${getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()})`;
}

function ChartTooltip({
  active,
  payload,
  label,
  formatter,
}: {
  active?: boolean;
  payload?: { name: string; value: number; color: string }[];
  label?: string;
  formatter?: (v: number) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="glass-strong rounded-lg border border-border px-3 py-2 text-xs shadow-card">
      {label && <p className="mb-1 font-medium">{label}</p>}
      {payload.map((p, i) => (
        <div key={i} className="flex items-center gap-2">
          <span
            className="h-2 w-2 rounded-full"
            style={{ background: p.color }}
          />
          <span className="text-muted-foreground">{p.name}</span>
          <span className="ml-auto font-semibold tabular-nums">
            {formatter ? formatter(p.value) : p.value}
          </span>
        </div>
      ))}
    </div>
  );
}

export function RevenueByRoomChart({
  data,
}: {
  data: Stats["revenue_by_room"];
}) {
  const primary = cssVar("--primary");
  const accent = cssVar("--accent");
  const muted = cssVar("--muted-foreground");
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart
        data={data}
        margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
      >
        <defs>
          <linearGradient id="barFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={primary} stopOpacity={0.95} />
            <stop offset="100%" stopColor={accent} stopOpacity={0.55} />
          </linearGradient>
        </defs>
        <XAxis
          dataKey="name"
          tickLine={false}
          axisLine={false}
          tick={{ fill: muted, fontSize: 11 }}
          interval={0}
          tickFormatter={(v: string) => v.split(" ")[0]}
        />
        <YAxis
          tickLine={false}
          axisLine={false}
          tick={{ fill: muted, fontSize: 11 }}
          tickFormatter={(v: number) => `₹${v / 1000 >= 1 ? v / 1000 + "k" : v}`}
        />
        <Tooltip
          cursor={{ fill: muted, fillOpacity: 0.08 }}
          content={
            <ChartTooltip formatter={(v) => formatCurrency(v)} />
          }
        />
        <Bar
          dataKey="revenue"
          name="Revenue"
          fill="url(#barFill)"
          radius={[6, 6, 0, 0]}
          maxBarSize={54}
        />
      </BarChart>
    </ResponsiveContainer>
  );
}

export function CheckinTimelineChart({
  data,
}: {
  data: Stats["checkin_timeline"];
}) {
  const primary = cssVar("--primary");
  const muted = cssVar("--muted-foreground");
  const chartData = data.map((d) => ({
    ...d,
    label: formatDateShort(d.date),
  }));
  return (
    <ResponsiveContainer width="100%" height={280}>
      <AreaChart
        data={chartData}
        margin={{ top: 8, right: 8, left: -12, bottom: 0 }}
      >
        <defs>
          <linearGradient id="areaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={primary} stopOpacity={0.5} />
            <stop offset="100%" stopColor={primary} stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis
          dataKey="label"
          tickLine={false}
          axisLine={false}
          tick={{ fill: muted, fontSize: 11 }}
        />
        <YAxis
          allowDecimals={false}
          tickLine={false}
          axisLine={false}
          tick={{ fill: muted, fontSize: 11 }}
        />
        <Tooltip content={<ChartTooltip />} />
        <Area
          type="monotone"
          dataKey="checkins"
          name="Check-ins"
          stroke={primary}
          strokeWidth={2}
          fill="url(#areaFill)"
          dot={{ r: 3, fill: primary, strokeWidth: 0 }}
          activeDot={{ r: 5 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function RatePlanChart({
  data,
}: {
  data: Stats["rate_plan_breakdown"];
}) {
  const primary = cssVar("--primary");
  const accent = cssVar("--accent");
  const colors = [primary, accent];
  const total = data.reduce((s, d) => s + d.count, 0);
  return (
    <div className="flex items-center gap-6">
      <ResponsiveContainer width="55%" height={200}>
        <PieChart>
          <Pie
            data={data}
            dataKey="count"
            nameKey="plan"
            innerRadius={56}
            outerRadius={84}
            paddingAngle={3}
            stroke="none"
          >
            {data.map((_, i) => (
              <Cell key={i} fill={colors[i % colors.length]} />
            ))}
          </Pie>
          <Tooltip content={<ChartTooltip />} />
        </PieChart>
      </ResponsiveContainer>
      <div className="flex-1 space-y-3">
        <div className="text-3xl font-semibold tabular-nums">{total}</div>
        <p className="-mt-2 text-xs text-muted-foreground">Active bookings</p>
        {data.map((d, i) => (
          <div key={d.plan} className="flex items-center gap-2 text-sm">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ background: colors[i % colors.length] }}
            />
            <span className="text-muted-foreground">{d.plan}</span>
            <span className="ml-auto font-medium tabular-nums">{d.count}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
