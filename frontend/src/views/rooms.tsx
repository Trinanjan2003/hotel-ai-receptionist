import { motion } from "framer-motion";
import {
  BedDouble,
  Users,
  Maximize2,
  Eye,
  Check,
  Accessibility,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/dashboard/states";
import { api, type Room } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { formatCurrency } from "@/lib/utils";

export function RoomsView() {
  const { data, loading, error, reload } = useAsync(() => api.rooms());

  if (error) return <ErrorState message={error} onRetry={reload} />;

  if (loading || !data) {
    return (
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {Array.from({ length: 6 }).map((_, i) => (
          <Skeleton key={i} className="h-72" />
        ))}
      </div>
    );
  }

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {data.map((room, i) => (
        <RoomCard key={room.id} room={room} index={i} />
      ))}
    </div>
  );
}

function RoomCard({ room, index }: { room: Room; index: number }) {
  const accessible = room.id.includes("accessible");
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: index * 0.05 }}
      whileHover={{ y: -4 }}
    >
      <Card glass className="group h-full overflow-hidden">
        {/* gradient banner */}
        <div className="relative h-24 overflow-hidden bg-gradient-to-br from-primary/30 via-accent/20 to-transparent">
          <div className="absolute inset-0 grid-texture opacity-40" />
          <div className="absolute right-4 top-4">
            {accessible ? (
              <Badge variant="accent">
                <Accessibility className="h-3 w-3" /> ADA
              </Badge>
            ) : (
              <Badge variant="secondary">{room.view}</Badge>
            )}
          </div>
          <div className="absolute bottom-3 left-4 flex items-center gap-2">
            <div className="grid h-9 w-9 place-items-center rounded-lg glass-strong">
              <BedDouble className="h-4 w-4 text-primary" />
            </div>
            <div>
              <CardTitle className="text-base">{room.name}</CardTitle>
            </div>
          </div>
        </div>

        <CardHeader className="pb-2 pt-3">
          <p className="text-sm text-muted-foreground">{room.description}</p>
        </CardHeader>

        <CardContent className="space-y-4">
          <div className="grid grid-cols-3 gap-2 text-xs">
            <Spec icon={Users} label={`Sleeps ${room.max_occupancy}`} />
            <Spec icon={Maximize2} label={`${room.size_sqft} ft²`} />
            <Spec icon={Eye} label={room.bed} />
          </div>

          <div className="flex flex-wrap gap-1.5">
            {room.features.slice(0, 4).map((f) => (
              <span
                key={f}
                className="inline-flex items-center gap-1 rounded-md bg-secondary/70 px-2 py-0.5 text-[11px] text-muted-foreground"
              >
                <Check className="h-3 w-3 text-success" />
                {f}
              </span>
            ))}
            {room.features.length > 4 && (
              <span className="inline-flex items-center rounded-md bg-secondary/70 px-2 py-0.5 text-[11px] text-muted-foreground">
                +{room.features.length - 4} more
              </span>
            )}
          </div>

          <div className="flex items-end justify-between border-t border-border/70 pt-3">
            <div>
              <p className="text-[10px] uppercase tracking-wide text-muted-foreground">
                From
              </p>
              <p className="text-xl font-semibold tabular-nums">
                {room.base_nightly != null
                  ? formatCurrency(room.base_nightly)
                  : "—"}
                <span className="text-xs font-normal text-muted-foreground">
                  /night
                </span>
              </p>
            </div>
            <div className="text-right text-[11px] text-muted-foreground">
              {room.weekend_nightly != null && (
                <p>Weekend {formatCurrency(room.weekend_nightly)}</p>
              )}
              {room.peak_nightly != null && (
                <p>Peak {formatCurrency(room.peak_nightly)}</p>
              )}
            </div>
          </div>
        </CardContent>
      </Card>
    </motion.div>
  );
}

function Spec({
  icon: Icon,
  label,
}: {
  icon: typeof Users;
  label: string;
}) {
  return (
    <div className="flex items-center gap-1.5 rounded-md bg-secondary/50 px-2 py-1.5 text-muted-foreground">
      <Icon className="h-3.5 w-3.5 shrink-0" />
      <span className="truncate">{label}</span>
    </div>
  );
}
