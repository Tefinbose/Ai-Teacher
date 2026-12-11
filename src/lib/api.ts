/**
 * Client for the Django REST Framework backend.
 * Base URL comes from NEXT_PUBLIC_API_URL (defaults to http://127.0.0.1:8000/api).
 */

export const API_BASE =
  (process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api").replace(/\/$/, "");

export type Paginated<T> = {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
};

export class ApiError extends Error {
  status: number;
  data: unknown;

  constructor(message: string, status: number, data?: unknown) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function extractErrorMessage(data: unknown, fallback: string): string {
  if (typeof data === "string" && data.trim()) {
    const excVal = data.match(/<pre class="exception_value">([\s\S]*?)<\/pre>/i);
    const title = data.match(/<title>([\s\S]*?)<\/title>/i);
    if (title?.[1]) {
      const cleanTitle = title[1].replace(/\s+/g, " ").trim();
      const cleanVal = excVal?.[1]?.replace(/&quot;/g, '"').replace(/&#x27;/g, "'").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/\s+/g, " ").trim();
      return cleanVal ? `${cleanTitle}: ${cleanVal}` : cleanTitle;
    }
    return fallback;
  }
  if (!data || typeof data !== "object") return fallback;
  const obj = data as Record<string, unknown>;
  if (typeof obj.detail === "string") return obj.detail;
  const parts: string[] = [];
  for (const [key, val] of Object.entries(obj)) {
    if (Array.isArray(val)) {
      parts.push(`${key}: ${val.join(", ")}`);
    } else if (typeof val === "string") {
      parts.push(`${key}: ${val}`);
    }
  }
  return parts.length ? parts.join(" · ") : fallback;
}

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const url = path.startsWith("http") ? path : `${API_BASE}${path.startsWith("/") ? path : `/${path}`}`;
  const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;

  const headers = new Headers(init.headers);
  if (!isFormData && init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }

  let res: Response;
  try {
    res = await fetch(url, { ...init, headers });
  } catch {
    throw new ApiError(
      `Cannot reach Django backend at ${API_BASE}. Is 'manage.py runserver' running?`,
      0,
    );
  }

  if (res.status === 204) {
    return undefined as T;
  }

  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = text;
  }

  if (!res.ok) {
    throw new ApiError(extractErrorMessage(data, `Request failed (${res.status})`), res.status, data);
  }

  return data as T;
}

/** Fetch results from a DRF paginated list endpoint (or plain array). */
export async function apiList<T>(path: string): Promise<T[]> {
  const data = await apiFetch<Paginated<T> | T[]>(path);
  return Array.isArray(data) ? data : data.results;
}

/** Follow DRF `next` links so a filtered list is not cut off at the first page. */
export async function apiListAll<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  let next: string | null = path;
  while (next) {
    const data: Paginated<T> | T[] = await apiFetch<Paginated<T> | T[]>(next);
    if (Array.isArray(data)) return data;
    items.push(...data.results);
    next = data.next;
  }
  return items;
}

/** Turn a Django media path into a URL the browser can open. */
export function listClassNotes(subjectId: number) {
  return apiListAll<KBDocument>(`/documents/?subject=${subjectId}&ordering=-created_at`);
}

export function uploadClassNotes(input: {
  subjectId: number;
  moduleName: string;
  title?: string;
  files: File[];
}) {
  const form = new FormData();
  form.append("subject", String(input.subjectId));
  form.append("module", input.moduleName);
  if (input.title?.trim()) form.append("title", input.title.trim());
  for (const file of input.files) form.append("files", file);
  return apiFetch<KBDocument[]>("/documents/", { method: "POST", body: form });
}

export function deleteClassNote(id: number) {
  return apiFetch<void>(`/documents/${id}/`, { method: "DELETE" });
}

export function mediaUrl(path: string | null | undefined) {
  if (!path) return "";
  if (path.startsWith("http")) return path;
  const origin = API_BASE.replace(/\/api$/, "");
  return `${origin}${path.startsWith("/") ? path : `/${path}`}`;
}

