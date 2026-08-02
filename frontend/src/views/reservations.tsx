import { useEffect, useMemo, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Search,
  RefreshCw,
  CalendarRange,
  Mail,
  Phone,
  BedDouble,
  Users,
  Tag,
  XCircle,
  Plus,
  Loader2,
} from "lucide-react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
  DialogFooter,
  DialogClose,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";
import { EmptyState, ErrorState } from "@/components/dashboard/states";
import { api, ApiError, type Reservation, type Room } from "@/lib/api";
import { useAsync } from "@/lib/use-async";
import { cn, formatCurrency, formatDate, initials } from "@/lib/utils";

function StatusBadge({ status }: { status: Reservation["status"] }) {
  return status === "confirmed" ? (
    <Badge variant="success">Confirmed</Badge>
  ) : (
    <Badge variant="destructive">Cancelled</Badge>
  );
}

export function ReservationsView() {
  const {
    data: reservations,
    loading,
    error,
    reload,
  } = useAsync(() => api.reservations());
  const { data: rooms } = useAsync(() => api.rooms());
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Reservation | null>(null);
  const [busy, setBusy] = useState(false);
  const [booking, setBooking] = useState(false);

  const roomName = useMemo(() => {
    const map = new Map((rooms ?? []).map((r: Room) => [r.id, r.name]));
    return (id: string) => map.get(id) ?? id;
  }, [rooms]);

  const filtered = useMemo(() => {
    const list = reservations ?? [];
    const q = query.trim().toLowerCase();
    if (!q) return list;
    return list.filter(
      (r) =>
        r.guest_name.toLowerCase().includes(q) ||
        r.confirmation_number.toLowerCase().includes(q) ||
        r.email.toLowerCase().includes(q) ||
        roomName(r.room_type_id).toLowerCase().includes(q),
    );
  }, [reservations, query, roomName]);

  async function handleCancel() {
    if (!selected) return;
    setBusy(true);
    try {
      await api.cancelReservation(selected.confirmation_number);
      setSelected(null);
      reload();
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorState message={error} onRetry={reload} />;

  return (
    <div className="space-y-4">
      <Card glass>
        <CardHeader className="gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>All Reservations</CardTitle>
            <CardDescription>
              {reservations
                ? `${filtered.length} of ${reservations.length} bookings`
                : "Loading bookings…"}
            </CardDescription>
          </div>
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search guest, conf #, room…"
                className="w-full pl-9 sm:w-72"
                aria-label="Search reservations"
              />
            </div>
            <Button variant="outline" size="icon" onClick={reload} aria-label="Refresh">
              <RefreshCw className={cn("h-4 w-4", loading && "animate-spin")} />
            </Button>
            <Button onClick={() => setBooking(true)}>
              <Plus className="h-4 w-4" />
              <span className="hidden sm:inline">Book Reservation</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="space-y-2">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-16" />
              ))}
            </div>
          ) : filtered.length === 0 ? (
            <EmptyState
              title="No reservations match"
              hint="Try a different search term, or create one from the AI Assistant."
            />
          ) : (
            <div className="overflow-x-auto">
              {/* header row (desktop) */}
              <div className="hidden grid-cols-[1.5fr_1fr_1.3fr_0.8fr_0.8fr_auto] gap-4 border-b border-border px-3 pb-2 text-xs font-medium uppercase tracking-wide text-muted-foreground md:grid">
                <span>Guest</span>
                <span>Confirmation</span>
                <span>Stay</span>
                <span>Room</span>
                <span className="text-right">Total</span>
                <span className="text-right">Status</span>
              </div>
              <ul className="divide-y divide-border/70">
                <AnimatePresence initial={false}>
                  {filtered.map((r, i) => (
                    <motion.li
                      key={r.confirmation_number}
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0 }}
                      transition={{ delay: Math.min(i * 0.03, 0.3) }}
                      onClick={() => setSelected(r)}
                      className="grid cursor-pointer grid-cols-2 gap-3 px-3 py-3 text-sm transition-colors hover:bg-secondary/50 md:grid-cols-[1.5fr_1fr_1.3fr_0.8fr_0.8fr_auto] md:items-center md:gap-4"
                    >
                      <div className="col-span-2 flex items-center gap-3 md:col-span-1">
                        <div className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-primary/80 to-accent/80 text-xs font-semibold text-white">
                          {initials(r.guest_name)}
                        </div>
                        <div className="min-w-0">
                          <p className="truncate font-medium">{r.guest_name}</p>
                          <p className="truncate text-xs text-muted-foreground">
                            {r.email}
                          </p>
                        </div>
                      </div>
                      <div className="font-mono text-xs text-muted-foreground">
                        {r.confirmation_number}
                      </div>
                      <div className="text-xs">
                        <span className="text-foreground">
                          {formatDate(r.check_in)}
                        </span>
                        <span className="text-muted-foreground">
                          {" → "}
                          {formatDate(r.check_out)}
                        </span>
                        <span className="ml-1 text-muted-foreground">
                          ({r.nights}n)
                        </span>
                      </div>
                      <div className="truncate text-xs">
                        {roomName(r.room_type_id)}
                      </div>
                      <div className="text-right font-medium tabular-nums">
                        {formatCurrency(r.rate_nightly * r.nights)}
                      </div>
                      <div className="flex justify-start md:justify-end">
                        <StatusBadge status={r.status} />
                      </div>
                    </motion.li>
                  ))}
                </AnimatePresence>
              </ul>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Detail dialog */}
      <Dialog open={!!selected} onOpenChange={(o) => !o && setSelected(null)}>
        <DialogContent>
          {selected && (
            <>
              <DialogHeader>
                <div className="flex items-center gap-3">
                  <div className="grid h-11 w-11 place-items-center rounded-full bg-gradient-to-br from-primary to-accent text-sm font-semibold text-white">
                    {initials(selected.guest_name)}
                  </div>
                  <div>
                    <DialogTitle>{selected.guest_name}</DialogTitle>
                    <DialogDescription className="font-mono">
                      {selected.confirmation_number}
                    </DialogDescription>
                  </div>
                  <div className="ml-auto">
                    <StatusBadge status={selected.status} />
                  </div>
                </div>
              </DialogHeader>

              <div className="grid grid-cols-2 gap-3 text-sm">
                <DetailRow icon={CalendarRange} label="Check-in">
                  {formatDate(selected.check_in)}
                </DetailRow>
                <DetailRow icon={CalendarRange} label="Check-out">
                  {formatDate(selected.check_out)}
                </DetailRow>
                <DetailRow icon={BedDouble} label="Room">
                  {roomName(selected.room_type_id)}
                </DetailRow>
                <DetailRow icon={Users} label="Guests">
                  {selected.guests}
                </DetailRow>
                <DetailRow icon={Tag} label="Rate plan">
                  {selected.rate_plan}
                </DetailRow>
                <DetailRow icon={Tag} label="Nightly">
                  {formatCurrency(selected.rate_nightly)}
                </DetailRow>
                <DetailRow icon={Mail} label="Email">
                  <span className="truncate">{selected.email}</span>
                </DetailRow>
                <DetailRow icon={Phone} label="Phone">
                  {selected.phone ?? "—"}
                </DetailRow>
              </div>

              {selected.special_requests && (
                <div className="rounded-lg border border-border bg-secondary/40 p-3 text-sm">
                  <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                    Special requests
                  </p>
                  {selected.special_requests}
                </div>
              )}

              <div className="flex items-center justify-between rounded-lg bg-primary/10 p-3">
                <span className="text-sm text-muted-foreground">
                  Total ({selected.nights} nights)
                </span>
                <span className="text-lg font-semibold tabular-nums">
                  {formatCurrency(selected.rate_nightly * selected.nights)}
                </span>
              </div>

              <DialogFooter>
                <DialogClose asChild>
                  <Button variant="outline">Close</Button>
                </DialogClose>
                {selected.status === "confirmed" && (
                  <Button
                    variant="destructive"
                    onClick={handleCancel}
                    disabled={busy}
                  >
                    <XCircle className="h-4 w-4" />
                    {busy ? "Cancelling…" : "Cancel reservation"}
                  </Button>
                )}
              </DialogFooter>
            </>
          )}
        </DialogContent>
      </Dialog>

      {/* Create-reservation dialog */}
      <BookingDialog
        open={booking}
        onOpenChange={setBooking}
        rooms={rooms ?? []}
        onCreated={() => {
          setBooking(false);
          reload();
        }}
      />
    </div>
  );
}

