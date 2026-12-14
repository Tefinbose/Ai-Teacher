"use client";

import { useCallback, useEffect, useState } from "react";
import { BookOpen, FileText, GraduationCap, RefreshCw, TrendingUp } from "lucide-react";
import {
  Badge,
  Card,
  CardTitle,
  ErrorBanner,
  PageHeader,
  ProgressBar,
  StatCard,
} from "@/components/ui";
import { apiFetch, ReportsData } from "@/lib/api";

export default function ReportsPage() {
  const [data, setData] = useState<ReportsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await apiFetch<ReportsData>("/reports/"));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load reports.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    apiFetch<ReportsData>("/reports/")
      .then((res) => {
        if (!active) return;
        setData(res);
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load reports.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const totalStudents = (data?.progress_by_grade ?? []).reduce((s, r) => s + r.students, 0);
  const totalLessons = (data?.lessons_by_subject ?? []).reduce((s, r) => s + r.lesson_count, 0);
  const totalDocs = (data?.lessons_by_subject ?? []).reduce((s, r) => s + r.document_count, 0);
  const avgProgress = data?.progress_by_grade.length
    ? Math.round(
        data.progress_by_grade.reduce((s, g) => s + (g.avg_progress ?? 0), 0) /
          data.progress_by_grade.length,
      )
    : 0;

  return (
    <>
      <PageHeader
        title="Reports"
        description="SCERT student progress, curriculum coverage, and Qdrant indexing metrics."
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
        <StatCard label="Total Students" value={totalStudents} icon={GraduationCap} accent="blue" />
        <StatCard label="Avg. Progress" value={`${avgProgress}%`} hint="Across active classes" icon={TrendingUp} accent="green" />
        <StatCard label="Total Lessons" value={totalLessons} icon={BookOpen} accent="violet" />
        <StatCard label="Uploaded Materials" value={totalDocs} icon={FileText} accent="cyan" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Average Progress by Class</CardTitle>
          {data?.progress_by_grade.length ? (
            <ul className="space-y-4">
              {data.progress_by_grade.map((g) => {
                const pct = Math.round(g.avg_progress ?? 0);
                return (
                  <li key={g.grade}>
                    <div className="mb-1.5 flex justify-between text-sm">
                      <span className="text-slate-700">
                        Class {g.grade} <span className="text-xs text-slate-400">({g.students} student{g.students === 1 ? "" : "s"})</span>
                      </span>
                      <span className="font-medium text-slate-900">{pct}%</span>
                    </div>
                    <ProgressBar value={pct} />
                  </li>
                );
              })}
            </ul>
          ) : (
            <p className="py-12 text-center text-sm text-slate-400">No student progress recorded yet.</p>
          )}
        </Card>

        <Card>
          <CardTitle>Documents by Indexing Status</CardTitle>
          {data && data.documents_by_status.length > 0 ? (
            <div className="flex flex-wrap gap-3">
              {data.documents_by_status.map((d) => (
                <div key={d.status} className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm">
                  <Badge value={d.status} />
                  <span className="font-semibold text-slate-800">{d.count}</span>
                </div>
              ))}
            </div>
          ) : (
            <p className="py-12 text-center text-sm text-slate-400">No textbook PDFs uploaded yet.</p>
          )}
        </Card>
      </div>

      <Card className="mt-6 p-0">
        <div className="p-5 pb-0">
          <CardTitle>SCERT Subjects &amp; Materials</CardTitle>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
              <tr>
                <th className="px-5 py-3 font-medium">Subject</th>
                <th className="px-5 py-3 font-medium">Class</th>
                <th className="px-5 py-3 font-medium">Lessons</th>
                <th className="px-5 py-3 font-medium">Uploaded Materials</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(data?.lessons_by_subject ?? []).map((s) => (
                <tr key={s.id}>
                  <td className="px-5 py-3 font-medium text-slate-900">{s.name}</td>
                  <td className="px-5 py-3 text-slate-600">Class {s.grade}</td>
                  <td className="px-5 py-3 text-slate-600">{s.lesson_count}</td>
                  <td className="px-5 py-3 text-slate-600">{s.document_count}</td>
                </tr>
              ))}
              {!loading && (data?.lessons_by_subject ?? []).length === 0 && (
                <tr>
                  <td colSpan={4} className="px-5 py-8 text-center text-slate-400">
                    No subjects configured yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>
    </>
  );
}
