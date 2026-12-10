"use client";

import { useEffect, useRef, useState } from "react";
import {
  AudioLines,
  Bot,
  CircleCheck,
  FileText,
  Loader,
  Mic,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { Badge, StatusDot } from "@/components/ui";
import {
  AIModel,
  analyzeDocument,
  apiFetch,
  apiList,
  askDocument,
  KBDocument,
  synthesizePiperSpeech,
  VoiceModel,
} from "@/lib/api";

type Message = {
  id: string;
  role: "assistant" | "user";
  text: string;
  responseType?: "verified_answer" | "clarification" | "not_in_document" | "error";
  verified?: boolean;
  citations?: number[];
  evidence?: string;
  source?: string;
  audioUrl?: string;
};

type SpeechRecognitionLike = {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
};

function getSpeechRecognitionCtor(): (new () => SpeechRecognitionLike) | null {
  if (typeof window === "undefined") return null;
  const w = window as unknown as Record<string, unknown>;
  return (w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null) as
    | (new () => SpeechRecognitionLike)
    | null;
}

function serviceOrigin(endpoint: string | undefined): string | null {
  if (!endpoint) return null;
  try {
    return new URL(endpoint).origin;
  } catch {
    return null;
  }
}

function base64ToBlobUrl(b64: string, mime = "audio/wav"): string {
  const binary = atob(b64);
  const bytes = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return URL.createObjectURL(new Blob([bytes], { type: mime }));
}

async function transcribeWithWhisper(whisper: VoiceModel | undefined, blob: Blob): Promise<string | null> {
  const origin = serviceOrigin(whisper?.endpoint);
  if (!origin) return null;

  for (const path of ["/v1/audio/transcriptions", "/asr", "/inference"]) {
    try {
      const form = new FormData();
      form.append("file", blob, "speech.webm");
      form.append("model", "whisper-large-v3");
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 6000);
      const res = await fetch(`${origin}${path}`, { method: "POST", body: form, signal: ctrl.signal });
      clearTimeout(timer);
      if (!res.ok) continue;
      const data = (await res.json()) as { text?: string };
      if (data.text?.trim()) return data.text.trim();
    } catch {
      // Fall through to browser speech recognition.
    }
  }
  return null;
}

