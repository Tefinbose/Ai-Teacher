"use client";

import { useState } from "react";
import { Loader, Send } from "lucide-react";
import { Card, CardTitle } from "@/components/ui";
import { AIModel, apiFetch } from "@/lib/api";

export function ModelTestConsole({ models }: { models: AIModel[] }) {
  const [selectedId, setSelectedId] = useState<string>(models[0] ? String(models[0].id) : "");
  const [prompt, setPrompt] = useState("Explain photosynthesis to a Grade 8 student.");
  const [reply, setReply] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [latency, setLatency] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);

  const activeId = selectedId || (models[0] ? String(models[0].id) : "");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim() || !activeId) return;
    setLoading(true);
    setReply(null);
    setError(null);
    setLatency(null);

    try {
      const res = await apiFetch<{ ok: boolean; reply?: string; error?: string; latency_ms?: number }>(
        `/ai-models/${activeId}/test/`,
        {
          method: "POST",
          body: JSON.stringify({ prompt }),
        },
      );
      setLatency(res.latency_ms ?? null);
      if (res.ok) {
        setReply(res.reply ?? "");
      } else {
        setError(res.error ?? "Model server returned an error.");
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to call test endpoint.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <CardTitle>Test a Model (Live via Django)</CardTitle>
      <form onSubmit={handleSubmit} className="flex flex-col gap-3 sm:flex-row">
        <select
          value={activeId}
          onChange={(e) => setSelectedId(e.target.value)}
          disabled={models.length === 0}
          className="h-10 rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-brand-blue"
        >
          {models.map((m) => (
            <option key={m.id} value={m.id}>
              {m.name}
            </option>
          ))}
        </select>
        <input
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          className="h-10 flex-1 rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
          placeholder="Type a prompt..."
        />
        <button
          disabled={loading || !activeId}
          className="inline-flex h-10 items-center justify-center gap-2 rounded-lg bg-linear-to-r from-brand-blue to-brand-violet px-4 text-sm font-medium text-white disabled:opacity-60"
        >
          {loading ? <Loader className="size-4 animate-spin" /> : <Send className="size-4" />}
          Send
        </button>
      </form>
      {reply && (
        <div className="mt-4 rounded-xl bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
          <p>{reply}</p>
          {latency !== null && <p className="mt-2 text-xs text-slate-400">Latency: {latency} ms</p>}
        </div>
      )}
      {error && (
        <p className="mt-4 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
          {error}
        </p>
      )}
    </Card>
  );
}
