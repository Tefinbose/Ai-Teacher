"use client";

import { useCallback, useEffect, useState } from "react";
import { Database, Eye, FileText, Layers, Loader, Mic, RefreshCw, Server, Upload, X } from "lucide-react";
import { Badge, Card, CardTitle, ErrorBanner, PageHeader, StatCard } from "@/components/ui";
import { CrudTable } from "@/components/ui/CrudTable";
import { DocumentVoiceModal } from "@/app/subjects/[subjectId]/notes/DocumentVoiceModal";
import {
  apiFetch,
  apiList,
  DocumentChunk,
  KBDocument,
  KnowledgeStatus,
  Lesson,
  QdrantCollection,
  School,
  Subject,
} from "@/lib/api";

export default function KnowledgeBasePage() {
  const [status, setStatus] = useState<KnowledgeStatus | null>(null);
  const [collections, setCollections] = useState<QdrantCollection[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [schools, setSchools] = useState<School[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  // Upload modal state
  const [uploadOpen, setUploadOpen] = useState(false);
  const [uploadSubject, setUploadSubject] = useState("");
  const [uploadLesson, setUploadLesson] = useState("");
  const [uploadSchool, setUploadSchool] = useState("");
  const [uploadCurriculum, setUploadCurriculum] = useState<"SCERT" | "CBSE" | "NCERT" | "OTHER">("SCERT");
  const [uploading, setUploading] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);

  // Chunk preview modal
  const [chunkDoc, setChunkDoc] = useState<KBDocument | null>(null);
  const [chunks, setChunks] = useState<DocumentChunk[]>([]);
  const [chunksLoading, setChunksLoading] = useState(false);
  const [voiceDoc, setVoiceDoc] = useState<KBDocument | null>(null);

  const loadMeta = useCallback(async () => {
    try {
      const [st, cols, subs, less, schoolRows] = await Promise.all([
        apiFetch<KnowledgeStatus>("/knowledge/status/"),
        apiList<QdrantCollection>("/qdrant-collections/"),
        apiList<Subject>("/subjects/"),
        apiList<Lesson>("/lessons/"),
        apiList<School>("/schools/"),
      ]);
      setStatus(st);
      setCollections(cols);
      setSubjects(subs);
      setLessons(less);
      setSchools(schoolRows);
      if (subs.length && !uploadSubject) setUploadSubject(String(subs[0].id));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load Knowledge Base status.");
    }
  }, [uploadSubject]);

  useEffect(() => {
    let active = true;
    Promise.all([
      apiFetch<KnowledgeStatus>("/knowledge/status/"),
      apiList<QdrantCollection>("/qdrant-collections/"),
      apiList<Subject>("/subjects/"),
      apiList<Lesson>("/lessons/"),
      apiList<School>("/schools/"),
    ])
      .then(([st, cols, subs, less, schoolRows]) => {
        if (!active) return;
        setStatus(st);
        setCollections(cols);
        setSubjects(subs);
        setLessons(less);
        setSchools(schoolRows);
        setUploadSubject((prev) => prev || (subs[0] ? String(subs[0].id) : ""));
        setError(null);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to load Knowledge Base status.");
      });
    return () => {
      active = false;
    };
  }, [refreshKey]);

  async function syncQdrant() {
    setSyncing(true);
    setError(null);
    try {
      const synced = await apiFetch<QdrantCollection[]>("/qdrant-collections/sync/", { method: "POST" });
      setCollections(synced);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not sync with Qdrant.");
    } finally {
      setSyncing(false);
    }
  }

  async function handleUpload(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("files") as HTMLInputElement;
    if (!input.files?.length || !uploadSubject) return;

    const form = new FormData();
    form.append("subject", uploadSubject);
    if (uploadLesson) form.append("lesson", uploadLesson);
    if (uploadSchool) form.append("school", uploadSchool);
    form.append("curriculum", uploadCurriculum);
    for (const f of Array.from(input.files)) {
      form.append("files", f);
    }

    setUploading(true);
    setUploadErr(null);
    try {
      await apiFetch<KBDocument[]>("/documents/", { method: "POST", body: form });
      setUploadOpen(false);
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setUploadErr(err instanceof Error ? err.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  }

  async function reprocessDoc(id: number, reload: () => void) {
    try {
      await apiFetch(`/documents/${id}/reprocess/`, { method: "POST" });
      reload();
      setRefreshKey((k) => k + 1);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Reprocess failed.");
    }
  }

  async function openChunks(doc: KBDocument) {
    setChunkDoc(doc);
    setChunksLoading(true);
    try {
      setChunks(await apiList<DocumentChunk>(`/documents/${doc.id}/chunks/`));
    } catch {
      setChunks([]);
    } finally {
      setChunksLoading(false);
    }
  }

  const filteredLessons = lessons.filter((l) => String(l.subject) === uploadSubject);
  const qdrantOnline = status?.qdrant.online;

  return (
    <>
      <PageHeader
        title="Knowledge Base (Qdrant)"
        description="Vector collections and uploaded lesson documents used for RAG."
        action={
          <button
            onClick={syncQdrant}
            disabled={syncing}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 text-sm font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw className={`size-4 ${syncing ? "animate-spin" : ""}`} />
            Sync Qdrant
          </button>
        }
      />

      {error && <ErrorBanner message={error} onRetry={loadMeta} />}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Qdrant Status"
          value={qdrantOnline ? "Online" : "Offline"}
          hint={status?.qdrant.url}
          icon={Server}
          accent={qdrantOnline ? "green" : "violet"}
        />
        <StatCard label="Collections" value={status?.collections ?? collections.length} icon={Layers} accent="blue" />
        <StatCard
          label="Total Vectors"
          value={(status?.total_vectors ?? 0).toLocaleString()}
          icon={Database}
          accent="violet"
        />
        <StatCard label="Documents" value={status?.documents ?? 0} icon={FileText} accent="cyan" />
      </div>

      <Card className="mt-6 p-0">
        <div className="p-5 pb-0">
          <CardTitle>Collections</CardTitle>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
              <tr>
                <th className="px-5 py-3 font-medium">Name</th>
                <th className="px-5 py-3 font-medium">Vectors</th>
                <th className="px-5 py-3 font-medium">Dimension</th>
                <th className="px-5 py-3 font-medium">Segments</th>
                <th className="px-5 py-3 font-medium">Health</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {collections.map((c) => (
                <tr key={c.id}>
                  <td className="px-5 py-3 font-mono text-xs text-slate-900">{c.name}</td>
                  <td className="px-5 py-3 text-slate-600">{c.vectors.toLocaleString()}</td>
                  <td className="px-5 py-3 text-slate-600">{c.dimension}</td>
                  <td className="px-5 py-3 text-slate-600">{c.segments}</td>
                  <td className="px-5 py-3">
                    <Badge value={c.status} />
                  </td>
                </tr>
              ))}
              {collections.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-5 py-6 text-center text-slate-400">
                    No collections synced yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Card>

      <h2 className="mt-8 mb-3 text-lg font-semibold text-slate-900">Uploaded Documents</h2>
      <CrudTable<KBDocument>
        entity="Document"
        endpoint="/documents/"
        refreshKey={refreshKey}
        hideAdd
        toolbarActions={
          <button
            onClick={() => {
              setUploadErr(null);
              setUploadOpen(true);
            }}
            className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-3.5 text-sm font-medium text-white shadow-sm hover:bg-blue-700"
          >
            <Upload className="size-4" /> Upload Material
          </button>
        }
        rowActions={(doc, reload) => (
          <>
            <button
              onClick={() => openChunks(doc)}
              title="Preview chunks"
              className="rounded-md p-1.5 text-slate-500 hover:bg-brand-violet/10 hover:text-brand-violet"
            >
              <Eye className="size-4" />
            </button>
            <button
              onClick={() => setVoiceDoc(doc)}
              title="Ask Qwen & Piper Voice Q&A"
              className="rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
            >
              <Mic className="size-4" />
            </button>
            <button
              onClick={() => reprocessDoc(doc.id, reload)}
              title="Reprocess"
              className="rounded-md p-1.5 text-slate-500 hover:bg-brand-blue/10 hover:text-brand-blue"
            >
              <RefreshCw className="size-4" />
            </button>
          </>
        )}
        columns={[
          { key: "title", label: "Title" },
          { key: "subject_name", label: "Subject" },
          { key: "lesson_title", label: "Lesson" },
          { key: "collection", label: "Collection" },
          { key: "chunk_count", label: "Chunks" },
          { key: "status", label: "Status", type: "badge" },
        ]}
        fields={[
          { key: "title", label: "Title" },
          {
            key: "subject",
            label: "Subject",
            type: "select",
            valueType: "number",
            options: subjects.map((s) => ({ value: s.id, label: `${s.name} (Grade ${s.grade})` })),
          },
        ]}
      />

      {/* Upload modal */}
      {uploadOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <form onSubmit={handleUpload} className="w-full max-w-md rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <h3 className="font-semibold text-slate-900">Upload Lesson Material</h3>
              <button type="button" onClick={() => setUploadOpen(false)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
                <X className="size-5" />
              </button>
            </div>
            <div className="space-y-4 p-5 text-sm">
              {uploadErr && (
                <p className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {uploadErr}
                </p>
              )}
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">Subject</span>
                <select
                  value={uploadSubject}
                  onChange={(e) => {
                    setUploadSubject(e.target.value);
                    setUploadLesson("");
                  }}
                  required
                  className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3"
                >
                  {subjects.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name} (Grade {s.grade})
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">Curriculum board</span>
                <select value={uploadCurriculum} onChange={(e) => setUploadCurriculum(e.target.value as "SCERT" | "CBSE" | "NCERT" | "OTHER")} className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3">
                  <option value="SCERT">Kerala SCERT / State Syllabus</option><option value="CBSE">CBSE</option><option value="NCERT">NCERT</option><option value="OTHER">Other</option>
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">School scope</span>
                <select
                  value={uploadSchool}
                  onChange={(e) => {
                    const value = e.target.value;
                    setUploadSchool(value);
                    const school = schools.find((item) => String(item.id) === value);
                    if (school) setUploadCurriculum(school.curriculum);
                  }}
                  className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3"
                >
                  <option value="">Shared curriculum (all schools)</option>
                  {schools.map((school) => (
                    <option key={school.id} value={school.id}>{school.name}</option>
                  ))}
                </select>
                <span className="mt-1 block text-xs text-slate-500">Use shared for SCERT/CBSE/NCERT resources; choose a school for private study materials.</span>
              </label>
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">Lesson (optional)</span>
                <select
                  value={uploadLesson}
                  onChange={(e) => setUploadLesson(e.target.value)}
                  className="h-10 w-full rounded-lg border border-slate-200 bg-white px-3"
                >
                  <option value="">— Subject-wide material —</option>
                  {filteredLessons.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.order}. {l.title}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1.5 block font-medium text-slate-700">Files (PDF, DOCX, TXT, MD, PPTX, video, audio)</span>
                <input name="files" type="file" multiple required className="block w-full text-xs text-slate-600" />
              </label>
            </div>
            <div className="flex justify-end gap-2 border-t border-slate-200 px-5 py-4">
              <button type="button" onClick={() => setUploadOpen(false)} className="h-9 rounded-lg border border-slate-200 px-4 text-sm">
                Cancel
              </button>
              <button
                type="submit"
                disabled={uploading}
                className="inline-flex h-9 items-center gap-1.5 rounded-lg bg-brand-blue px-4 text-sm font-medium text-white disabled:opacity-60"
              >
                {uploading && <Loader className="size-4 animate-spin" />}
                Upload &amp; Process
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Chunks preview modal */}
      {chunkDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h3 className="font-semibold text-slate-900">{chunkDoc.title} — Extracted Chunks</h3>
                <p className="text-xs text-slate-500">
                  Collection: {chunkDoc.collection} · {chunkDoc.chunk_count} chunk(s)
                </p>
              </div>
              <button onClick={() => setChunkDoc(null)} className="rounded-md p-1 text-slate-500 hover:bg-slate-100">
                <X className="size-5" />
              </button>
            </div>
            <div className="space-y-3 p-5">
              {chunksLoading ? (
                <p className="py-8 text-center text-sm text-slate-400">Loading chunks...</p>
              ) : chunks.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-400">
                  {chunkDoc.error || "No text chunks for this file."}
                </p>
              ) : (
                chunks.map((c) => (
                  <div key={c.id} className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs leading-relaxed text-slate-700">
                    <span className="mb-1 inline-block font-semibold text-brand-blue">Chunk #{c.index + 1}</span>
                    <p className="whitespace-pre-wrap">{c.text}</p>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
      {voiceDoc && (
        <DocumentVoiceModal
          doc={voiceDoc}
          moduleName={voiceDoc.module_name || "General"}
          subjectName={voiceDoc.subject_name}
          onClose={() => setVoiceDoc(null)}
        />
      )}
    </>
  );
}
