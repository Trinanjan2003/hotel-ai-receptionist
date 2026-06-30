// Typed client for the FastAPI backend. In dev, Vite proxies these paths to
// http://localhost:8000; in production the SPA is served by FastAPI itself, so
// relative paths resolve to the same origin.

export type ReservationStatus = "confirmed" | "cancelled";
export type RatePlan = "Flexible" | "Non-refundable";

export interface Reservation {
  confirmation_number: string;
  guest_name: string;
  email: string;
  phone?: string | null;
  room_type_id: string;
  check_in: string;
  check_out: string;
  nights: number;
  guests: number;
  rate_nightly: number;
  rate_plan: RatePlan;
  status: ReservationStatus;
  special_requests?: string | null;
}

export interface Room {
  id: string;
  name: string;
  description: string;
  max_occupancy: number;
  bed: string;
  size_sqft: number;
  features: string[];
  view: string;
  smoking: boolean;
  base_nightly: number | null;
  weekend_nightly: number | null;
  peak_nightly: number | null;
}

export interface Stats {
  kpis: {
    active_reservations: number;
    cancelled_reservations: number;
    total_revenue: number;
    avg_nightly_rate: number;
    avg_length_of_stay: number;
    total_guests: number;
    room_nights: number;
    occupancy_pct: number;
  };
  revenue_by_room: {
    room_type_id: string;
    name: string;
    revenue: number;
    bookings: number;
  }[];
  rate_plan_breakdown: { plan: string; count: number }[];
  checkin_timeline: { date: string; checkins: number }[];
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  intent: string;
  domain: string;
  escalated: boolean;
  escalation_reason: string;
}

export interface VoiceResponse extends ChatResponse {
  transcript: string;
  audio_b64: string;
}

async function http<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = body.detail ?? detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(detail, res.status);
  }
  return res.json() as Promise<T>;
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export const api = {
  health: () => http<{ status: string }>("/healthz"),
  stats: () => http<Stats>("/v1/stats"),
  rooms: () => http<Room[]>("/v1/rooms"),
  reservations: () => http<Reservation[]>("/v1/reservations"),
  getReservation: (conf: string) =>
    http<Reservation>(`/v1/reservations/${encodeURIComponent(conf)}`),
  createReservation: (body: Record<string, unknown>) =>
    http<Reservation>("/v1/reservations", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  cancelReservation: (conf: string) =>
    http<Reservation>(`/v1/reservations/${encodeURIComponent(conf)}`, {
      method: "DELETE",
    }),
  chat: (text: string, sessionId: string | null) =>
    http<ChatResponse>("/v1/chat", {
      method: "POST",
      body: JSON.stringify({ text, session_id: sessionId }),
    }),
  async voice(
    blob: Blob,
    sessionId: string | null,
    filename = "speech.webm",
  ): Promise<VoiceResponse> {
    const fd = new FormData();
    fd.append("audio", blob, filename);
    if (sessionId) fd.append("session_id", sessionId);
    const res = await fetch("/v1/voice", { method: "POST", body: fd });
    if (!res.ok) {
      let detail = "voice request failed";
      try {
        const body = await res.json();
        detail = body.detail ?? detail;
      } catch {
        /* ignore */
      }
      throw new ApiError(detail, res.status);
    }
    return res.json();
  },
};
