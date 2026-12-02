/**
 * Prototype store for class modules uploaded from a subject row.
 * File metadata is kept in sessionStorage so the modules page can show it
 * after client navigation. It clears when the browser tab session ends.
 */

export type SubjectModuleContext = {
  id: string;
  code: string;
  name: string;
  grade: string;
};

export type ClassModuleFile = {
  id: string;
  subjectId: string;
  fileName: string;
  type: string;
  size: number;
  uploadedAt: string;
};

type Store = {
  subjects: Record<string, SubjectModuleContext>;
  modules: ClassModuleFile[];
};

const STORAGE_KEY = "ai-teacher-class-modules";

const emptyStore = (): Store => ({ subjects: {}, modules: [] });

function readStore(): Store {
  if (typeof window === "undefined") return emptyStore();
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return emptyStore();
    const parsed = JSON.parse(raw) as Store;
    return {
      subjects: parsed.subjects ?? {},
      modules: Array.isArray(parsed.modules) ? parsed.modules : [],
    };
  } catch {
    return emptyStore();
  }
}

function writeStore(store: Store) {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(store));
}

export function fileTypeLabel(fileName: string) {
  const ext = fileName.split(".").pop()?.trim().toUpperCase();
  return ext && ext !== fileName.toUpperCase() ? ext : "FILE";
}

export function formatFileSize(bytes: number) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function getSubjectContext(subjectId: string): SubjectModuleContext | null {
  return readStore().subjects[subjectId] ?? null;
}

export function getSubjectModules(subjectId: string): ClassModuleFile[] {
  return readStore().modules.filter((file) => file.subjectId === subjectId);
}

const FILE_DB = "ai-teacher-class-modules";
const FILE_STORE = "files";

function openFileDb(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(FILE_DB, 1);
    request.onupgradeneeded = () => {
      if (!request.result.objectStoreNames.contains(FILE_STORE)) {
        request.result.createObjectStore(FILE_STORE);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });
}

async function saveModuleFile(id: string, file: File) {
  const db = await openFileDb();
  await new Promise<void>((resolve, reject) => {
    const tx = db.transaction(FILE_STORE, "readwrite");
    tx.objectStore(FILE_STORE).put(file, id);
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error);
  });
  db.close();
}

export async function getModuleFile(id: string): Promise<Blob | null> {
  const db = await openFileDb();
  const file = await new Promise<Blob | null>((resolve, reject) => {
    const request = db.transaction(FILE_STORE, "readonly").objectStore(FILE_STORE).get(id);
    request.onsuccess = () => resolve((request.result as Blob | undefined) ?? null);
    request.onerror = () => reject(request.error);
  });
  db.close();
  return file;
}

export async function addSubjectModules(subject: SubjectModuleContext, files: File[]) {
  const store = readStore();
  const uploadedAt = new Date().toISOString();
  const added: ClassModuleFile[] = [];

  for (const [index, file] of files.entries()) {
    const id = `MOD-${Date.now().toString().slice(-6)}-${index}`;
    await saveModuleFile(id, file);
    added.push({
      id,
      subjectId: subject.id,
      fileName: file.name,
      type: fileTypeLabel(file.name),
      size: file.size,
      uploadedAt,
    });
  }

  store.subjects[subject.id] = subject;
  store.modules = [...added, ...store.modules];
  writeStore(store);
  return added;
}