const RATE_PLANS = ["Flexible", "Non-refundable"] as const;

function todayISO(offsetDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return d.toISOString().slice(0, 10);
}

function BookingDialog({
  open,
  onOpenChange,
  rooms,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  rooms: Room[];
  onCreated: () => void;
}) {
  const empty = {
    guest_name: "",
    email: "",
    phone: "",
    room_type_id: "",
    check_in: todayISO(1),
    check_out: todayISO(3),
    guests: "1",
    rate_plan: "Flexible" as (typeof RATE_PLANS)[number],
    special_requests: "",
  };
  const [form, setForm] = useState(empty);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Reset the form each time the dialog opens.
  useEffect(() => {
    if (open) {
      setForm(empty);
      setError(null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open]);

  const set =
    (k: keyof typeof form) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) =>
      setForm((f) => ({ ...f, [k]: e.target.value }));

  function validate(): string | null {
    if (!form.guest_name.trim()) return "Please enter the guest's name.";
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(form.email))
      return "Please enter a valid email address.";
    if (!form.room_type_id) return "Please choose a room type.";
    if (!form.check_in || !form.check_out) return "Please pick both dates.";
    if (form.check_out <= form.check_in)
      return "Check-out must be after check-in.";
    return null;
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const v = validate();
    if (v) {
      setError(v);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await api.createReservation({
        guest_name: form.guest_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim() || null,
        room_type_id: form.room_type_id,
        check_in: form.check_in,
        check_out: form.check_out,
        guests: Number(form.guests) || 1,
        rate_plan: form.rate_plan,
        special_requests: form.special_requests.trim() || null,
      });
      onCreated();
    } catch (err) {
      setError(
        err instanceof ApiError && err.message
          ? err.message
          : "Couldn't create the reservation. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-lg">
        <DialogHeader>
          <DialogTitle>New Reservation</DialogTitle>
          <DialogDescription>
            Create a booking directly. The nightly rate and total are calculated
            automatically from the room and rate plan.
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Guest name" htmlFor="guest_name">
              <Input
                id="guest_name"
                value={form.guest_name}
                onChange={set("guest_name")}
                placeholder="Ada Lovelace"
                autoFocus
              />
            </Field>
            <Field label="Email" htmlFor="email">
              <Input
                id="email"
                type="email"
                value={form.email}
                onChange={set("email")}
                placeholder="ada@example.com"
              />
            </Field>
            <Field label="Phone (optional)" htmlFor="phone">
              <Input
                id="phone"
                value={form.phone}
                onChange={set("phone")}
                placeholder="+91 98765 43210"
              />
            </Field>
            <Field label="Room type" htmlFor="room_type_id">
              <Select
                value={form.room_type_id}
                onValueChange={(v) =>
                  setForm((f) => ({ ...f, room_type_id: v }))
                }
              >
                <SelectTrigger id="room_type_id">
                  <SelectValue placeholder="Choose a room" />
                </SelectTrigger>
                <SelectContent>
                  {rooms.map((r) => (
                    <SelectItem key={r.id} value={r.id}>
                      {r.name}
                      {r.base_nightly != null
                        ? ` — ${formatCurrency(r.base_nightly)}/night`
                        : ""}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
            <Field label="Check-in" htmlFor="check_in">
              <Input
                id="check_in"
                type="date"
                value={form.check_in}
                min={todayISO()}
                onChange={set("check_in")}
              />
            </Field>
            <Field label="Check-out" htmlFor="check_out">
              <Input
                id="check_out"
                type="date"
                value={form.check_out}
                min={form.check_in}
                onChange={set("check_out")}
              />
            </Field>
            <Field label="Guests" htmlFor="guests">
              <Input
                id="guests"
                type="number"
                min={1}
                value={form.guests}
                onChange={set("guests")}
              />
            </Field>
            <Field label="Rate plan" htmlFor="rate_plan">
              <Select
                value={form.rate_plan}
                onValueChange={(v) =>
                  setForm((f) => ({
                    ...f,
                    rate_plan: v as (typeof RATE_PLANS)[number],
                  }))
                }
              >
                <SelectTrigger id="rate_plan">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {RATE_PLANS.map((p) => (
                    <SelectItem key={p} value={p}>
                      {p}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </Field>
          </div>

          <Field label="Special requests (optional)" htmlFor="special_requests">
            <textarea
              id="special_requests"
              value={form.special_requests}
              onChange={set("special_requests")}
              rows={2}
              placeholder="High floor, late arrival, etc."
              className="flex w-full rounded-lg border border-input bg-background/60 px-3 py-2 text-sm shadow-sm transition-colors placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
            />
          </Field>

          {error && (
            <div className="rounded-lg border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
              {error}
            </div>
          )}

          <DialogFooter>
            <DialogClose asChild>
              <Button type="button" variant="outline" disabled={submitting}>
                Cancel
              </Button>
            </DialogClose>
            <Button type="submit" disabled={submitting}>
              {submitting ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" /> Booking…
                </>
              ) : (
                <>
                  <Plus className="h-4 w-4" /> Create reservation
                </>
              )}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function Field({
  label,
  htmlFor,
  children,
}: {
  label: string;
  htmlFor: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={htmlFor}>{label}</Label>
      {children}
    </div>
  );
}

function DetailRow({
  icon: Icon,
  label,
  children,
}: {
  icon: typeof Mail;
  label: string;
  children: React.ReactNode;
}) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-border/70 bg-card/40 px-3 py-2">
      <Icon className="h-4 w-4 shrink-0 text-muted-foreground" />
      <div className="min-w-0">
        <p className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
          {label}
        </p>
        <div className="truncate font-medium">{children}</div>
      </div>
    </div>
  );
}
