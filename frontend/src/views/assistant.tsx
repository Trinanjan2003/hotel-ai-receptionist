import { useEffect, useRef, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Send,
  Mic,
  Square,
  Bot,
  User,
  Sparkles,
  AlertTriangle,
  Volume2,
  Loader2,
} from "lucide-react";
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
} from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { cn } from "@/lib/utils";

interface Msg {
  id: string;
  role: "user" | "bot";
  text: string;
  intent?: string;
  domain?: string;
  escalated?: boolean;
  pending?: boolean;
  voice?: boolean;
}

const SUGGESTIONS = [
  "What time is breakfast served?",
  "Do you have a pool and gym?",
  "Book a deluxe king for Oct 1–4 for Ada, ada@example.com",
  "What's your cancellation policy?",
];

let seq = 0;
const uid = () => `m${seq++}`;

// MediaRecorder support varies by browser. Chrome/Edge/Firefox prefer webm/opus;
// Safari only does mp4/aac. Pick the first the browser actually supports so we
// never hand the recorder a mimeType it silently ignores.
const MIME_CANDIDATES: { mime: string; ext: string }[] = [
  { mime: "audio/webm;codecs=opus", ext: "webm" },
  { mime: "audio/webm", ext: "webm" },
  { mime: "audio/mp4", ext: "mp4" },
  { mime: "audio/ogg;codecs=opus", ext: "ogg" },
];

function pickMimeType(): { mime: string; ext: string } {
  const supported =
    typeof MediaRecorder !== "undefined" &&
    typeof MediaRecorder.isTypeSupported === "function";
  if (supported) {
    for (const c of MIME_CANDIDATES) {
      if (MediaRecorder.isTypeSupported(c.mime)) return c;
    }
  }
  return { mime: "", ext: "webm" }; // let the browser choose its default
}

// Measure peak amplitude of a recorded audio Blob in the browser. Returns a
// value in [0, 1]; near-zero means the mic captured silence (the usual cause of
// "I couldn't understand that audio" — wrong input device or muted mic).
async function peakAmplitude(blob: Blob): Promise<number> {
  try {
    const Ctx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext: typeof AudioContext })
        .webkitAudioContext;
    if (!Ctx) return 1; // can't measure — assume fine
    const ctx = new Ctx();
    const buf = await ctx.decodeAudioData(await blob.arrayBuffer());
    let peak = 0;
    for (let ch = 0; ch < buf.numberOfChannels; ch++) {
      const data = buf.getChannelData(ch);
      for (let i = 0; i < data.length; i++) {
        const v = Math.abs(data[i]);
        if (v > peak) peak = v;
      }
    }
    await ctx.close();
    return peak;
  } catch {
    return 1; // decoding failed — don't block the upload on the measurement
  }
}

