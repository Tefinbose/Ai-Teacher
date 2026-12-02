"use client";

import { useCallback, useEffect, useState } from "react";
import { Activity, Bot, Clock, Cpu, RefreshCw, Zap } from "lucide-react";
import { Badge, Card, ErrorBanner, PageHeader, ProgressBar, StatCard } from "@/components/ui";
import { AIModel, apiFetch, apiList } from "@/lib/api";
import { ModelTestConsole } from "./ModelTestConsole";

export default function AIModelsPage() {
  const [models, setModels] = useState<AIModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [checkingId, setCheckingId] = useState<number | "all" | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setModels(await apiList<AIModel>("/ai-models/"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load AI models.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiList<AIModel>("/ai-models/")
      .then((res) => {
        if (!active) return;
        setModels(res);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load AI models.");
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
      const updated = await apiFetch<AIModel>(`/ai-models/${id}/check/`, { method: "POST" });
      setModels((prev) => prev.map((m) => (m.id === id ? updated : m)));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed.");
    } finally {
      setCheckingId(null);
    }
  }

  async function checkAll() {
    setCheckingId("all");
    try {
      const updated = await apiFetch<AIModel[]>("/ai-models/check-all/", { method: "POST" });
      setModels(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Health check failed.");
    } finally {
      setCheckingId(null);
    }
  }

  const totalRequests = models.reduce((s, m) => s + m.requests_today, 0);
  const avgLatency = models.length
    ? Math.round(models.reduce((s, m) => s + m.latency_ms, 0) / models.length)
    : 0;
  const online = models.filter((m) => m.status === "Online" || m.status === "Degraded").length;

  return (
    <>
      <PageHeader
        title="AI Model Status"
        description="Health of the LLMs powering the AI Teacher (Mistral, Qwen)."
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
        <StatCard label="Models Running" value={`${online}/${models.length}`} icon={Bot} accent="blue" />
        <StatCard label="Requests Today" value={totalRequests.toLocaleString()} icon={Activity} accent="violet" />
        <StatCard label="Avg Latency" value={`${avgLatency} ms`} icon={Zap} accent="cyan" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        {models.map((m) => (
          <Card key={m.id}>
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex size-11 items-center justify-center rounded-xl bg-linear-to-br from-brand-blue to-brand-violet text-lg font-bold text-white">
                  {m.name[0]}
                </span>
                <div>
                  <h2 className="font-semibold text-slate-900">{m.name}</h2>
                  <p className="text-xs text-slate-500">{m.version || m.model_id}</p>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Badge value={m.status} />
                <button
                  onClick={() => checkOne(m.id)}
                  disabled={checkingId !== null}
                  className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 disabled:opacity-60"
                >
                  {checkingId === m.id ? "Checking..." : "Ping"}
                </button>
              </div>
            </div>

            <p className="mt-4 text-sm text-slate-600">{m.role || "—"}</p>

            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
              <Metric icon={Clock} label="Latency" value={`${m.latency_ms} ms`} />
              <Metric icon={Activity} label="Requests" value={m.requests_today.toLocaleString()} />
              <Metric icon={Zap} label="Uptime" value={`${m.uptime}%`} />
              <Metric icon={Cpu} label="Context" value={m.context_window || "—"} />
            </dl>

            <div className="mt-4">
              <div className="mb-1.5 flex justify-between text-xs text-slate-500">
                <span>GPU usage</span>
                <span>{m.gpu_usage}%</span>
              </div>
              <ProgressBar value={m.gpu_usage} />
            </div>

            <p className="mt-4 truncate rounded-lg bg-slate-50 px-3 py-2 font-mono text-xs text-slate-500">
              {m.endpoint}
            </p>
            {m.last_error && (
              <p className="mt-2 truncate text-xs text-rose-600">{m.last_error}</p>
            )}
          </Card>
        ))}
      </div>

      <div className="mt-6">
        <ModelTestConsole models={models} />
      </div>
    </>
  );
}

function Metric({ icon: Icon, label, value }: { icon: typeof Clock; label: string; value: string }) {
  return (
    <div className="rounded-xl bg-slate-50 p-3">
      <dt className="flex items-center gap-1 text-xs text-slate-500">
        <Icon className="size-3.5" /> {label}
      </dt>
      <dd className="mt-1 font-semibold text-slate-900">{value}</dd>
    </div>
  );
}
