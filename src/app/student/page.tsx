"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpen, CheckCircle2, GraduationCap, Loader2, School, Sparkles } from "lucide-react";
import { apiList, ClassRoom, Lesson, Subject } from "@/lib/api";

type LoadState = "loading" | "ready" | "error";

const fieldClass = "mt-2 h-12 w-full rounded-xl border border-slate-200 bg-white px-3.5 text-sm text-slate-800 outline-none transition focus:border-indigo-400 focus:ring-4 focus:ring-indigo-100 disabled:bg-slate-100";

export default function StudentJoinPage() {
  const router = useRouter();
  const [grade, setGrade] = useState("7");
  const [classes, setClasses] = useState<ClassRoom[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [classId, setClassId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [lessonId, setLessonId] = useState("");
  const [language, setLanguage] = useState("en");
  const [loadState, setLoadState] = useState<LoadState>("loading");
  const [error, setError] = useState("");

  useEffect(() => {
    let live = true;
    setLoadState("loading");
    Promise.all([
      apiList<ClassRoom>(`/classes/?grade=${grade}`),
      apiList<Subject>(`/subjects/?grade=${grade}&status=Active`),
    ])
      .then(([classRows, subjectRows]) => {
        if (!live) return;
        setClasses(classRows);
        setSubjects(subjectRows);
        setClassId(classRows[0] ? String(classRows[0].id) : "");
        setSubjectId(subjectRows[0] ? String(subjectRows[0].id) : "");
        setError("");
        setLoadState("ready");
      })
      .catch((err: unknown) => {
        if (!live) return;
        setError(err instanceof Error ? err.message : "Could not load classes from the school system.");
        setLoadState("error");
      });
    return () => { live = false; };
  }, [grade]);

  useEffect(() => {
    let live = true;
    if (!subjectId) { setLessons([]); setLessonId(""); return; }
    apiList<Lesson>(`/lessons/?subject=${subjectId}&status=Published`)
      .then((rows) => {
        if (!live) return;
        setLessons(rows);
        setLessonId(rows[0] ? String(rows[0].id) : "");
      })
      .catch(() => { if (live) { setLessons([]); setLessonId(""); } });
    return () => { live = false; };
  }, [subjectId]);

  const selectedClass = useMemo(() => classes.find((item) => String(item.id) === classId), [classes, classId]);
  const selectedSubject = useMemo(() => subjects.find((item) => String(item.id) === subjectId), [subjects, subjectId]);
  const selectedLesson = useMemo(() => lessons.find((item) => String(item.id) === lessonId), [lessons, lessonId]);
  const canJoin = Boolean(selectedClass && selectedSubject && selectedLesson && loadState === "ready");

  function joinClass() {
    if (!canJoin) return;
    const query = new URLSearchParams({
      classId,
      className: selectedClass!.name,
      school: selectedClass!.school_name,
      grade,
      subjectId,
      subject: selectedSubject!.name,
      lessonId,
      lesson: selectedLesson!.title,
      language,
    });
    router.push(`/classroom?${query.toString()}`);
  }

  return (
    <main className="student-portal min-h-screen bg-[#f7f8fc] px-4 py-6 text-slate-900 sm:px-8 lg:px-10">
      <div className="student-portal__inner mx-auto max-w-6xl">
        <header className="student-portal__header mb-7 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="flex size-11 items-center justify-center rounded-2xl bg-indigo-600 text-white shadow-lg shadow-indigo-200"><Sparkles className="size-5" /></div>
            <div><p className="text-lg font-bold tracking-tight">AI Teacher</p><p className="text-xs text-slate-500">Your personal learning classroom</p></div>
          </div>
          <span className="rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-700">Student portal preview</span>
        </header>

        <section className="student-hero grid items-center gap-7 lg:grid-cols-[1.05fr_.95fr]">
          <div className="pb-4">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700"><Sparkles className="size-3.5" /> Learn by talking to your AI teacher</div>
            <h1 className="max-w-xl text-4xl leading-tight font-bold tracking-tight sm:text-5xl">Your classroom.<br /><span className="text-indigo-600">Your pace.</span></h1>
            <p className="mt-5 max-w-lg text-base leading-7 text-slate-600">Choose your class and lesson. Your AI teacher is ready to explain, answer questions and help you learn in English or Malayalam.</p>
            <div className="mt-7 flex flex-wrap gap-3 text-sm text-slate-600">
              <span className="inline-flex items-center gap-2"><CheckCircle2 className="size-4 text-emerald-500" /> Ask questions anytime</span>
              <span className="inline-flex items-center gap-2"><CheckCircle2 className="size-4 text-emerald-500" /> Learn in your language</span>
            </div>
          </div>

          <div className="teacher-preview relative overflow-hidden rounded-[2rem] p-6 text-white shadow-2xl sm:p-7">
            <div className="absolute -top-20 -right-12 size-64 rounded-full bg-violet-400/20 blur-3xl" />
            <div className="relative">
              <div className="flex items-center justify-between"><span className="text-xs font-semibold tracking-[.2em] text-indigo-200 uppercase">Ready when you are</span><span className="flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1.5 text-xs"><span className="size-2 rounded-full bg-emerald-400" /> AI classroom</span></div>
              <div className="mx-auto mt-7 flex size-36 items-center justify-center rounded-full border border-white/20 bg-gradient-to-br from-amber-100 via-rose-200 to-indigo-200 shadow-[0_0_70px_rgba(196,181,253,.28)]">
                <div className="flex size-28 items-center justify-center rounded-full bg-gradient-to-br from-[#f6d2c0] to-[#c78c83] text-5xl">👩🏻‍🏫</div>
              </div>
              <div className="mt-5 text-center"><p className="text-xl font-semibold">Meet your AI teacher</p><p className="mt-1 text-sm text-indigo-200">Ask, explore and understand</p></div>
              <div className="mt-7 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-xl bg-white/10 p-3"><BookOpen className="mx-auto mb-1.5 size-4" />Lessons</div>
                <div className="rounded-xl bg-white/10 p-3"><Sparkles className="mx-auto mb-1.5 size-4" />Live AI</div>
                <div className="rounded-xl bg-white/10 p-3"><GraduationCap className="mx-auto mb-1.5 size-4" />Your pace</div>
              </div>
            </div>
          </div>
        </section>

        <section className="join-class-panel mt-8 rounded-[1.75rem] border border-slate-200 bg-white p-5 shadow-sm sm:p-7">
          <div className="mb-7 flex flex-wrap items-start justify-between gap-3">
            <div><p className="text-xs font-bold tracking-[.16em] text-indigo-600 uppercase">Start learning</p><h2 className="mt-1 text-2xl font-bold">Join your class</h2><p className="mt-1 text-sm text-slate-500">Select your class and the lesson you want to attend.</p></div>
            <span className="rounded-xl bg-slate-100 px-3 py-2 text-xs font-medium text-slate-600">Step 1 of 1 · Choose & join</span>
          </div>

          {loadState === "loading" && <div className="flex items-center gap-2 py-8 text-sm text-slate-500"><Loader2 className="size-4 animate-spin" /> Loading classes and subjects…</div>}
          {loadState === "error" && <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-700">{error}<p className="mt-1 text-xs">Check that Django is running at http://127.0.0.1:8000.</p></div>}
          {loadState === "ready" && (
            <>
              <div className="grid gap-5 md:grid-cols-2">
                <label className="text-sm font-semibold text-slate-700">Grade
                  <select className={fieldClass} value={grade} onChange={(e) => setGrade(e.target.value)}>{Array.from({ length: 12 }, (_, i) => <option key={i + 1} value={i + 1}>Grade {i + 1}</option>)}</select>
                </label>
                <label className="text-sm font-semibold text-slate-700">Class
                  <select className={fieldClass} value={classId} onChange={(e) => setClassId(e.target.value)} disabled={!classes.length}>
                    {classes.length ? classes.map((item) => <option key={item.id} value={item.id}>{item.name} · {item.school_name}</option>) : <option value="">No classes available for this grade</option>}
                  </select>
                </label>
                <label className="text-sm font-semibold text-slate-700">Subject
                  <select className={fieldClass} value={subjectId} onChange={(e) => setSubjectId(e.target.value)} disabled={!subjects.length}>
                    {subjects.length ? subjects.map((item) => <option key={item.id} value={item.id}>{item.name}</option>) : <option value="">No subjects available for this grade</option>}
                  </select>
                </label>
                <label className="text-sm font-semibold text-slate-700">Lesson
                  <select className={fieldClass} value={lessonId} onChange={(e) => setLessonId(e.target.value)} disabled={!lessons.length}>
                    {lessons.length ? lessons.map((item) => <option key={item.id} value={item.id}>{item.title}</option>) : <option value="">No published lessons available</option>}
                  </select>
                </label>
                <label className="text-sm font-semibold text-slate-700 md:col-span-2">Teaching language
                  <select className={fieldClass} value={language} onChange={(e) => setLanguage(e.target.value)}><option value="en">English</option><option value="ml">മലയാളം (Malayalam)</option></select>
                </label>
              </div>
              {!classes.length || !subjects.length || !lessons.length ? <div className="mt-5 flex items-start gap-3 rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800"><School className="mt-0.5 size-5 shrink-0" /><div><p className="font-semibold">This grade is not ready for a live class yet.</p><p className="mt-1">The school/LMS team needs to add a class, an active subject and at least one published lesson. You do not need to manage those records yourself.</p></div></div> : null}
              <div className="mt-7 flex flex-wrap items-center justify-between gap-4 border-t border-slate-100 pt-6">
                <div className="text-xs text-slate-500">{selectedClass ? `${selectedClass.school_name} · ${selectedClass.name}` : "Select a class to continue"}{selectedLesson ? ` · ${selectedLesson.duration_minutes} min lesson` : ""}</div>
                <button onClick={joinClass} disabled={!canJoin} className="inline-flex h-12 items-center justify-center gap-2 rounded-xl bg-indigo-600 px-6 text-sm font-semibold text-white shadow-lg shadow-indigo-200 transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-40">Join class <ArrowRight className="size-4" /></button>
              </div>
            </>
          )}
        </section>
        <footer className="student-portal__footer py-5 text-center text-xs text-slate-400">AI Teacher · Student learning experience preview</footer>
      </div>
    </main>
  );
}
