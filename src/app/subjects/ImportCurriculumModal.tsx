"use client";

import { useState } from "react";
import { FileText, Loader, Sparkles, Upload, X } from "lucide-react";
import { apiFetch } from "@/lib/api";

type ImportResult = {
  subjects_created: number;
  subjects_updated: number;
  lessons_created: number;
  lessons_updated: number;
  documents_stored?: number;
  subject?: { id: number; code: string; name: string; grade: number };
  lessons?: string[];
  errors: Array<{ line: number; error: string }>;
};

/** Upload a syllabus or textbook PDF to create/update a Subject, extract its Lessons, and store the PDF. */
export function ImportCurriculumModal({
  onClose,
  onImported,
}: {
  onClose: () => void;
  onImported: () => void;
}) {
  const [subjectName, setSubjectName] = useState("");
  const [subjectCode, setSubjectCode] = useState("");
  const [grade, setGrade] = useState("");
  const [lessonStatus, setLessonStatus] = useState<"Published" | "Draft">("Published");
  const [useAi, setUseAi] = useState(false);

  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ImportResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("file") as HTMLInputElement;
    if (!input.files?.length) return;

    const form = new FormData();
    form.append("file", input.files[0]);
    if (subjectName.trim()) form.append("subject_name", subjectName.trim());
    if (subjectCode.trim()) form.append("subject_code", subjectCode.trim().toUpperCase());
    if (grade) form.append("grade", grade);
    form.append("lesson_status", lessonStatus);
    form.append("use_ai", String(useAi));

    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const res = await apiFetch<ImportResult>("/subjects/import/", { method: "POST", body: form });
      setResult(res);
      onImported();
    } catch (err) {
      setError(err instanceof Error ? err.message : "PDF upload failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <form
        onSubmit={handleSubmit}
        className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl bg-white shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div>
            <h3 className="font-semibold text-slate-900">Upload Subjects &amp; Lessons (PDF)</h3>
            <p className="text-xs text-slate-500">
              Upload a syllabus or chapter PDF to extract lessons and index the document.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100"
            aria-label="Close"
          >
            <X className="size-5" />
          </button>
        </div>

        <div className="space-y-4 p-5 text-sm">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="block sm:col-span-2">
              <span className="mb-1 block text-xs font-medium text-slate-700">
                Subject name <span className="font-normal text-slate-400">(optional — auto-detected from PDF)</span>
              </span>
              <input
                value={subjectName}
                onChange={(e) => setSubjectName(e.target.value)}
                placeholder="e.g. Environmental Science"
                className="h-9 w-full rounded-lg border border-slate-200 px-3 text-sm outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-slate-700">
                Subject code <span className="font-normal text-slate-400">(optional)</span>
              </span>
              <input
                value={subjectCode}
                onChange={(e) => setSubjectCode(e.target.value)}
                maxLength={20}
                placeholder="e.g. ENV8"
                className="h-9 w-full rounded-lg border border-slate-200 px-3 text-sm uppercase outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
              />
            </label>

            <label className="block">
              <span className="mb-1 block text-xs font-medium text-slate-700">
                Grade <span className="font-normal text-slate-400">(optional)</span>
              </span>
              <select
                value={grade}
                onChange={(e) => setGrade(e.target.value)}
                className="h-9 w-full rounded-lg border border-slate-200 bg-white px-3 text-sm outline-none focus:border-brand-blue"
              >
                <option value="">Auto-detect from PDF (default 8)</option>
                {Array.from({ length: 12 }, (_, i) => i + 1).map((g) => (
                  <option key={g} value={g}>
                    Grade {g}
                  </option>
                ))}
              </select>
            </label>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 px-3.5 py-2.5 text-xs">
            <label className="inline-flex cursor-pointer items-center gap-2 text-slate-700">
              <input
                type="checkbox"
                checked={useAi}
                onChange={(e) => setUseAi(e.target.checked)}
                className="rounded border-slate-300 text-brand-blue focus:ring-brand-blue"
              />
              <Sparkles className="size-3.5 text-brand-violet" />
              <span>Use Gemini AI to refine chapter &amp; lesson structure</span>
            </label>

            <select
              value={lessonStatus}
              onChange={(e) => setLessonStatus(e.target.value as "Published" | "Draft")}
              className="h-7 rounded-md border border-slate-200 bg-white px-2 text-xs text-slate-700"
            >
              <option value="Published">Status: Published</option>
              <option value="Draft">Status: Draft</option>
            </select>
          </div>

          <label className="block rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
            <span className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-700">
              <FileText className="size-4 text-brand-blue" />
              PDF file (syllabus, chapter, or lesson notes)
            </span>
            <input
              name="file"
              type="file"
              accept=".pdf,application/pdf"
              required
              className="block w-full text-xs text-slate-600"
            />
          </label>

          {error && (
            <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">{error}</p>
          )}

          {result && (
            <div className="space-y-2.5">
              {result.subject && (
                <p className="rounded-lg bg-brand-blue/10 px-3 py-2 text-xs font-medium text-brand-blue">
                  Subject: {result.subject.name} ({result.subject.code} · Grade {result.subject.grade})
                </p>
              )}
              <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                <Stat label="Subjects saved" value={result.subjects_created + result.subjects_updated} />
                <Stat label="Lessons extracted" value={result.lessons_created + result.lessons_updated} />
                <Stat label="PDF indexed" value={result.documents_stored ?? 1} />
              </div>
              {result.lessons && result.lessons.length > 0 && (
                <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                  <p className="mb-1 font-semibold text-slate-800">Extracted lessons:</p>
                  <ul className="max-h-28 list-disc space-y-0.5 overflow-y-auto pl-4">
                    {result.lessons.map((title) => (
                      <li key={title}>{title}</li>
                    ))}
                  </ul>
                </div>
              )}
              {result.errors.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
                  <p className="mb-1 font-semibold">{result.errors.length} item(s) skipped:</p>
                  <ul className="max-h-28 space-y-0.5 overflow-y-auto">
                    {result.errors.map((e) => (
                      <li key={`${e.line}-${e.error}`}>
                        #{e.line}: {e.error}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-4">
          <button type="button" onClick={onClose} className="h-9 rounded-lg border border-slate-200 px-4 text-sm">
            Close
          </button>
          <button
            type="submit"
            disabled={busy}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {busy ? <Loader className="size-4 animate-spin" /> : <Upload className="size-4" />}
            Upload PDF
          </button>
        </div>
      </form>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2">
      <p className="text-slate-500">{label}</p>
      <p className="text-base font-semibold text-slate-900">{value}</p>
    </div>
  );
}
