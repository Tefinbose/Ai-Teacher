"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { BookOpen, Database, GraduationCap, Layers, RefreshCw } from "lucide-react";
import { Badge, Card, CardTitle, ErrorBanner, PageHeader, ProgressBar, StatCard } from "@/components/ui";
import { apiFetch, DashboardSummary } from "@/lib/api";

export default function DashboardPage() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setSummary(await apiFetch<DashboardSummary>("/dashboard/summary/"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch<DashboardSummary>("/dashboard/summary/")
      .then((sum) => {
        if (!active) return;
        setSummary(sum);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const counts = summary?.counts;

  return (
    <>
      <PageHeader
        title="SCERT AI Teacher Overview"
        description="Classes 1–12 curriculum, Qdrant RAG knowledge base, and student learning progress."
        action={
          <button
            onClick={load}
            disabled={loading}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Students"
          value={counts?.students ?? "—"}
          hint={counts ? `${counts.active_students} active` : undefined}
          icon={GraduationCap}
          accent="blue"
        />
        <StatCard
          label="SCERT Subjects"
          value={counts?.subjects ?? "—"}
          hint="Classes 1–12"
          icon={Layers}
          accent="violet"
        />
        <StatCard
          label="Chapters & Lessons"
          value={counts?.lessons ?? "—"}
          hint={counts ? `${counts.published_lessons} published` : undefined}
          icon={BookOpen}
          accent="green"
        />
        <StatCard
          label="Indexed Materials"
          value={counts?.indexed_documents ?? "—"}
          hint={counts ? `${counts.documents} total uploaded · ${summary?.qdrant.collections ?? 0} collections` : undefined}
          icon={Database}
          accent="cyan"
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card className="p-0">
          <div className="p-5 pb-0">
            <CardTitle
              action={
                <Link href="/students" className="text-sm font-medium text-brand-blue hover:underline">
                  View all
                </Link>
              }
            >
              Students
            </CardTitle>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="px-5 py-3 font-medium">Name</th>
                  <th className="px-5 py-3 font-medium">Class</th>
                  <th className="px-5 py-3 font-medium">Progress</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(summary?.recent_students ?? []).map((s) => (
                  <tr key={s.id}>
                    <td className="px-5 py-3 whitespace-nowrap">
                      <p className="font-medium text-slate-900">{s.name}</p>
                      <p className="text-xs text-slate-500">{s.email}</p>
                    </td>
                    <td className="px-5 py-3 text-slate-600">Class {s.grade}</td>
                    <td className="px-5 py-3">
                      <div className="flex w-32 items-center gap-2">
                        <ProgressBar value={s.progress} />
                        <span className="text-xs text-slate-500">{s.progress}%</span>
                      </div>
                    </td>
                    <td className="px-5 py-3">
                      <Badge value={s.status} />
                    </td>
                  </tr>
                ))}
                {!loading && summary?.recent_students.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-5 py-8 text-center text-slate-400">
                      No students yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>

        <Card className="p-0">
          <div className="p-5 pb-0">
            <CardTitle
              action={
                <Link href="/knowledge-base" className="text-sm font-medium text-brand-blue hover:underline">
                  Manage RAG
                </Link>
              }
            >
              Recent SCERT Textbooks & Notes
            </CardTitle>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="px-5 py-3 font-medium">Title</th>
                  <th className="px-5 py-3 font-medium">Subject</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(summary?.recent_documents ?? []).map((d) => (
                  <tr key={d.id}>
                    <td className="px-5 py-3 font-medium text-slate-900">{d.title}</td>
                    <td className="px-5 py-3 text-slate-600">{d.subject__name}</td>
                    <td className="px-5 py-3">
                      <Badge value={d.status} />
                    </td>
                  </tr>
                ))}
                {!loading && summary?.recent_documents.length === 0 && (
                  <tr>
                    <td colSpan={3} className="px-5 py-8 text-center text-slate-400">
                      No textbook PDFs uploaded yet.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
