"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpen, CheckCircle2, GraduationCap, Loader2, Sparkles } from "lucide-react";
import { apiListAll, Lesson, Student, Subject } from "@/lib/api";

type LoadState = "loading" | "ready" | "error";

const fieldClass =
  "mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-3.5 text-sm text-slate-800 outline-none transition focus:border-indigo-400 focus:ring-4 focus:ring-indigo-100 disabled:bg-slate-100";

export default function StudentJoinPage() {
  const router = useRouter();
  const [students, setStudents] = useState<Student[]>([]);
  const [studentId, setStudentId] = useState("");
  const [grade, setGrade] = useState("8");
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [subjectId, setSubjectId] = useState("");
  const [lessonId, setLessonId] = useState("");
  const [language, setLanguage] = useState<"en" | "ml">("en");
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    apiListAll<Student>("/students/")
      .then((rows) => {
        if (!live) return;
        const active = rows.filter((s) => s.status === "Active");
        setStudents(active);
        if (active[0]) {
          setStudentId(String(active[0].id));
          setGrade(String(active[0].grade));
        }
      })
      .catch(() => {});
    return () => {
      live = false;
    };
  }, []);

  useEffect(() => {
    let live = true;
    apiListAll<Subject>(`/subjects/?grade=${grade}&status=Active`)
      .then((subjectRows) => {
        if (!live) return;
        setSubjects(subjectRows);
        setSubjectId(subjectRows[0] ? String(subjectRows[0].id) : "");
        setError("");
        setLoadState("ready");
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(err instanceof Error ? err.message : "Could not load SCERT subjects.");
        setLoadState("error");
      });
    return () => {
      live = false;
    };
  }, [grade]);

  useEffect(() => {
    let live = true;
    if (!subjectId) return;
    apiListAll<Lesson>(`/lessons/?subject=${subjectId}&status=Published`)
      .then((rows) => {
        if (!live) return;
        setLessons(rows);
        setLessonId(rows[0] ? String(rows[0].id) : "");
      })
      .catch(() => {
        if (live) {
          setLessons([]);
          setLessonId("");
        }
      });
    return () => {
      live = false;
    };
  }, [subjectId]);

  const visibleLessons = useMemo(
    () => (subjectId ? lessons.filter((l) => String(l.subject) === subjectId) : []),
    [lessons, subjectId],
  );
  const selectedStudent = useMemo(
    () => students.find((item) => String(item.id) === studentId),
    [students, studentId],
  );
  const selectedSubject = useMemo(
    () => subjects.find((item) => String(item.id) === subjectId),
    [subjects, subjectId],
  );
  const selectedLesson = useMemo(
    () => visibleLessons.find((item) => String(item.id) === lessonId),
    [visibleLessons, lessonId],
  );
  const canJoin = Boolean(selectedStudent && selectedSubject && selectedLesson && loadState === "ready");

  function startClass() {
    if (!canJoin) return;
    const query = new URLSearchParams({
      studentId: String(selectedStudent!.id),
      grade,
      subjectId,
      lessonId,
      language,
      autostart: "1",
    });
    router.push(`/classroom?${query.toString()}`);
  }

  return (
    <main className="student-portal min-h-screen bg-[#f7f8fc] px-4 py-6 text-slate-900 sm:px-8 lg:px-10">
      <div className="student-portal__inner mx-auto max-w-6xl">
        <header className="student-portal__header mb-7 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex size-11 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200">
              <Sparkles className="size-5" />
            </div>
            <div>
              <p className="text-lg font-bold tracking-tight">SCERT AI Teacher</p>
              <p className="text-xs text-slate-500">Classes 1–12 Personal Learning Classroom</p>
            </div>
          </div>
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">
            SCERT Syllabus · Classes 1–12
          </span>
        </header>

        <section className="student-hero grid items-center gap-7 lg:grid-cols-[1.05fr_.95fr]">
          <div className="pb-4">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700">
              <Sparkles className="size-3.5" /> Learn interactively with your AI teacher
            </div>
            <h1 className="max-w-xl text-4xl leading-tight font-bold tracking-tight sm:text-5xl">
              Your SCERT classroom.<br />
              <span className="text-indigo-600">Your pace.</span>
            </h1>
            <p className="mt-5 max-w-lg text-base leading-7 text-slate-600">
              Pick your class, subject, chapter, and language. Maya, your AI teacher, starts teaching right away in
              English or Malayalam and remembers your progress across classes.
            </p>
            <div className="mt-7 flex flex-wrap gap-3 text-sm text-slate-600">
              <span className="inline-flex items-center gap-2">
                <CheckCircle2 className="size-4 text-emerald-500" /> Ask doubts anytime
              </span>
              <span className="inline-flex items-center gap-2">
                <CheckCircle2 className="size-4 text-emerald-500" /> End-of-class quiz &amp; memory
              </span>
            </div>
          </div>

          <div className="teacher-preview relative overflow-hidden rounded-[2rem] bg-slate-900 p-6 text-white shadow-2xl sm:p-7">
            <div className="absolute -top-20 -right-12 size-64 rounded-full bg-violet-400/20 blur-3xl" />
            <div className="relative">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold tracking-[.2em] text-indigo-200 uppercase">Ready when you are</span>
                <span className="flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1.5 text-xs">
                  <span className="size-2 rounded-full bg-emerald-400" /> Live AI Teacher
                </span>
              </div>
              <div className="mx-auto mt-7 flex size-36 items-center justify-center rounded-full border border-white/20 bg-gradient-to-br from-amber-100 via-rose-200 to-indigo-200 shadow-[0_0_70px_rgba(196,181,253,.28)]">
                <div className="flex size-28 items-center justify-center rounded-full bg-gradient-to-br from-[#f6d2c0] to-[#c78c83] text-5xl">
                  👩🏻‍🏫
                </div>
              </div>
              <div className="mt-5 text-center">
                <p className="text-xl font-semibold">Meet Maya</p>
                <p className="mt-1 text-sm text-indigo-200">Explains, checks understanding, and adapts to you</p>
              </div>
              <div className="mt-7 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-xl bg-white/10 p-3">
                  <BookOpen className="mx-auto mb-1.5 size-4" />
                  SCERT
                </div>
                <div className="rounded-xl bg-white/10 p-3">
                  <Sparkles className="mx-auto mb-1.5 size-4" />
                  Live Video
                </div>
                <div className="rounded-xl bg-white/10 p-3">
                  <GraduationCap className="mx-auto mb-1.5 size-4" />
                  EN / ML
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="join-class-panel mt-8 rounded-[1.75rem] border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="mb-7 flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-bold tracking-[.16em] text-indigo-600 uppercase">Start learning</p>
              <h2 className="mt-1 text-2xl font-bold">Choose your SCERT lesson</h2>
              <p className="mt-1 text-sm text-slate-500">
                Select Class (1–12), Subject, Chapter, and Language to begin immediately.
              </p>
            </div>
            <span className="rounded-xl bg-slate-100 px-3 py-2 text-xs font-medium text-slate-600">
              Class → Subject → Chapter → Language
            </span>
          </div>

          {loadState === "loading" && (
            <div className="flex items-center gap-2 py-8 text-sm text-slate-500">
              <Loader2 className="size-4 animate-spin" /> Loading SCERT curriculum…
            </div>
          )}
          {loadState === "error" && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">
              {error}
              <p className="mt-1 text-xs">Check that Django is running at http://127.0.0.1:8000.</p>
            </div>
          )}
          {loadState === "ready" && (
            <>
              <div className="grid gap-5 md:grid-cols-2">
                {students.length > 1 && (
                  <label className="text-sm font-semibold text-slate-700 md:col-span-2">
                    Student Profile
                    <select
                      className={fieldClass}
                      value={studentId}
                      onChange={(e) => {
                        const nextId = e.target.value;
                        setStudentId(nextId);
                        const matched = students.find((s) => String(s.id) === nextId);
                        if (matched) setGrade(String(matched.grade));
                      }}
                    >
                      {students.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.name} (Class {s.grade})
                        </option>
                      ))}
                    </select>
                  </label>
                )}

                <label className="text-sm font-semibold text-slate-700">
                  Class (1–12)
                  <select
                    className={fieldClass}
                    value={grade}
                    onChange={(e) => {
                      setGrade(e.target.value);
                      setSubjectId("");
                      setLessonId("");
                    }}
                  >
                    {Array.from({ length: 12 }, (_, i) => (
                      <option key={i + 1} value={i + 1}>
                        Class {i + 1}
                      </option>
                    ))}
                  </select>
                </label>

                <label className="text-sm font-semibold text-slate-700">
                  Subject
                  <select
                    className={fieldClass}
                    value={subjectId}
                    onChange={(e) => {
                      setSubjectId(e.target.value);
                      setLessonId("");
                    }}
                    disabled={!subjects.length}
                  >
                    {subjects.length ? (
                      subjects.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.name}
                        </option>
                      ))
                    ) : (
                      <option value="">No active subjects for Class {grade}</option>
                    )}
                  </select>
                </label>

                <label className="text-sm font-semibold text-slate-700">
                  Chapter / Lesson
                  <select
                    className={fieldClass}
                    value={lessonId}
                    onChange={(e) => setLessonId(e.target.value)}
                    disabled={!visibleLessons.length}
                  >
                    {visibleLessons.length ? (
                      visibleLessons.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.order}. {item.title}
                        </option>
                      ))
                    ) : (
                      <option value="">No published chapters available</option>
                    )}
                  </select>
                </label>

                <label className="text-sm font-semibold text-slate-700">
                  Teaching Language
                  <select
                    className={fieldClass}
                    value={language}
                    onChange={(e) => setLanguage(e.target.value as "en" | "ml")}
                  >
                    <option value="en">English</option>
                    <option value="ml">മലയാളം (Malayalam)</option>
                  </select>
                </label>
              </div>

              {(!students.length || !subjects.length || !visibleLessons.length) && (
                <div className="mt-5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
                  <p className="font-semibold">Class {grade} needs curriculum setup before starting.</p>
                  <p className="mt-1">
                    Add at least one active student, active subject, and published chapter in{" "}
                    <span className="font-medium">Classes &amp; Subjects</span>.
                  </p>
                </div>
              )}

              <div className="mt-7 flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-6">
                <div className="text-xs text-slate-500">
                  {selectedStudent ? `${selectedStudent.name} · Class ${grade}` : "No student selected"}
                  {selectedSubject ? ` · ${selectedSubject.name}` : ""}
                  {selectedLesson ? ` · ${selectedLesson.duration_minutes} min` : ""}
                </div>
                <button
                  onClick={startClass}
                  disabled={!canJoin}
                  className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 text-sm font-semibold text-white shadow-lg shadow-indigo-200 transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Start Class <ArrowRight className="size-4" />
                </button>
              </div>
            </>
          )}
        </section>
      </div>
    </main>
  );
}
