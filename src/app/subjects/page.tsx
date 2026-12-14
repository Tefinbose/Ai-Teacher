"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { FileText, Loader, Upload, X } from "lucide-react";
import { Badge, PageHeader } from "@/components/ui";
import { CrudTable, SelectOption } from "@/components/ui/CrudTable";
import { Tabs } from "@/components/ui/Tabs";
import { apiFetch, apiListAll, KBDocument, Lesson, Subject } from "@/lib/api";
import { ImportCurriculumModal } from "./ImportCurriculumModal";

const gradeOptions: SelectOption[] = Array.from({ length: 12 }, (_, i) => ({
  value: i + 1,
  label: `Class ${i + 1}`,
}));

export default function SubjectsPage() {
  const [selectedClass, setSelectedClass] = useState<string>("");
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [refreshKey, setRefreshKey] = useState(0);

  // Modals
  const [importOpen, setImportOpen] = useState(false);
  const [csvOpen, setCsvOpen] = useState(false);
  const [csvSubjectId, setCsvSubjectId] = useState<string>("");
  const [csvResult, setCsvResult] = useState<string | null>(null);
  const [csvBusy, setCsvBusy] = useState(false);

  const [materialLesson, setMaterialLesson] = useState<Lesson | null>(null);
  const [materials, setMaterials] = useState<KBDocument[]>([]);
  const [matLoading, setMatLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  useEffect(() => {
    apiListAll<Subject>("/subjects/")
      .then((list) => {
        setSubjects(list);
        if (list.length && !csvSubjectId) setCsvSubjectId(String(list[0].id));
      })
      .catch(() => {});
  }, [refreshKey, csvSubjectId]);

  const visibleSubjects = selectedClass
    ? subjects.filter((s) => String(s.grade) === selectedClass)
    : subjects;

  const subjectOpts: SelectOption[] = visibleSubjects.map((s) => ({
    value: s.id,
    label: `Class ${s.grade} · ${s.name}`,
  }));

  async function openMaterials(lesson: Lesson) {
    setMaterialLesson(lesson);
    setUploadError(null);
    setMatLoading(true);
    try {
      const detail = await apiFetch<Lesson>(`/lessons/${lesson.id}/`);
      setMaterials(detail.materials ?? []);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Failed to load materials.");
    } finally {
      setMatLoading(false);
    }
  }

  async function handleLessonUpload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!materialLesson) return;
    const input = e.currentTarget.elements.namedItem("files") as HTMLInputElement;
    if (!input.files?.length) return;

    const form = new FormData();
    for (const file of Array.from(input.files)) {
      form.append("files", file);
    }

    setUploading(true);
    setUploadError(null);
    try {
      const created = await apiFetch<KBDocument[]>(`/lessons/${materialLesson.id}/upload/`, {
        method: "POST",
        body: form,
      });
      setMaterials((prev) => [...created, ...prev]);
      input.value = "";
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleCsvImport(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("file") as HTMLInputElement;
    if (!input.files?.length || !csvSubjectId) return;

    const form = new FormData();
    form.append("file", input.files[0]);

    setCsvBusy(true);
    setCsvResult(null);
    try {
      const res = await apiFetch<{ created: number; updated: number; errors: Array<{ line: number; error: string }> }>(
        `/subjects/${csvSubjectId}/import-lessons/`,
        { method: "POST", body: form },
      );
      setCsvResult(
        `Extracted ${res.created + res.updated} chapter/lesson(s) (${res.created} new, ${res.updated} updated)` +
          (res.errors.length ? ` · ${res.errors.length} issue(s)` : ""),
      );
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setCsvResult(err instanceof Error ? err.message : "PDF import failed.");
    } finally {
      setCsvBusy(false);
    }
  }

  const subjectEndpoint = selectedClass ? `/subjects/?grade=${selectedClass}` : "/subjects/";
  const lessonEndpoint = selectedClass ? `/lessons/?subject__grade=${selectedClass}` : "/lessons/";

  return (
    <>
      <PageHeader
        title="SCERT Classes, Subjects & Chapters"
        description="Manage Classes 1–12 → Subjects → Chapters/Lessons and upload SCERT textbook PDFs for Qdrant RAG."
        action={
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <span>Filter:</span>
            <select
              value={selectedClass}
              onChange={(e) => setSelectedClass(e.target.value)}
              className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-800"
            >
              <option value="">All Classes (1–12)</option>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((g) => (
                <option key={g} value={g}>
                  Class {g}
                </option>
              ))}
            </select>
          </label>
        }
      />
      <Tabs
        tabs={[
          {
            label: "Subjects",
            content: (
              <CrudTable<Subject>
                entity="Subject"
                endpoint={subjectEndpoint}
                refreshKey={refreshKey}
                toolbarActions={
                  <button
                    onClick={() => setImportOpen(true)}
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Upload className="size-4" /> Import SCERT PDF
                  </button>
                }
                columns={[
                  { key: "code", label: "Code" },
                  { key: "name", label: "Subject" },
                  { key: "grade", label: "Class" },
                  { key: "qdrant_collection", label: "Qdrant Collection" },
                  { key: "lesson_count", label: "Chapters" },
                  { key: "document_count", label: "PDFs" },
                  { key: "status", label: "Status", type: "badge" },
                ]}
                rowActions={(subject) => (
                  <Link
                    href={`/subjects/${subject.id}/notes`}
                    title="Upload & Manage SCERT Textbooks"
                    aria-label="Upload & Manage SCERT Textbooks"
                    className="inline-flex rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
                  >
                    <Upload className="size-4" />
                  </Link>
                )}
                fields={[
                  { key: "name", label: "Subject name" },
                  { key: "code", label: "Code (e.g. MATH8)" },
                  {
                    key: "grade",
                    label: "Class",
                    type: "select",
                    valueType: "number",
                    defaultValue: selectedClass ? Number(selectedClass) : 8,
                    options: gradeOptions,
                  },
                  { key: "description", label: "Description", type: "textarea", required: false },
                  { key: "status", label: "Status", type: "select", defaultValue: "Active", options: ["Active", "Inactive"] },
                ]}
              />
            ),
          },
          {
            label: "Chapters & Lessons",
            content: (
              <CrudTable<Lesson>
                entity="Chapter / Lesson"
                endpoint={lessonEndpoint}
                refreshKey={refreshKey}
                toolbarActions={
                  <button
                    onClick={() => {
                      setCsvResult(null);
                      setCsvOpen(true);
                    }}
                    className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Upload className="size-4" /> Extract Chapters from PDF
                  </button>
                }
                rowActions={(lesson) => (
                  <button
                    onClick={() => openMaterials(lesson)}
                    title="Upload SCERT textbook PDFs & check indexing"
                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-medium text-brand-violet hover:bg-brand-violet/10"
                  >
                    <Upload className="size-3.5" /> PDFs ({lesson.material_count})
                  </button>
                )}
                columns={[
                  { key: "order", label: "#" },
                  { key: "title", label: "Chapter / Lesson" },
                  { key: "subject_name", label: "Subject" },
                  { key: "grade", label: "Class" },
                  { key: "duration_minutes", label: "Duration (min)" },
                  { key: "status", label: "Status", type: "badge" },
                ]}
                fields={[
                  { key: "subject", label: "Subject", type: "select", valueType: "number", options: subjectOpts },
                  { key: "title", label: "Chapter / Lesson title" },
                  { key: "order", label: "Order", type: "number", defaultValue: 1 },
                  { key: "duration_minutes", label: "Duration (min)", type: "number", defaultValue: 30 },
                  { key: "status", label: "Status", type: "select", defaultValue: "Published", options: ["Draft", "Published"] },
                  { key: "description", label: "Description", type: "textarea", required: false },
                  { key: "objectives", label: "Learning objectives", type: "textarea", required: false },
                ]}
              />
            ),
          },
        ]}
      />

      {importOpen && (
        <ImportCurriculumModal
          onClose={() => setImportOpen(false)}
          onImported={() => setRefreshKey((k) => k + 1)}
        />
      )}

      {csvOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <form onSubmit={handleCsvImport} className="w-full max-w-md rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <h3 className="font-semibold text-slate-900">Extract Chapters from SCERT PDF</h3>
              <button type="button" onClick={() => setCsvOpen(false)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
                <X className="size-5" />
              </button>
            </div>
            <div className="space-y-4 p-5 text-sm">
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">Class &amp; Subject</span>
                <select
                  value={csvSubjectId}
                  onChange={(e) => setCsvSubjectId(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3"
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      Class {s.grade} · {s.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">PDF file</span>
                <input name="file" type="file" accept=".pdf,application/pdf" required className="block w-full text-xs text-slate-600" />
              </label>
              <p className="rounded-lg bg-slate-50 p-3 text-xs text-slate-500">
                Extracts Chapter / Lesson headings from the SCERT PDF and indexes the document in Qdrant.
              </p>
              {csvResult && (
                <p className="rounded-lg bg-brand-blue/10 px-3 py-2 text-xs font-medium text-brand-blue">
                  {csvResult}
                </p>
              )}
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-4">
              <button type="button" onClick={() => setCsvOpen(false)} className="h-9 rounded-lg border border-slate-200 px-4 text-sm">
                Close
              </button>
              <button
                type="submit"
                disabled={csvBusy}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white disabled:opacity-60"
              >
                {csvBusy && <Loader className="size-4 animate-spin" />}
                Import
              </button>
            </div>
          </form>
        </div>
      )}

      {materialLesson && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h3 className="font-semibold text-slate-900">{materialLesson.title}</h3>
                <p className="text-xs text-slate-500">
                  Class {materialLesson.grade} · {materialLesson.subject_name} · SCERT Materials
                </p>
              </div>
              <button onClick={() => setMaterialLesson(null)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
                <X className="size-5" />
              </button>
            </div>

            <div className="space-y-4 p-5">
              <form onSubmit={handleLessonUpload} className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
                <p className="mb-2 text-xs font-medium text-slate-700">
                  Upload SCERT PDF, DOCX, TXT, MD, or PPTX (auto-chunked &amp; indexed in Qdrant)
                </p>
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                  <input name="files" type="file" multiple required className="flex-1 text-xs text-slate-600" />
                  <button
                    type="submit"
                    disabled={uploading}
                    className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white disabled:opacity-60"
                  >
                    {uploading ? <Loader className="size-4 animate-spin" /> : <Upload className="size-4" />}
                    Upload &amp; Index
                  </button>
                </div>
              </form>

              {uploadError && (
                <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {uploadError}
                </p>
              )}

              <div>
                <h4 className="mb-2 text-xs font-semibold text-slate-500 uppercase">Uploaded Files &amp; Indexing Status</h4>
                {matLoading ? (
                  <p className="py-6 text-center text-sm text-slate-400">Loading...</p>
                ) : materials.length === 0 ? (
                  <p className="py-6 text-center text-sm text-slate-400">No files uploaded for this chapter yet.</p>
                ) : (
                  <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                    {materials.map((doc) => (
                      <li key={doc.id} className="flex items-center justify-between gap-3 px-4 py-3 text-sm">
                        <div className="flex min-w-0 items-center gap-2.5">
                          <FileText className="size-4 shrink-0 text-slate-400" />
                          <div className="min-w-0">
                            <p className="truncate font-medium text-slate-900">{doc.title}</p>
                            <p className="text-xs text-slate-400">
                              {doc.file_type.toUpperCase()} · {doc.chunk_count} chunks · {doc.collection}
                            </p>
                            {doc.error && <p className="text-xs text-amber-700">{doc.error}</p>}
                          </div>
                        </div>
                        <Badge value={doc.status} />
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