export function DocumentVoiceModal({
  doc: initialDoc,
  moduleName,
  subjectName,
  onClose,
}: {
  doc: KBDocument;
  moduleName: string;
  subjectName?: string;
  onClose: () => void;
}) {
  const [doc, setDoc] = useState<KBDocument>(initialDoc);
  const [voiceModels, setVoiceModels] = useState<VoiceModel[]>([]);
  const [qwenModel, setQwenModel] = useState<AIModel | null>(null);
  const [metaLoading, setMetaLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);

  const [messages, setMessages] = useState<Message[]>([
    {
      id: "welcome",
      role: "assistant",
      text: `Ask any question about "${initialDoc.title}" (${moduleName}). Qwen will answer strictly from this document—or ask a clarification question if something is unclear or not covered—and Piper TTS will read verified answers aloud.`,
      source: "Qwen · Strict Grounding",
    },
  ]);
  const [input, setInput] = useState("");
  const [recording, setRecording] = useState(false);
  const [transcribing, setTranscribing] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [speakingId, setSpeakingId] = useState<string | null>(null);
  const [synthesizingId, setSynthesizingId] = useState<string | null>(null);
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [voiceHint, setVoiceHint] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const recordedChunksRef = useRef<Blob[]>([]);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);
  const browserTranscriptRef = useRef<string>("");
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const blobUrlsRef = useRef<string[]>([]);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const msgSeqRef = useRef(0);

  const whisper = voiceModels.find((v) => v.slug === "whisper" || v.type === "Speech-to-Text");
  const piper = voiceModels.find((v) => v.slug === "piper" || v.type === "Text-to-Speech");

  useEffect(() => {
    let active = true;
    const urls = blobUrlsRef.current;

    Promise.all([
      apiFetch<KBDocument>(`/documents/${initialDoc.id}/`).catch(() => initialDoc),
      apiList<VoiceModel>("/voice-models/").catch(() => [] as VoiceModel[]),
      apiList<AIModel>("/ai-models/").catch(() => [] as AIModel[]),
    ])
      .then(([freshDoc, vModels, lModels]) => {
        if (!active) return;
        setDoc(freshDoc);
        setVoiceModels(vModels);
        const qwen =
          lModels.find((m) => m.slug === "qwen") ??
          lModels.find((m) => m.name.toLowerCase().includes("qwen")) ??
          null;
        setQwenModel(qwen);
      })
      .finally(() => {
        if (active) setMetaLoading(false);
      });

    return () => {
      active = false;
      recognitionRef.current?.stop();
      if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
        mediaRecorderRef.current.stop();
      }
      audioRef.current?.pause();
      for (const u of urls) {
        URL.revokeObjectURL(u);
      }
    };
  }, [initialDoc]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, thinking]);

  function stopSpeaking() {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
    setSpeakingId(null);
  }

  async function playAudioUrl(messageId: string, url: string) {
    stopSpeaking();
    setSpeakingId(messageId);
    const audio = new Audio(url);
    audioRef.current = audio;
    audio.onended = () => setSpeakingId(null);
    audio.onerror = () => setSpeakingId(null);
    await audio.play().catch(() => setSpeakingId(null));
  }

  async function handleListenClick(msg: Message) {
    if (speakingId === msg.id) {
      stopSpeaking();
      return;
    }
    if (msg.audioUrl) {
      await playAudioUrl(msg.id, msg.audioUrl);
      return;
    }

    setSynthesizingId(msg.id);
    setVoiceHint(null);
    try {
      const tts = await synthesizePiperSpeech(msg.text);
      const url = base64ToBlobUrl(tts.audio_base64, tts.mime_type);
      blobUrlsRef.current.push(url);
      setMessages((prev) => prev.map((m) => (m.id === msg.id ? { ...m, audioUrl: url } : m)));
      await playAudioUrl(msg.id, url);
    } catch (err) {
      setVoiceHint(err instanceof Error ? err.message : "Piper TTS could not synthesize speech.");
    } finally {
      setSynthesizingId(null);
    }
  }

  async function handleAnalyze() {
    setAnalyzing(true);
    setVoiceHint(null);
    try {
      const updated = await analyzeDocument(doc.id);
      setDoc(updated);
    } catch (err) {
      setVoiceHint(err instanceof Error ? err.message : "Document analysis failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  async function sendQuestion(rawQuestion: string) {
    const question = rawQuestion.trim();
    if (!question || thinking) return;

    const history = messages
      .filter((m) => m.id !== "welcome" && m.responseType !== "error")
      .slice(-6)
      .map((m) => ({ role: m.role, content: m.text }));

    msgSeqRef.current += 1;
    const userMsg: Message = { id: `u-${msgSeqRef.current}`, role: "user", text: question };
    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setThinking(true);
    setVoiceHint(null);

    try {
      const res = await askDocument(doc.id, { question, history, tts: autoSpeak });

      let audioUrl: string | undefined;
      if (res.verified && res.audio_base64) {
        audioUrl = base64ToBlobUrl(res.audio_base64, res.audio_mime || "audio/wav");
        blobUrlsRef.current.push(audioUrl);
      }

      msgSeqRef.current += 1;
      const assistantMsg: Message = {
        id: `a-${msgSeqRef.current}`,
        role: "assistant",
        text: res.reply || "Could you clarify your question about this document?",
        responseType: res.response_type,
        verified: res.verified,
        citations: res.citations,
        evidence: res.evidence,
        source: res.verified
          ? `${res.model ?? "Qwen"} · Verified${res.tts_voice ? ` · Piper (${res.tts_voice})` : ""}`
          : `${res.model ?? "Qwen"} · Clarification`,
        audioUrl,
      };
      setMessages((prev) => [...prev, assistantMsg]);

      if (res.verified && audioUrl && autoSpeak) {
        void playAudioUrl(assistantMsg.id, audioUrl);
      }
      if (res.tts_error) {
        setVoiceHint(res.tts_error);
      }
    } catch (err) {
      msgSeqRef.current += 1;
      setMessages((prev) => [
        ...prev,
        {
          id: `e-${msgSeqRef.current}`,
          role: "assistant",
          responseType: "error",
          verified: false,
          text:
            err instanceof Error
              ? err.message
              : "Qwen service is currently unreachable. Start Qwen (e.g. via Ollama or port 8002) and try again.",
          source: "Connection error",
        },
      ]);
    } finally {
      setThinking(false);
    }
  }

  async function startRecording() {
    stopSpeaking();
    setVoiceHint(null);
    browserTranscriptRef.current = "";
    recordedChunksRef.current = [];

    const SpeechCtor = getSpeechRecognitionCtor();
    if (SpeechCtor) {
      try {
        const rec = new SpeechCtor();
        rec.lang = "en-US";
        rec.interimResults = true;
        rec.continuous = true;
        rec.onresult = (event) => {
          let combined = "";
          for (let i = 0; i < event.results.length; i += 1) {
            combined += event.results[i][0].transcript + " ";
          }
          browserTranscriptRef.current = combined.trim();
          setInput(browserTranscriptRef.current);
        };
        rec.onerror = () => {};
        recognitionRef.current = rec;
        rec.start();
      } catch {
        recognitionRef.current = null;
      }
    }

    if (typeof navigator !== "undefined" && navigator.mediaDevices?.getUserMedia) {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        const recorder = new MediaRecorder(stream);
        recorder.ondataavailable = (e) => {
          if (e.data.size > 0) recordedChunksRef.current.push(e.data);
        };
        recorder.onstop = async () => {
          stream.getTracks().forEach((t) => t.stop());
          recognitionRef.current?.stop();
          const blob = new Blob(recordedChunksRef.current, { type: "audio/webm" });

          setTranscribing(true);
          let transcript: string | null = null;
          if (whisper && whisper.status !== "Offline" && blob.size > 0) {
            transcript = await transcribeWithWhisper(whisper, blob);
          }
          if (!transcript && browserTranscriptRef.current) {
            transcript = browserTranscriptRef.current;
          }
          setTranscribing(false);

          if (transcript) {
            setInput(transcript);
            void sendQuestion(transcript);
          } else {
            setVoiceHint("Could not transcribe speech. Please try again or type your question below.");
          }
        };
        mediaRecorderRef.current = recorder;
        recorder.start();
        setRecording(true);
        return;
      } catch {
        recognitionRef.current?.stop();
        setVoiceHint("Microphone permission was denied or unavailable.");
        return;
      }
    }

    if (recognitionRef.current) {
      setRecording(true);
    } else {
      setVoiceHint("Voice capture is not supported in this browser.");
    }
  }

  function stopRecording() {
    setRecording(false);
    if (mediaRecorderRef.current && mediaRecorderRef.current.state !== "inactive") {
      mediaRecorderRef.current.stop();
      return;
    }
    recognitionRef.current?.stop();
    if (browserTranscriptRef.current) {
      void sendQuestion(browserTranscriptRef.current);
    }
  }

  const topics = doc.key_topics ?? [];
  const suggestions = doc.suggested_questions ?? [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
        {/* Header */}
        <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <div className="flex min-w-0 items-center gap-3">
            <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-linear-to-br from-brand-blue via-brand-violet to-brand-cyan text-white shadow-sm">
              <Sparkles className="size-5" />
            </span>
            <div className="min-w-0">
              <h3 className="truncate font-semibold text-slate-900">{doc.title}</h3>
              <p className="truncate text-xs text-slate-500">
                {subjectName ?? doc.subject_name} · {moduleName} ·{" "}
                {metaLoading ? "Loading…" : `${doc.chunk_count} chunk${doc.chunk_count === 1 ? "" : "s"}`}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close voice interaction"
            className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100"
          >
            <X className="size-5" />
          </button>
        </div>

        {/* Qwen + Piper status bar */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/80 px-5 py-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-3">
            <span className="inline-flex items-center gap-1.5 text-slate-600">
              <Bot className="size-3.5 text-brand-blue" />
              <span className="font-medium">{qwenModel?.name ?? "Qwen"}</span>
              <StatusDot status={qwenModel?.status ?? "Online"} />
              <Badge value={qwenModel?.status ?? "Ready"} />
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-600">
              <Volume2 className="size-3.5 text-sky-600" />
              <span className="font-medium">{piper?.name ?? "Piper TTS"}</span>
              <StatusDot status={piper?.status ?? "Online"} />
              <Badge value={piper?.status ?? "Online"} />
            </span>
            <span className="inline-flex items-center gap-1.5 text-slate-600">
              <AudioLines className="size-3.5 text-brand-violet" />
              <span className="font-medium">{whisper?.name ?? "Whisper"}</span>
              <StatusDot status={whisper?.status ?? "Offline"} />
            </span>
          </div>

          <button
            type="button"
            onClick={() => {
              if (autoSpeak) stopSpeaking();
              setAutoSpeak((v) => !v);
            }}
            title={autoSpeak ? "Disable auto Piper TTS playback" : "Enable auto Piper TTS playback"}
            className="inline-flex h-7 items-center gap-1 rounded-md border border-slate-200 bg-white px-2 text-slate-600 hover:bg-slate-50"
          >
            {autoSpeak ? <Volume2 className="size-3.5 text-brand-blue" /> : <VolumeX className="size-3.5" />}
            <span>{autoSpeak ? "Piper Auto-Play" : "Muted"}</span>
          </button>
        </div>

        {/* Document Analysis Summary Banner */}
        <div className="border-b border-slate-100 bg-slate-50/40 px-5 py-3 text-xs">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-1.5 font-semibold text-slate-700">
                <FileText className="size-3.5 text-brand-violet" />
                <span>Document Analysis</span>
                {doc.analyzed_by && (
                  <span className="font-normal text-slate-400">({doc.analyzed_by})</span>
                )}
              </div>
              <p className="mt-1 line-clamp-2 text-slate-600">
                {doc.summary || "Click Analyse with Qwen to extract a grounded summary and topics."}
              </p>
              {topics.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {topics.map((t) => (
                    <span
                      key={t}
                      className="rounded-full bg-brand-violet/10 px-2 py-0.5 text-[11px] font-medium text-brand-violet"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              )}
            </div>
            <button
              type="button"
              onClick={() => void handleAnalyze()}
              disabled={analyzing}
              className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
            >
              <RefreshCw className={`size-3 ${analyzing ? "animate-spin" : ""}`} />
              {analyzing ? "Analysing…" : "Analyse with Qwen"}
            </button>
          </div>

          {suggestions.length > 0 && messages.length <= 1 && (
            <div className="mt-2.5 flex flex-wrap gap-1.5">
              {suggestions.map((q) => (
                <button
                  key={q}
                  type="button"
                  onClick={() => void sendQuestion(q)}
                  className="rounded-lg border border-brand-blue/20 bg-white px-2.5 py-1 text-left text-[11px] text-brand-blue hover:bg-brand-blue/5"
                >
                  {q}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Messages */}
        <div ref={scrollRef} className="flex-1 space-y-3 overflow-y-auto p-5">
          {messages.map((m) => (
            <div key={m.id} className={`flex ${m.role === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  m.role === "user"
                    ? "bg-brand-blue text-white"
                    : m.responseType === "error"
                      ? "border border-rose-200 bg-rose-50 text-rose-800"
                      : m.responseType === "clarification" || m.responseType === "not_in_document"
                        ? "border border-amber-200 bg-amber-50/70 text-slate-800"
                        : "border border-slate-200 bg-slate-50 text-slate-800"
                }`}
              >
                {m.role === "assistant" && m.responseType && m.responseType !== "error" && (
                  <div className="mb-1.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                    {m.verified ? (
                      <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2 py-0.5 font-medium text-emerald-700">
                        <CircleCheck className="size-3" /> Verified from document
                      </span>
                    ) : (
                      <span className="inline-flex items-center rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-800">
                        {m.responseType === "not_in_document"
                          ? "Not in document · Clarification"
                          : "Clarification requested"}
                      </span>
                    )}
                    {m.citations?.map((c) => (
                      <span
                        key={c}
                        className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] text-slate-600 ring-1 ring-slate-200"
                      >
                        Chunk #{c}
                      </span>
                    ))}
                  </div>
                )}

                <p className="whitespace-pre-wrap">{m.text}</p>

                {m.evidence && m.verified && (
                  <blockquote className="mt-2 border-l-2 border-brand-blue/40 pl-2.5 text-xs italic text-slate-500">
                    “{m.evidence}”
                  </blockquote>
                )}

                {m.audioUrl && (
                  <audio controls src={m.audioUrl} className="mt-2.5 h-8 w-full max-w-xs" />
                )}

                {m.role === "assistant" && m.id !== "welcome" && m.responseType !== "error" && (
                  <div className="mt-2 flex items-center justify-between gap-3 text-[11px] text-slate-400">
                    <span>{m.source ?? "Qwen"}</span>
                    {m.verified && (
                      <button
                        type="button"
                        disabled={synthesizingId === m.id}
                        onClick={() => void handleListenClick(m)}
                        className="inline-flex items-center gap-1 font-medium text-brand-blue hover:underline disabled:opacity-60"
                      >
                        {synthesizingId === m.id ? (
                          <Loader className="size-3.5 animate-spin" />
                        ) : (
                          <Volume2 className="size-3.5" />
                        )}
                        {speakingId === m.id ? "Stop" : "Play Piper Audio"}
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {(transcribing || thinking) && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader className="size-3.5 animate-spin text-brand-violet" />
              {transcribing
                ? "Transcribing speech…"
                : "Qwen is checking document chunks & verifying answer…"}
            </div>
          )}
        </div>

        {voiceHint && (
          <div className="mx-5 mb-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-800">
            {voiceHint}
          </div>
        )}

        {/* Controls */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendQuestion(input);
          }}
          className="flex items-center gap-2 border-t border-slate-200 bg-white px-5 py-4"
        >
          <button
            type="button"
            onClick={recording ? stopRecording : () => void startRecording()}
            disabled={transcribing || thinking}
            title={recording ? "Stop recording" : "Ask with microphone"}
            aria-label={recording ? "Stop recording" : "Start voice recording"}
            className={`inline-flex size-10 shrink-0 items-center justify-center rounded-xl transition disabled:opacity-60 ${
              recording
                ? "animate-pulse bg-rose-600 text-white shadow-md shadow-rose-600/30"
                : "bg-brand-violet/10 text-brand-violet hover:bg-brand-violet hover:text-white"
            }`}
          >
            {recording ? <Square className="size-4" /> : <Mic className="size-4" />}
          </button>

          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={
              recording ? "Listening… click stop when done" : `Ask a question strictly about "${doc.title}"…`
            }
            className="h-10 flex-1 rounded-xl border border-slate-200 px-3.5 text-sm outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
          />

          <button
            type="submit"
            disabled={!input.trim() || thinking || recording}
            className="inline-flex h-10 items-center justify-center gap-1.5 rounded-xl bg-brand-blue px-4 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            <Send className="size-4" />
            Ask
          </button>
        </form>
      </div>
    </div>
  );
}