export function AssistantView() {
  const [messages, setMessages] = useState<Msg[]>([
    {
      id: uid(),
      role: "bot",
      text: "Hello! I'm the ABC Hotel virtual receptionist. Ask me about rooms, amenities, or let me book a stay for you. You can type or use the mic.",
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const sessionId = useRef<string | null>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const mimeRef = useRef<{ mime: string; ext: string }>({
    mime: "",
    ext: "webm",
  });

  useEffect(() => {
    scrollRef.current?.scrollTo({
      top: scrollRef.current.scrollHeight,
      behavior: "smooth",
    });
  }, [messages]);

  async function sendText(text: string) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setInput("");
    const userMsg: Msg = { id: uid(), role: "user", text: trimmed };
    const pendingId = uid();
    setMessages((m) => [
      ...m,
      userMsg,
      { id: pendingId, role: "bot", text: "", pending: true },
    ]);
    setSending(true);
    try {
      const res = await api.chat(trimmed, sessionId.current);
      sessionId.current = res.session_id;
      setMessages((m) =>
        m.map((msg) =>
          msg.id === pendingId
            ? {
                ...msg,
                pending: false,
                text: res.reply,
                intent: res.intent,
                domain: res.domain,
                escalated: res.escalated,
              }
            : msg,
        ),
      );
    } catch {
      setMessages((m) =>
        m.map((msg) =>
          msg.id === pendingId
            ? {
                ...msg,
                pending: false,
                text: "⚠️ I couldn't reach the server. Make sure the backend is running and the knowledge base is built.",
              }
            : msg,
        ),
      );
    } finally {
      setSending(false);
    }
  }

  async function toggleRecording() {
    if (recording) {
      recorderRef.current?.stop();
      setRecording(false);
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });
      const picked = pickMimeType();
      mimeRef.current = picked;
      const recorder = picked.mime
        ? new MediaRecorder(stream, { mimeType: picked.mime })
        : new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data && e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = recorder.mimeType || picked.mime || "audio/webm";
        const blob = new Blob(chunksRef.current, { type });
        await sendVoice(blob);
      };
      // Timeslice so we still get data even on very short clips / Safari.
      recorder.start(250);
      recorderRef.current = recorder;
      setRecording(true);
    } catch {
      setMessages((m) => [
        ...m,
        {
          id: uid(),
          role: "bot",
          text: "🎙️ I couldn't access your microphone. Please grant permission, or just type your question.",
        },
      ]);
    }
  }

  async function sendVoice(blob: Blob) {
    // Guard against empty recordings (no data captured at all).
    if (blob.size < 1024) {
      setMessages((m) => [
        ...m,
        {
          id: uid(),
          role: "bot",
          text: "🎙️ I didn't catch any audio. Hold the mic button while you speak, then release — or just type your question.",
        },
      ]);
      return;
    }
    // Detect a silent capture (mic muted or wrong input device) before we make
    // the round-trip — this is the usual reason transcription comes back empty.
    const peak = await peakAmplitude(blob);
    if (peak < 0.01) {
      setMessages((m) => [
        ...m,
        {
          id: uid(),
          role: "bot",
          text: "🎙️ Your microphone recorded silence. Check that the right input device is selected and not muted in your system settings, then try again — or type your question.",
        },
      ]);
      return;
    }

    const pendingId = uid();
    setMessages((m) => [
      ...m,
      { id: uid(), role: "user", text: "Voice message", voice: true },
      { id: pendingId, role: "bot", text: "", pending: true },
    ]);
    setTranscribing(true);
    try {
      const res = await api.voice(
        blob,
        sessionId.current,
        `speech.${mimeRef.current.ext}`,
      );
      sessionId.current = res.session_id;
      setMessages((m) =>
        m.map((msg) => {
          if (msg.voice && msg.text === "Voice message" && msg.role === "user")
            return { ...msg, text: res.transcript };
          if (msg.id === pendingId)
            return {
              ...msg,
              pending: false,
              text: res.reply,
              intent: res.intent,
              domain: res.domain,
              escalated: res.escalated,
            };
          return msg;
        }),
      );
      if (res.audio_b64) {
        new Audio("data:audio/wav;base64," + res.audio_b64).play().catch(() => {});
      }
    } catch (err) {
      const detail =
        err instanceof ApiError && err.message
          ? err.message
          : "⚠️ I couldn't reach the server. Please try again or type instead.";
      setMessages((m) =>
        m.map((msg) =>
          msg.id === pendingId
            ? { ...msg, pending: false, text: detail }
            : msg,
        ),
      );
    } finally {
      setTranscribing(false);
    }
  }

  return (
    <div className="mx-auto grid h-[calc(100vh-9rem)] max-w-3xl grid-rows-[1fr_auto] gap-4">
      <Card glass className="flex min-h-0 flex-col overflow-hidden">
        <CardHeader className="flex-row items-center gap-3 border-b border-border/60">
          <div className="relative grid h-10 w-10 place-items-center rounded-xl bg-gradient-to-br from-primary to-accent">
            <Bot className="h-5 w-5 text-white" />
            <span className="absolute -bottom-0.5 -right-0.5 h-3 w-3 rounded-full border-2 border-card bg-success" />
          </div>
          <div>
            <CardTitle className="text-base">Front-Desk Agent</CardTitle>
            <CardDescription className="text-xs">
              Grounded in the hotel knowledge base · books real reservations
            </CardDescription>
          </div>
          <Badge variant="success" className="ml-auto hidden sm:inline-flex">
            <Sparkles className="h-3 w-3" /> Online
          </Badge>
        </CardHeader>

        <div
          ref={scrollRef}
          className="flex-1 space-y-4 overflow-y-auto p-4 sm:p-5"
        >
          <AnimatePresence initial={false}>
            {messages.map((m) => (
              <MessageBubble key={m.id} msg={m} />
            ))}
          </AnimatePresence>
        </div>
      </Card>

      <div className="space-y-3">
        {messages.length <= 1 && (
          <div className="flex flex-wrap gap-2">
            {SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => sendText(s)}
                className="rounded-full border border-border bg-card/60 px-3 py-1.5 text-xs text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
              >
                {s}
              </button>
            ))}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendText(input);
          }}
          className="glass-strong flex items-center gap-2 rounded-xl p-2"
        >
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              recording ? "Listening…" : "Ask about rooms, breakfast, parking…"
            }
            disabled={recording || transcribing}
            className="border-0 bg-transparent shadow-none focus-visible:ring-0"
            aria-label="Message"
          />
          <Button
            type="button"
            size="icon"
            variant={recording ? "destructive" : "ghost"}
            onClick={toggleRecording}
            disabled={transcribing}
            aria-label={recording ? "Stop recording" : "Start voice input"}
            className="relative"
          >
            {recording && (
              <span className="absolute inset-0 animate-pulse-ring rounded-lg bg-destructive/40" />
            )}
            {transcribing ? (
              <Loader2 className="h-5 w-5 animate-spin" />
            ) : recording ? (
              <Square className="h-4 w-4" />
            ) : (
              <Mic className="h-5 w-5" />
            )}
          </Button>
          <Button
            type="submit"
            size="icon"
            disabled={!input.trim() || sending || recording}
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </Button>
        </form>
      </div>
    </div>
  );
}

