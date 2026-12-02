"use client";

import { useCallback, useEffect, useState } from "react";
import { BookOpen, FileText, GraduationCap, RefreshCw, TrendingUp } from "lucide-react";
import {
  Badge,
  BarChart,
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

  const totalStudents = (data?.students_by_school ?? []).reduce((s, r) => s + r.students_count, 0);
  const totalLessons = (data?.lessons_by_subject ?? []).reduce((s, r) => s + r.lesson_count, 0);
  const totalDocs = (data?.lessons_by_subject ?? []).reduce((s, r) => s + r.document_count, 0);
  const avgProgress = data?.progress_by_grade.length
    ? Math.round(
        data.progress_by_grade.reduce((s, g) => s + (g.avg_progress ?? 0), 0) /
          data.progress_by_grade.length,
      )
    : 0;
  const totalAiRequests = (data?.ai_usage ?? []).reduce((s, m) => s + m.requests_today, 0);

  return (
    <>
      <PageHeader
        title="Reports"
        description="Live aggregated learning and usage metrics from Django."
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
        <StatCard label="Avg. Progress" value={`${avgProgress}%`} hint="Across all grades" icon={TrendingUp} accent="green" />
        <StatCard label="Total Lessons" value={totalLessons} icon={BookOpen} accent="violet" />
        <StatCard label="Uploaded Materials" value={totalDocs} icon={FileText} accent="cyan" />
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Card>
          <CardTitle>Students by School</CardTitle>
          {data?.students_by_school.length ? (
            <BarChart
              data={data.students_by_school.map((s) => ({
                label: s.name.split(" ")[0],
                value: s.students_count,
              }))}
            />
          ) : (
            <p className="py-12 text-center text-sm text-slate-400">No school data yet.</p>
          )}
        </Card>

        <Card>
          <CardTitle>Average Progress by Grade</CardTitle>
          <ul className="space-y-4">
            {(data?.progress_by_grade ?? []).map((g) => {
              const pct = Math.round(g.avg_progress ?? 0);
              return (
                <li key={g.grade}>
                  <div className="mb-1.5 flex justify-between text-sm">
                    <span className="text-slate-700">
                      Grade {g.grade} <span className="text-xs text-slate-400">({g.students} students)</span>
                    </span>
                    <span className="font-medium text-slate-900">{pct}%</span>
                  </div>
                  <ProgressBar value={pct} />
                </li>
              );
            })}
          </ul>
        </Card>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Card>
          <CardTitle>AI Usage Today</CardTitle>
          <ul className="space-y-4">
            {(data?.ai_usage ?? []).map((m) => {
              const share = totalAiRequests ? Math.round((m.requests_today / totalAiRequests) * 100) : 0;
              return (
                <li key={m.name}>
                  <div className="mb-1.5 flex justify-between text-sm">
                    <span className="text-slate-700">{m.name}</span>
                    <span className="text-slate-500">
                      {m.requests_today.toLocaleString()} ({share}%)
                    </span>
                  </div>
                  <ProgressBar value={share} />
                </li>
              );
            })}
          </ul>

          {data && data.documents_by_status.length > 0 && (
            <div className="mt-6 border-t border-slate-100 pt-4">
              <p className="mb-3 text-xs font-semibold text-slate-500 uppercase">Documents by Status</p>
              <div className="flex flex-wrap gap-2">
                {data.documents_by_status.map((d) => (
                  <div key={d.status} className="flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1 text-xs">
                    <Badge value={d.status} />
                    <span className="font-semibold text-slate-700">{d.count}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </Card>

        <Card className="p-0 lg:col-span-2">
          <div className="p-5 pb-0">
            <CardTitle>Class Overview</CardTitle>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
                <tr>
                  <th className="px-5 py-3 font-medium">Class</th>
                  <th className="px-5 py-3 font-medium">Grade</th>
                  <th className="px-5 py-3 font-medium">School</th>
                  <th className="px-5 py-3 font-medium">Teacher</th>
                  <th className="px-5 py-3 font-medium">Students</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data?.classes ?? []).map((c) => (
                  <tr key={c.id}>
                    <td className="px-5 py-3 font-medium text-slate-900">{c.name}</td>
                    <td className="px-5 py-3 text-slate-600">Grade {c.grade}</td>
                    <td className="px-5 py-3 whitespace-nowrap text-slate-600">{c.school__name}</td>
                    <td className="px-5 py-3 whitespace-nowrap text-slate-600">{c.class_teacher__name ?? "—"}</td>
                    <td className="px-5 py-3 text-slate-600">{c.students_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </>
  );
}
