"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Download, Eye, Loader, Mic, Trash, Upload } from "lucide-react";
import { Badge, ErrorBanner, PageHeader } from "@/components/ui";
import { DocumentVoiceModal } from "./DocumentVoiceModal";
import {
  apiFetch,
  deleteClassNote,
  KBDocument,
  listClassNotes,
  mediaUrl,
  Subject,
  uploadClassNotes,
} from "@/lib/api";

const ACCEPT = ".pdf,.docx,.pptx,.txt,.md,.csv,.json";

function formatSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

function formatWhen(iso: string) {
  return new Date(iso).toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function moduleLabel(name: string) {
  return name.trim() || "General";
}

export function ClassNotesView({ subjectId }: { subjectId: string }) {
  const [subject, setSubject] = useState<Subject | null>(null);
  const [docs, setDocs] = useState<KBDocument[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [moduleName, setModuleName] = useState("Module 1");
  const [title, setTitle] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState<string | null>(null);
  const [uploadIsError, setUploadIsError] = useState(false);

  const [query, setQuery] = useState("");
  const [moduleFilter, setModuleFilter] = useState("All");
  const [voiceTarget, setVoiceTarget] = useState<{ doc: KBDocument; module: string } | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const [subjectRow, notes] = await Promise.all([
        apiFetch<Subject>(`/subjects/${subjectId}/`),
        listClassNotes(Number(subjectId)),
      ]);
      setSubject(subjectRow);
      setDocs(notes);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load class notes.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
    // subjectId is the only input that should refetch the page.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subjectId]);

  const moduleNames = useMemo(() => {
    const names = new Set(docs.map((doc) => moduleLabel(doc.module_name ?? "")));
    return [...names].sort((a, b) => a.localeCompare(b));
  }, [docs]);

  const visible = docs.filter((doc) => {
    const label = moduleLabel(doc.module_name ?? "");
    if (moduleFilter !== "All" && label !== moduleFilter) return false;
    const haystack = `${doc.title} ${doc.filename} ${label}`.toLowerCase();
    return haystack.includes(query.trim().toLowerCase());
  });

  const grouped = useMemo(() => {
    const groups = new Map<string, KBDocument[]>();
    for (const doc of visible) {
      const label = moduleLabel(doc.module_name ?? "");
      groups.set(label, [...(groups.get(label) ?? []), doc]);
    }
    return [...groups.entries()];
  }, [visible]);

  function addFiles(list: FileList | File[]) {
    const next = Array.from(list).filter((file) => {
      const ext = file.name.split(".").pop()?.toLowerCase();
      return ext ? ACCEPT.includes(`.${ext}`) : false;
    });
    if (!next.length) {
      setUploadIsError(true);
      setUploadMessage("Choose a PDF, DOCX, PPTX, TXT, or MD file.");
      return;
    }
    setUploadIsError(false);
    setUploadMessage(null);
    setFiles(next);
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    const name = moduleName.trim();
    if (!name) {
      setUploadIsError(true);
      setUploadMessage("Enter a module name, for example Module 1.");
      return;
    }
    if (!files.length) {
      setUploadIsError(true);
      setUploadMessage("Choose at least one file.");
      return;
    }
    setUploading(true);
    setUploadIsError(false);
    setUploadMessage("Uploading…");
    try {
      const created = await uploadClassNotes({
        subjectId: Number(subjectId),
        moduleName: name,
        title,
        files,
      });
      setDocs((prev) => [...created, ...prev.filter((doc) => !created.some((item) => item.id === doc.id))]);
      setFiles([]);
      setTitle("");
      setUploadIsError(false);
      setUploadMessage(
        created.length === 1 ? "1 document uploaded." : `${created.length} documents uploaded.`,
      );
    } catch (err) {
      setUploadIsError(true);
      setUploadMessage(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete(doc: KBDocument) {
    if (!confirm(`Delete “${doc.title}”?`)) return;
    try {
      await deleteClassNote(doc.id);
      setDocs((prev) => prev.filter((item) => item.id !== doc.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete the document.");
    }
  }

  const heading = subject ? `${subject.name} (${subject.code}) — Grade ${subject.grade}` : "Class notes";

  return (
    <>
      <nav className="mb-3 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
        <Link href="/subjects" className="hover:text-brand-blue">
          Subjects & Lessons
        </Link>
        <span>/</span>
        <span className="text-slate-700">{subject ? subject.name : "Class notes"}</span>
      </nav>

      <PageHeader
        title={heading}
        description={
          subject
            ? `Qdrant collection ${subject.qdrant_collection}. Upload class notes by module.`
            : "Upload class notes by module."
        }
        action={
          <Link
            href="/subjects"
            className="inline-flex h-9 items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-3.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <ArrowLeft className="size-4" />
            Subjects & Lessons
          </Link>
        }
      />

      {error && <ErrorBanner message={error} onRetry={load} />}

      <form
        onSubmit={handleUpload}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h2 className="text-sm font-semibold text-slate-900">Upload class notes</h2>
        <p className="mt-1 text-xs text-slate-500">Files are stored against this subject and the module you choose.</p>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-slate-700">Module</span>
            <input
              list="class-note-modules"
              value={moduleName}
              onChange={(e) => setModuleName(e.target.value)}
              placeholder="Module 1"
              className="h-10 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
            />
            <datalist id="class-note-modules">
              {moduleNames.map((name) => (
                <option key={name} value={name} />
              ))}
              <option value="Module 1" />
              <option value="Module 2" />
            </datalist>
          </label>
          <label className="text-sm">
            <span className="mb-1.5 block font-medium text-slate-700">Document title (optional)</span>
            <input
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="Chapter notes"
              className="h-10 w-full rounded-lg border border-slate-200 px-3 outline-none focus:border-brand-blue focus:ring-2 focus:ring-brand-blue/20"
            />
          </label>
        </div>

        <label
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            addFiles(e.dataTransfer.files);
          }}
          className={`mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed px-4 py-8 text-center ${
            dragging ? "border-brand-blue bg-brand-blue/5" : "border-slate-300 bg-slate-50"
          }`}
        >
          <Upload className="size-5 text-slate-400" />
          <span className="mt-2 text-sm font-medium text-slate-700">Drop files here or browse</span>
          <span className="mt-1 text-xs text-slate-500">PDF, DOCX, PPTX, TXT, MD, CSV, JSON</span>
          <input
            type="file"
            multiple
            accept={ACCEPT}
            className="sr-only"
            onChange={(e) => {
              if (e.target.files) addFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>

        {files.length > 0 && (
          <ul className="mt-3 space-y-1 text-xs text-slate-600">
            {files.map((file) => (
              <li key={`${file.name}-${file.size}`}>
                {file.name} · {formatSize(file.size)}
              </li>
            ))}
          </ul>
        )}

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <p className={`text-xs ${uploadIsError ? "text-rose-600" : "text-slate-500"}`}>
            {uploading ? "Uploading…" : uploadMessage}
          </p>
          <button
            type="submit"
            disabled={uploading}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white hover:bg-blue-700 disabled:opacity-60"
          >
            {uploading ? <Loader className="size-4 animate-spin" /> : <Upload className="size-4" />}
            Upload
          </button>
        </div>
      </form>

      <div className="mt-6 rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="flex flex-col gap-3 border-b border-slate-200 p-4 sm:flex-row sm:items-center">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search documents..."
            className="h-9 w-full rounded-lg border border-slate-200 bg-slate-50 px-3 text-sm outline-none focus:border-brand-blue focus:bg-white focus:ring-2 focus:ring-brand-blue/20 sm:max-w-xs"
          />
          <select
            value={moduleFilter}
            onChange={(e) => setModuleFilter(e.target.value)}
            className="h-9 rounded-lg border border-slate-200 bg-white px-3 text-sm"
          >
            <option>All</option>
            {moduleNames.map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </div>

        {loading ? (
          <p className="flex items-center justify-center gap-2 px-4 py-10 text-sm text-slate-500">
            <Loader className="size-4 animate-spin" /> Loading documents...
          </p>
        ) : grouped.length === 0 ? (
          <p className="px-4 py-10 text-center text-sm text-slate-500">
            {docs.length === 0
              ? "No class notes uploaded for this subject yet."
              : "No documents match this module or search."}
          </p>
        ) : (
          <div className="divide-y divide-slate-100">
            {grouped.map(([module, rows]) => (
              <section key={module}>
                <div className="bg-slate-50 px-4 py-2 text-xs font-semibold tracking-wide text-slate-500 uppercase">
                  {module}
                  <span className="ml-2 font-medium text-slate-400">{rows.length}</span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs text-slate-500 uppercase">
                      <tr>
                        <th className="px-4 py-3 font-medium">Document</th>
                        <th className="px-4 py-3 font-medium">Module</th>
                        <th className="px-4 py-3 font-medium">Type / size</th>
                        <th className="px-4 py-3 font-medium">Uploaded</th>
                        <th className="px-4 py-3 font-medium">Status</th>
                        <th className="px-4 py-3 text-right font-medium">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {rows.map((doc) => {
                        const href = mediaUrl(doc.file);
                        return (
                          <tr key={doc.id} className="hover:bg-slate-50/60">
                            <td className="px-4 py-3 font-medium text-slate-900">{doc.title}</td>
                            <td className="px-4 py-3">
                              <span className="inline-flex rounded-full bg-brand-blue/10 px-2 py-0.5 text-xs font-medium text-brand-blue">
                                {module}
                              </span>
                            </td>
                            <td className="px-4 py-3 whitespace-nowrap text-slate-600">
                              {doc.file_type.toUpperCase()} · {formatSize(doc.size_bytes)}
                            </td>
                            <td className="px-4 py-3 whitespace-nowrap text-slate-600">{formatWhen(doc.created_at)}</td>
                            <td className="px-4 py-3">
                              <Badge value={doc.status} />
                            </td>
                            <td className="px-4 py-3 text-right whitespace-nowrap">
                              {href && (
                                <a
                                  href={href}
                                  target="_blank"
                                  rel="noreferrer"
                                  title="Preview"
                                  aria-label={`Preview ${doc.title}`}
                                  className="inline-flex rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
                                >
                                  <Eye className="size-4" />
                                </a>
                              )}
                              <button
                                type="button"
                                onClick={() => setVoiceTarget({ doc, module })}
                                title="Voice interaction"
                                aria-label={`Voice interaction for ${doc.title}`}
                                className="inline-flex rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
                              >
                                <Mic className="size-4" />
                              </button>
                              {href && (
                                <a
                                  href={href}
                                  download={doc.filename}
                                  title="Download"
                                  aria-label={`Download ${doc.title}`}
                                  className="inline-flex rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
                                >
                                  <Download className="size-4" />
                                </a>
                              )}
                              <button
                                type="button"
                                onClick={() => handleDelete(doc)}
                                title="Delete"
                                aria-label={`Delete ${doc.title}`}
                                className="rounded-md p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                              >
                                <Trash className="size-4" />
                              </button>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </section>
            ))}
          </div>
        )}
      </div>
      {voiceTarget && (
        <DocumentVoiceModal
          doc={voiceTarget.doc}
          moduleName={voiceTarget.module}
          subjectName={subject?.name}
          onClose={() => setVoiceTarget(null)}
        />
      )}
    </>
  );
}