function MessageBubble({ msg }: { msg: Msg }) {
  const isUser = msg.role === "user";
  return (
    <motion.div
      initial={{ opacity: 0, y: 10, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ duration: 0.25 }}
      className={cn("flex gap-3", isUser && "flex-row-reverse")}
    >
      <div
        className={cn(
          "grid h-8 w-8 shrink-0 place-items-center rounded-full",
          isUser
            ? "bg-secondary"
            : "bg-gradient-to-br from-primary to-accent text-white",
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>
      <div className={cn("max-w-[80%] space-y-1", isUser && "items-end")}>
        <div
          className={cn(
            "rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
            isUser
              ? "rounded-tr-sm bg-primary text-primary-foreground"
              : "rounded-tl-sm border border-border bg-card",
          )}
        >
          {msg.pending ? (
            <span className="flex items-center gap-1 py-1">
              <Dot delay={0} />
              <Dot delay={0.15} />
              <Dot delay={0.3} />
            </span>
          ) : (
            <span className="whitespace-pre-wrap">{msg.text}</span>
          )}
        </div>
        {!isUser && !msg.pending && (msg.intent || msg.escalated) && (
          <div className="flex flex-wrap items-center gap-1.5 px-1">
            {msg.escalated && (
              <Badge variant="warning">
                <AlertTriangle className="h-3 w-3" /> Escalated
              </Badge>
            )}
            {msg.intent && (
              <span className="text-[11px] text-muted-foreground">
                intent: <span className="font-mono">{msg.intent}</span>
              </span>
            )}
            {msg.domain && (
              <span className="text-[11px] text-muted-foreground">
                · {msg.domain}
              </span>
            )}
          </div>
        )}
        {isUser && msg.voice && (
          <div className="flex items-center justify-end gap-1 px-1 text-[11px] text-muted-foreground">
            <Volume2 className="h-3 w-3" /> transcribed
          </div>
        )}
      </div>
    </motion.div>
  );
}

function Dot({ delay }: { delay: number }) {
  return (
    <motion.span
      className="h-1.5 w-1.5 rounded-full bg-muted-foreground"
      animate={{ opacity: [0.3, 1, 0.3], y: [0, -2, 0] }}
      transition={{ duration: 1, repeat: Infinity, delay }}
    />
  );
}
