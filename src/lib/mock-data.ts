/**
 * Mock data for the prototype.
 * Later, replace these exports with calls to the Python backend (e.g. FastAPI)
 * — the types below can stay the same.
 */

// ---------- Types ----------
export type Status = "Active" | "Inactive";

export type Student = {
  id: string;
  name: string;
  email: string;
  grade: string;
  school: string;
  className: string;
  progress: number;
  status: Status;
};

export type Teacher = {
  id: string;
  name: string;
  email: string;
  subject: string;
  school: string;
  classes: number;
  status: Status;
};

export type SchoolRow = {
  id: string;
  name: string;
  city: string;
  principal: string;
  students: number;
  status: Status;
};

export type ClassRow = {
  id: string;
  name: string;
  school: string;
  grade: string;
  teacher: string;
  students: number;
};

export type Subject = {
  id: string;
  name: string;
  code: string;
  grade: string;
  lessons: number;
  status: Status;
};

export type Lesson = {
  id: string;
  title: string;
  subject: string;
  grade: string;
  duration: number;
  status: "Published" | "Draft";
};

export type ServiceStatus = "Online" | "Degraded" | "Offline";

export type AIModel = {
  id: string;
  name: string;
  version: string;
  role: string;
  status: ServiceStatus;
  latencyMs: number;
  requestsToday: number;
  uptime: number;
  gpuUsage: number;
  contextWindow: string;
  endpoint: string;
};

export type VoiceModel = {
  id: string;
  name: string;
  type: "Speech-to-Text" | "Text-to-Speech";
  languages: string;
  status: ServiceStatus;
  latencyMs: number;
  usageToday: number;
};

export type QdrantCollection = {
  id: string;
  name: string;
  vectors: number;
  dimension: number;
  segments: number;
  status: "Green" | "Yellow" | "Red";
};

export type KBDocument = {
  id: string;
  title: string;
  subject: string;
  collection: string;
  chunks: number;
  status: "Indexed" | "Processing" | "Failed";
};

// ---------- Shared option lists (used by forms) ----------
export const schoolNames = [
  "Greenwood High",
  "Sunrise Academy",
  "Lakeview School",
  "Riverside Public",
];
export const grades = ["Grade 6", "Grade 7", "Grade 8", "Grade 9", "Grade 10"];
export const subjectNames = ["Mathematics", "Science", "English", "History", "Computer Science"];

// ---------- Data ----------
export const students: Student[] = [
  { id: "S-1001", name: "Aarav Sharma", email: "aarav@student.io", grade: "Grade 8", school: "Greenwood High", className: "8-A", progress: 82, status: "Active" },
  { id: "S-1002", name: "Diya Patel", email: "diya@student.io", grade: "Grade 9", school: "Sunrise Academy", className: "9-B", progress: 91, status: "Active" },
  { id: "S-1003", name: "Kabir Singh", email: "kabir@student.io", grade: "Grade 7", school: "Lakeview School", className: "7-A", progress: 64, status: "Active" },
  { id: "S-1004", name: "Ananya Iyer", email: "ananya@student.io", grade: "Grade 10", school: "Greenwood High", className: "10-C", progress: 77, status: "Inactive" },
  { id: "S-1005", name: "Rohan Mehta", email: "rohan@student.io", grade: "Grade 6", school: "Riverside Public", className: "6-A", progress: 55, status: "Active" },
  { id: "S-1006", name: "Ishita Rao", email: "ishita@student.io", grade: "Grade 8", school: "Sunrise Academy", className: "8-B", progress: 88, status: "Active" },
  { id: "S-1007", name: "Vivaan Gupta", email: "vivaan@student.io", grade: "Grade 9", school: "Lakeview School", className: "9-A", progress: 72, status: "Active" },
  { id: "S-1008", name: "Meera Nair", email: "meera@student.io", grade: "Grade 7", school: "Riverside Public", className: "7-B", progress: 46, status: "Inactive" },
];

