"use client";

import { useEffect, useState, useSyncExternalStore } from "react";
import Link from "next/link";
import { ArrowLeft, Eye, X } from "lucide-react";
import { PageHeader } from "@/components/ui";
import {
  formatFileSize,
  getModuleFile,
  getSubjectContext,
  getSubjectModules,
  type ClassModuleFile,
} from "@/lib/class-modules";
import { subjects } from "@/lib/mock-data";

function subscribe(onStoreChange: () => void) {
  window.addEventListener("storage", onStoreChange);
  window.addEventListener("focus", onStoreChange);
  return () => {
    window.removeEventListener("storage", onStoreChange);
    window.removeEventListener("focus", onStoreChange);
  };
}

export function SubjectModulesView({ subjectId }: { subjectId: string }) {
  const snapshot = useSyncExternalStore(
    subscribe,
    () => sessionStorage.getItem("ai-teacher-class-modules") ?? "",
    () => "",
  );

  const saved = snapshot ? getSubjectContext(subjectId) : null;
  const known = subjects.find((subject) => subject.id === subjectId);
  const subject = saved ?? (known
    ? { id: known.id, code: known.code, name: known.name, grade: known.grade }
    : null);
  const modules = snapshot ? getSubjectModules(subjectId) : [];
  const [viewing, setViewing] = useState<ClassModuleFile | null>(null);

  return (
    <>
      <PageHeader
        title={subject ? subject.name : "Subject not found"}
        description={
          subject
            ? `${subject.code} · ${subject.grade} · Class modules uploaded for this subject.`
            : "This subject is not in the current list."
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

      <div className="rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs text-slate-500 uppercase">
              <tr>
                <th className="px-4 py-3 font-medium whitespace-nowrap">File name</th>
                <th className="px-4 py-3 font-medium whitespace-nowrap">Type</th>
                <th className="px-4 py-3 font-medium whitespace-nowrap">Size</th>
                <th className="px-4 py-3 font-medium whitespace-nowrap">Uploaded</th>
                <th className="px-4 py-3 text-right font-medium whitespace-nowrap">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {modules.map((file) => (
                <tr key={file.id} className="hover:bg-slate-50/60">
                  <td className="px-4 py-3 font-medium text-slate-900">{file.fileName}</td>
                  <td className="px-4 py-3 text-slate-600">{file.type}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-slate-600">{formatFileSize(file.size)}</td>
                  <td className="px-4 py-3 whitespace-nowrap text-slate-600">
                    {new Date(file.uploadedAt).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    <button
                      type="button"
                      onClick={() => setViewing(file)}
                      className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-slate-200 px-2.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                      aria-label={`View ${file.fileName}`}
                      title="View"
                    >
                      <Eye className="size-3.5" />
                      View
                    </button>
                  </td>
                </tr>
              ))}
              {modules.length === 0 && (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-500">
                    No class modules uploaded for this subject yet.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="border-t border-slate-200 px-4 py-3 text-xs text-slate-500">
          {modules.length} module{modules.length === 1 ? "" : "s"}
        </div>
      </div>

      {viewing && <ModuleViewer file={viewing} onClose={() => setViewing(null)} />}
    </>
  );
}

const TEXT_TYPES = new Set(["JSON", "TXT", "MD", "CSV"]);
const IMAGE_TYPES = new Set(["PNG", "JPG", "JPEG", "GIF", "WEBP", "SVG"]);

function ModuleViewer({ file, onClose }: { file: ClassModuleFile; onClose: () => void }) {
  const [url, setUrl] = useState<string | null>(null);
  const [text, setText] = useState<string | null>(null);
  const [missing, setMissing] = useState(false);

  useEffect(() => {
    let objectUrl = "";
    let cancelled = false;

    getModuleFile(file.id).then(async (blob) => {
      if (!blob) {
        if (!cancelled) setMissing(true);
        return;
      }
      if (TEXT_TYPES.has(file.type)) {
        const contents = await blob.text();
        if (!cancelled) setText(contents);
        return;
      }
      const nextUrl = URL.createObjectURL(blob);
      if (cancelled) {
        URL.revokeObjectURL(nextUrl);
        return;
      }
      objectUrl = nextUrl;
      setUrl(nextUrl);
    });

    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [file]);

  const kind = file.type === "PDF" ? "pdf" : IMAGE_TYPES.has(file.type) ? "image" : TEXT_TYPES.has(file.type) ? "text" : "file";

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4">
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-xl">
        <div className="flex items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <div className="min-w-0">
            <h3 className="truncate font-semibold text-slate-900">{file.fileName}</h3>
            <p className="text-xs text-slate-500">
              {file.type} · {formatFileSize(file.size)}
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

        <div className="min-h-80 flex-1 overflow-auto bg-slate-50">
          {missing && (
            <p className="p-6 text-sm text-slate-600">
              This file was saved before preview was available. Upload it again to view it.
            </p>
          )}
          {!missing && !url && !text && <p className="p-6 text-sm text-slate-500">Loading file…</p>}
          {kind === "pdf" && url && <iframe title={file.fileName} src={url} className="h-[70vh] w-full bg-white" />}
          {kind === "image" && url && (
            // Blob URLs are created for this session only, so next/image cannot optimize them.
            // eslint-disable-next-line @next/next/no-img-element
            <img src={url} alt={file.fileName} className="mx-auto max-h-[70vh] max-w-full p-4" />
          )}
          {kind === "text" && text !== null && (
            <pre className="p-5 text-sm whitespace-pre-wrap text-slate-700">{text}</pre>
          )}
          {kind === "file" && url && (
            <div className="p-6 text-sm text-slate-600">
              <p>This file type cannot be previewed here.</p>
              <a href={url} target="_blank" rel="noreferrer" className="mt-3 inline-flex text-brand-blue hover:underline">
                Open {file.fileName}
              </a>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