// ---------- Domain Types (matching Django serializers) ----------
export type School = {
  id: number;
  name: string;
  curriculum: "SCERT" | "CBSE" | "NCERT" | "OTHER";
  city: string;
  principal: string;
  email: string;
  phone: string;
  status: "Active" | "Inactive";
  student_count: number;
  class_count: number;
  teacher_count: number;
};

export type ClassRoom = {
  id: number;
  name: string;
  school: number;
  school_name: string;
  grade: number;
  class_teacher: number | null;
  class_teacher_name: string | null;
  student_count: number;
};

export type Teacher = {
  id: number;
  name: string;
  email: string;
  phone: string;
  school: number;
  school_name: string;
  subject: number | null;
  subject_name: string | null;
  class_count: number;
  status: "Active" | "Inactive";
};

export type Student = {
  id: number;
  name: string;
  email: string;
  school: number;
  school_name: string;
  classroom: number | null;
  classroom_name: string | null;
  grade: number;
  progress: number;
  status: "Active" | "Inactive";
};

export type Subject = {
  id: number;
  name: string;
  code: string;
  grade: number;
  description: string;
  qdrant_collection: string;
  status: "Active" | "Inactive";
  lesson_count: number;
  document_count: number;
};

export type Lesson = {
  id: number;
  subject: number;
  subject_name: string;
  grade: number;
  title: string;
  order: number;
  description: string;
  objectives: string;
  duration_minutes: number;
  status: "Draft" | "Published";
  material_count: number;
  materials?: KBDocument[];
};

export type KBDocument = {
  id: number;
  title: string;
  file: string;
  filename: string;
  file_type: string;
  size_bytes: number;
  subject: number;
  subject_name: string;
  school: number | null;
  curriculum: "SCERT" | "CBSE" | "NCERT" | "OTHER";
  module_name: string;
  lesson: number | null;
  lesson_title: string | null;
  collection: string;
  status: "Processing" | "Ready" | "Indexed" | "Stored" | "Failed";
  chunk_count: number;
  summary?: string;
  key_topics?: string[];
  suggested_questions?: string[];
  analyzed_at?: string | null;
  analyzed_by?: string;
  error: string;
  created_at: string;
};

export type DocumentAskResponse = {
  ok: boolean;
  response_type: "verified_answer" | "clarification" | "not_in_document" | "error";
  verified: boolean;
  reply?: string;
  error?: string;
  citations?: number[];
  evidence?: string;
  model?: string;
  latency_ms?: number;
  audio_base64?: string;
  audio_mime?: string;
  tts_voice?: string;
  tts_latency_ms?: number;
  tts_error?: string;
};

export function analyzeDocument(docId: number) {
  return apiFetch<KBDocument>(`/documents/${docId}/analyze/`, { method: "POST" });
}