export const teachers: Teacher[] = [
  { id: "T-201", name: "Priya Verma", email: "priya@school.io", subject: "Mathematics", school: "Greenwood High", classes: 4, status: "Active" },
  { id: "T-202", name: "Arjun Reddy", email: "arjun@school.io", subject: "Science", school: "Sunrise Academy", classes: 3, status: "Active" },
  { id: "T-203", name: "Sneha Kapoor", email: "sneha@school.io", subject: "English", school: "Lakeview School", classes: 5, status: "Active" },
  { id: "T-204", name: "Rahul Das", email: "rahul@school.io", subject: "History", school: "Riverside Public", classes: 2, status: "Inactive" },
  { id: "T-205", name: "Kavya Menon", email: "kavya@school.io", subject: "Computer Science", school: "Greenwood High", classes: 3, status: "Active" },
];

export const schools: SchoolRow[] = [
  { id: "SC-01", name: "Greenwood High", city: "Bengaluru", principal: "Dr. Anil Kumar", students: 820, status: "Active" },
  { id: "SC-02", name: "Sunrise Academy", city: "Chennai", principal: "Mrs. Lakshmi R.", students: 640, status: "Active" },
  { id: "SC-03", name: "Lakeview School", city: "Hyderabad", principal: "Mr. Farhan Ali", students: 510, status: "Active" },
  { id: "SC-04", name: "Riverside Public", city: "Kochi", principal: "Ms. Teresa Joseph", students: 390, status: "Inactive" },
];

export const classes: ClassRow[] = [
  { id: "C-801", name: "8-A", school: "Greenwood High", grade: "Grade 8", teacher: "Priya Verma", students: 32 },
  { id: "C-902", name: "9-B", school: "Sunrise Academy", grade: "Grade 9", teacher: "Arjun Reddy", students: 28 },
  { id: "C-701", name: "7-A", school: "Lakeview School", grade: "Grade 7", teacher: "Sneha Kapoor", students: 30 },
  { id: "C-1003", name: "10-C", school: "Greenwood High", grade: "Grade 10", teacher: "Kavya Menon", students: 26 },
  { id: "C-601", name: "6-A", school: "Riverside Public", grade: "Grade 6", teacher: "Rahul Das", students: 24 },
];

export const subjects: Subject[] = [
  { id: "SUB-1", name: "Mathematics", code: "MATH", grade: "Grade 8", lessons: 42, status: "Active" },
  { id: "SUB-2", name: "Science", code: "SCI", grade: "Grade 8", lessons: 38, status: "Active" },
  { id: "SUB-3", name: "English", code: "ENG", grade: "Grade 9", lessons: 30, status: "Active" },
  { id: "SUB-4", name: "History", code: "HIS", grade: "Grade 7", lessons: 24, status: "Inactive" },
  { id: "SUB-5", name: "Computer Science", code: "CS", grade: "Grade 10", lessons: 28, status: "Active" },
];

export const lessons: Lesson[] = [
  { id: "L-01", title: "Linear Equations", subject: "Mathematics", grade: "Grade 8", duration: 35, status: "Published" },
  { id: "L-02", title: "Photosynthesis", subject: "Science", grade: "Grade 8", duration: 30, status: "Published" },
  { id: "L-03", title: "Essay Writing Basics", subject: "English", grade: "Grade 9", duration: 40, status: "Draft" },
  { id: "L-04", title: "The Mughal Empire", subject: "History", grade: "Grade 7", duration: 25, status: "Published" },
  { id: "L-05", title: "Intro to Python", subject: "Computer Science", grade: "Grade 10", duration: 45, status: "Published" },
  { id: "L-06", title: "Quadratic Equations", subject: "Mathematics", grade: "Grade 9", duration: 40, status: "Draft" },
];

