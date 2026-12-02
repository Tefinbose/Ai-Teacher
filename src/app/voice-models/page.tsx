"use client";

import { useCallback, useEffect, useState } from "react";
import { AudioLines, Mic, RefreshCw, Volume2 } from "lucide-react";
import { Badge, Card, CardTitle, ErrorBanner, PageHeader, StatCard, StatusDot } from "@/components/ui";
import { apiFetch, apiList, VoiceModel } from "@/lib/api";

export default function VoiceModelsPage() {
  const [models, setModels] = useState<VoiceModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [checkingId, setCheckingId] = useState<number | "all" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setModels(await apiList<VoiceModel>("/voice-models/"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load voice models.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiList<VoiceModel>("/voice-models/")
      .then((res) => {
        if (!active) return;
        setModels(res);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load voice models.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  async function checkOne(id: number) {
    setCheckingId(id);
    try {
      const updated = await apiFetch<VoiceModel>(`/voice-models/${id}/check/`, { method: "POST" });
      setModels((prev) => prev.map((v) => (v.id === id ? updated : v)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed.");
    } finally {
      setCheckingId(null);
    }
  }

  async function checkAll() {
    setCheckingId("all");
    try {
      const updated = await apiFetch<VoiceModel[]>("/voice-models/check-all/", { method: "POST" });
      setModels(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed.");
    } finally {
      setCheckingId(null);
    }
  }

  const stt = models.filter((v) => v.type === "Speech-to-Text");
  const tts = models.filter((v) => v.type === "Text-to-Speech");
  const online = models.filter((v) => v.status === "Online").length;

  return (
    <>
      <PageHeader
        title="Voice Model Status"
        description="Speech-to-text and text-to-speech services used for voice lessons."
        action={
          <button
            onClick={checkAll}
            disabled={checkingId !== null || loading}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-3.5 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            <RefreshCw className={`size-4 ${checkingId === "all" ? "animate-spin" : ""}`} />
            Check All
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="grid gap-4 sm:grid-cols-3">
        <StatCard label="Models Online" value={`${online}/${models.length}`} icon={AudioLines} accent="blue" />
        <StatCard label="Speech-to-Text" value={stt.length} hint="Student voice input" icon={Mic} accent="violet" />
        <StatCard label="Text-to-Speech" value={tts.length} hint="AI teacher voice" icon={Volume2} accent="cyan" />
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-3">
        {models.map((v) => (
          <Card key={v.id}>
            <div className="flex items-center justify-between">
              <span className="flex size-10 items-center justify-center rounded-xl bg-brand-cyan/15 text-sky-600">
                {v.type === "Speech-to-Text" ? <Mic className="size-5" /> : <Volume2 className="size-5" />}
              </span>
              <div className="flex items-center gap-2">
                <StatusDot status={v.status} />
                <Badge value={v.status} />
              </div>
            </div>
            <div className="mt-4 flex items-center justify-between gap-2">
              <div>
                <h2 className="font-semibold text-slate-900">{v.name}</h2>
                <p className="text-xs text-slate-500">{v.type}</p>
              </div>
              <button
                onClick={() => checkOne(v.id)}
                disabled={checkingId !== null}
                className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
              >
                {checkingId === v.id ? "..." : "Ping"}
              </button>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Latency</p>
                <p className="font-semibold text-slate-900">{v.latency_ms ? `${v.latency_ms} ms` : "—"}</p>
              </div>
              <div className="rounded-xl bg-slate-50 p-3">
                <p className="text-xs text-slate-500">Used today</p>
                <p className="font-semibold text-slate-900">{v.usage_today.toLocaleString()}</p>
              </div>
            </div>
            <p className="mt-3 text-xs text-slate-500">Languages: {v.languages || "—"}</p>
            {v.last_error && <p className="mt-1 truncate text-xs text-rose-600">{v.last_error}</p>}
          </Card>
        ))}
      </div>

      <Card className="mt-6">
        <CardTitle>Voice Pipeline</CardTitle>
        <div className="flex flex-col items-stretch gap-3 text-sm md:flex-row md:items-center">
          {["Student speaks", "Whisper (STT)", "Mistral / Qwen", "Piper (TTS)", "AI Teacher replies"].map(
            (step, i, arr) => (
              <div key={step} className="flex flex-1 items-center gap-3">
                <div className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-center font-medium text-slate-700">
                  {step}
                </div>
                {i < arr.length - 1 && <span className="hidden text-slate-400 md:inline">→</span>}
              </div>
            ),
          )}
        </div>
      </Card>
    </>
  );
}