export function askDocument(
  docId: number,
  input: {
    question: string;
    history?: Array<{ role: "user" | "assistant"; content: string }>;
    tts?: boolean;
  },
) {
  return apiFetch<DocumentAskResponse>(`/documents/${docId}/ask/`, {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function synthesizePiperSpeech(text: string) {
  return apiFetch<{
    ok: boolean;
    audio_base64: string;
    mime_type: string;
    latency_ms: number;
    voice: string;
  }>("/voice-models/piper/speak/", {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

export type DocumentChunk = {
  id: number;
  index: number;
  text: string;
  qdrant_point_id: string;
};

export type QdrantCollection = {
  id: number;
  name: string;
  vectors: number;
  dimension: number;
  segments: number;
  status: "Green" | "Yellow" | "Red" | "Unknown";
  last_synced: string | null;
};

export type AIModel = {
  id: number;
  name: string;
  slug: string;
  model_id: string;
  version: string;
  role: string;
  endpoint: string;
  context_window: string;
  is_active: boolean;
  status: "Online" | "Degraded" | "Offline" | "Unknown";
  latency_ms: number;
  requests_today: number;
  uptime: string;
  gpu_usage: number;
  last_checked: string | null;
  last_error: string;
};

export type VoiceModel = {
  id: number;
  name: string;
  slug: string;
  type: "Speech-to-Text" | "Text-to-Speech";
  languages: string;
  endpoint: string;
  is_active: boolean;
  status: "Online" | "Degraded" | "Offline" | "Unknown";
  latency_ms: number;
  usage_today: number;
  last_checked: string | null;
  last_error: string;
};

export type DashboardSummary = {
  counts: {
    students: number;
    active_students: number;
    teachers: number;
    schools: number;
    classes: number;
    subjects: number;
    lessons: number;
    published_lessons: number;
    documents: number;
  };
  ai_models: Array<{
    id: number;
    name: string;
    status: string;
    latency_ms: number;
    requests_today: number;
    last_checked: string | null;
  }>;
  voice: { online: number; total: number };
  qdrant: { collections: number; vectors: number };
  recent_students: Array<{
    id: number;
    name: string;
    email: string;
    school__name: string;
    classroom__name: string | null;
    progress: number;
    status: string;
  }>;
  recent_documents: Array<{
    id: number;
    title: string;
    subject__name: string;
    status: string;
    created_at: string;
  }>;
};

export type ReportsData = {
  students_by_school: Array<{ id: number; name: string; students_count: number; avg_progress: number | null }>;
  progress_by_grade: Array<{ grade: number; students: number; avg_progress: number | null }>;
  lessons_by_subject: Array<{ id: number; name: string; grade: number; lesson_count: number; document_count: number }>;
  documents_by_status: Array<{ status: string; count: number }>;
  ai_usage: Array<{ name: string; requests_today: number }>;
  classes: Array<{
    id: number;
    name: string;
    grade: number;
    school__name: string;
    class_teacher__name: string | null;
    students_count: number;
  }>;
};

export type KnowledgeStatus = {
  qdrant: {
    url: string;
    online: boolean;
    version: string | null;
    latency_ms: number;
    error: string;
  };
  collections: number;
  total_vectors: number;
  documents: number;
  documents_by_status: Record<string, number>;
};



// ---------- Virtual classroom / Tavus ----------
export type TeachingSession = {
  id: number;
  public_id: string;
  student: number;
  subject: number;
  subject_name: string;
  grade: number;
  lesson: number;
  lesson_title: string;
  language: "en" | "ml";
  status: "Created" | "Active" | "Completed" | "Failed";
  tavus_conversation_id: string;
  conversation_url: string;
  transcript: Array<Record<string, unknown>>;
  covered_concepts: string[];
  summary: string;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
};

export type ClassAssessment = {
  id: number;
  session: number;
  questions: Array<{
    id: string;
    type: "mcq";
    question: string;
    options: string[];
    explanation?: string;
    concept?: string;
    // Do not display this field to the student before submission.
    correct_option?: number;
  }>;
  answers: Array<Record<string, unknown>>;
  score: number | null;
  max_score: number;
  feedback: string;
  completed_at: string | null;
};

export function startTeachingSession(input: {
  student_id: number;
  subject_id: number;
  lesson_id: number;
  language: "en" | "ml";
}) {
  return apiFetch<{ session: TeachingSession; tavus: Record<string, unknown> }>("/teaching/sessions/", {
    method: "POST",
    body: JSON.stringify(input),
  });
}

export function finishTeachingSession(publicId: string, input: {
  transcript?: Array<Record<string, unknown>>;
  covered_concepts?: string[];
  summary?: string;
}) {
  return apiFetch<{ session: TeachingSession; assessment: ClassAssessment | null; assessment_status: string }>(
    `/teaching/sessions/${publicId}/finish/`,
    { method: "POST", body: JSON.stringify(input) },
  );
}

export function submitClassAssessment(publicId: string, answers: Array<{ question_id: string; selected_option: number }>) {
  return apiFetch<ClassAssessment>(`/teaching/sessions/${publicId}/assessment/submit/`, {
    method: "POST",
    body: JSON.stringify({ answers }),
  });
}