export const aiModels: AIModel[] = [
  { id: "mistral", name: "Mistral", version: "Mistral 7B Instruct v0.3", role: "Primary tutor / explanations", status: "Online", latencyMs: 420, requestsToday: 12840, uptime: 99.9, gpuUsage: 68, contextWindow: "32K", endpoint: "http://localhost:8001/v1" },
  { id: "qwen", name: "Qwen", version: "Qwen2.5 7B Instruct", role: "Quiz generation / multilingual", status: "Degraded", latencyMs: 910, requestsToday: 6420, uptime: 98.2, gpuUsage: 84, contextWindow: "128K", endpoint: "http://localhost:8002/v1" },
];

export const voiceModels: VoiceModel[] = [
  { id: "whisper", name: "Whisper Large v3", type: "Speech-to-Text", languages: "EN, HI, TA, TE", status: "Online", latencyMs: 650, usageToday: 3210 },
  { id: "piper", name: "Piper TTS", type: "Text-to-Speech", languages: "EN, HI", status: "Online", latencyMs: 180, usageToday: 4105 },
  { id: "xtts", name: "XTTS v2", type: "Text-to-Speech", languages: "EN, HI, TA", status: "Offline", latencyMs: 0, usageToday: 0 },
];

export const qdrant = {
  host: "http://localhost:6333",
  version: "v1.12",
  status: "Online" as ServiceStatus,
  embeddingModel: "bge-m3",
};

export const qdrantCollections: QdrantCollection[] = [
  { id: "QC-1", name: "curriculum_math", vectors: 48210, dimension: 1024, segments: 6, status: "Green" },
  { id: "QC-2", name: "curriculum_science", vectors: 39875, dimension: 1024, segments: 5, status: "Green" },
  { id: "QC-3", name: "curriculum_english", vectors: 21430, dimension: 1024, segments: 3, status: "Yellow" },
  { id: "QC-4", name: "teacher_notes", vectors: 8120, dimension: 1024, segments: 2, status: "Green" },
];

export const kbDocuments: KBDocument[] = [
  { id: "D-01", title: "NCERT Maths Class 8.pdf", subject: "Mathematics", collection: "curriculum_math", chunks: 1240, status: "Indexed" },
  { id: "D-02", title: "Science Lab Manual.pdf", subject: "Science", collection: "curriculum_science", chunks: 860, status: "Indexed" },
  { id: "D-03", title: "Grammar Handbook.docx", subject: "English", collection: "curriculum_english", chunks: 410, status: "Processing" },
  { id: "D-04", title: "History Timeline.pdf", subject: "History", collection: "teacher_notes", chunks: 0, status: "Failed" },
];

// ---------- Dashboard / Reports ----------
export const weeklyActivity = [
  { label: "Mon", value: 1240 },
  { label: "Tue", value: 1580 },
  { label: "Wed", value: 1420 },
  { label: "Thu", value: 1890 },
  { label: "Fri", value: 1710 },
  { label: "Sat", value: 920 },
  { label: "Sun", value: 680 },
];

export const monthlyActiveStudents = [
  { label: "Jul", value: 1820 },
  { label: "Aug", value: 2140 },
  { label: "Sep", value: 2380 },
  { label: "Oct", value: 2290 },
  { label: "Nov", value: 2610 },
  { label: "Dec", value: 2360 },
];

export const completionBySubject = [
  { label: "Mathematics", value: 78 },
  { label: "Science", value: 84 },
  { label: "English", value: 71 },
  { label: "History", value: 63 },
  { label: "Computer Science", value: 89 },
];

export const recentActivity = [
  { id: 1, text: "Diya Patel completed “Photosynthesis”", time: "5 min ago" },
  { id: 2, text: "Priya Verma published “Linear Equations”", time: "22 min ago" },
  { id: 3, text: "Qwen latency above 800 ms", time: "1 hr ago" },
  { id: 4, text: "Grammar Handbook.docx uploaded to Qdrant", time: "2 hr ago" },
  { id: 5, text: "New school onboarded: Riverside Public", time: "Yesterday" },
];

