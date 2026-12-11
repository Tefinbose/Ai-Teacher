"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { BookOpen, Loader2, Mic, MicOff, PhoneOff, Send, Sparkles } from "lucide-react";
import { Badge, Card, ErrorBanner, PageHeader } from "@/components/ui";
import {
  apiListAll, ClassAssessment, finishTeachingSession, Lesson, startTeachingSession,
  Student, Subject, submitClassAssessment, TeachingSession,
} from "@/lib/api";

type Turn = { role: "student" | "teacher"; text: string; id: string };

export default function ClassroomPage() {
  const [students, setStudents] = useState<Student[]>([]);
  const [subjects, setSubjects] = useState<Subject[]>([]);
  const [lessons, setLessons] = useState<Lesson[]>([]);
  const [studentId, setStudentId] = useState("");
  const [subjectId, setSubjectId] = useState("");
  const [lessonId, setLessonId] = useState("");
  const [language, setLanguage] = useState<"en" | "ml">("en");
  const [session, setSession] = useState<TeachingSession | null>(null);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [message, setMessage] = useState("");
  const [assessment, setAssessment] = useState<ClassAssessment | null>(null);
  const [answers, setAnswers] = useState<Record<string, number>>({});
  const [result, setResult] = useState<ClassAssessment | null>(null);
  const [loading, setLoading] = useState(false);
  const [connected, setConnected] = useState(false);
  const [micOn, setMicOn] = useState(true);
  const [speaking, setSpeaking] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const audioRef = useRef<HTMLAudioElement>(null);
  const callRef = useRef<any>(null);
  const sessionRef = useRef<TeachingSession | null>(null);
  const turnsRef = useRef<Turn[]>([]);

  useEffect(() => { sessionRef.current = session; }, [session]);
  useEffect(() => { turnsRef.current = turns; }, [turns]);

  useEffect(() => {
    Promise.all([
      apiListAll<Student>("/students/"),
      apiListAll<Subject>("/subjects/"),
      apiListAll<Lesson>("/lessons/"),
    ]).then(([studentRows, subjectRows, lessonRows]) => {
      setStudents(studentRows.filter((s) => s.status === "Active"));
      setSubjects(subjectRows.filter((s) => s.status === "Active"));
      setLessons(lessonRows.filter((l) => l.status === "Published"));
    }).catch((err) => setError(err instanceof Error ? err.message : "Could not load classroom data."));
  }, []);

  const selectedStudent = students.find((s) => String(s.id) === studentId);
  const gradeSubjects = useMemo(
    () => subjects.filter((s) => s.grade === selectedStudent?.grade),
    [subjects, selectedStudent],
  );
  const subjectLessons = useMemo(
    () => lessons.filter((l) => String(l.subject) === subjectId),
    [lessons, subjectId],
  );

  function appendTurn(role: Turn["role"], text: string) {
    const clean = text.trim();
    if (!clean) return;
    const last = turnsRef.current[turnsRef.current.length - 1];
    if (last && last.role === role && last.text === clean) return;
    const next = [...turnsRef.current, { role, text: clean, id: `${Date.now()}-${Math.random()}` }];
    turnsRef.current = next;
    setTurns(next);
  }

  async function disconnect() {
    const call = callRef.current;
    callRef.current = null;
    if (call) {
      try { await call.leave(); } catch { /* already left */ }
      try { await call.destroy(); } catch { /* already destroyed */ }
    }
    if (videoRef.current) videoRef.current.srcObject = null;
    if (audioRef.current) audioRef.current.srcObject = null;
    setConnected(false);
    setSpeaking(false);
  }

  async function connect(conversationUrl: string) {
    const Daily = (await import("@daily-co/daily-js")).default;
    const call = Daily.createCallObject({ subscribeToTracksAutomatically: true });
    callRef.current = call;
    call.on("track-started", (event: any) => {
      if (event.participant?.local) return;
      if (event.track?.kind === "video" && videoRef.current) {
        videoRef.current.srcObject = new MediaStream([event.track]);
      }
      if (event.track?.kind === "audio" && audioRef.current) {
        audioRef.current.srcObject = new MediaStream([event.track]);
      }
    });
    call.on("track-stopped", (event: any) => {
      if (!event.participant?.local && event.track?.kind === "video" && videoRef.current) {
        videoRef.current.srcObject = null;
      }
    });
    call.on("app-message", (event: any) => {
      const data = event?.data;
      if (!data || typeof data !== "object") return;
      const props = data.properties || {};
      const role = props.role || props.speaker || data.role;
      const text = props.text || props.transcript || props.utterance || data.text;
      if (data.event_type === "conversation.utterance" && text) {
        if (["user", "student"].includes(role)) appendTurn("student", text);
        if (["assistant", "pal", "replica", "teacher"].includes(role)) appendTurn("teacher", text);
      }
      if (data.event_type === "conversation.started_speaking") setSpeaking(true);
      if (data.event_type === "conversation.stopped_speaking") setSpeaking(false);
    });
    await call.join({ url: conversationUrl, startVideoOff: false, startAudioOff: false });
    setConnected(true);
    call.sendAppMessage({
      message_type: "conversation", event_type: "conversation.respond",
      conversation_id: sessionRef.current?.tavus_conversation_id,
      properties: { text: "Please begin teaching this lesson now. Start with a friendly introduction and teach in small steps. Pause for questions." },
    }, "*");
  }

  async function startClass() {
    if (!studentId || !subjectId || !lessonId) return;
    setLoading(true); setError(null); setTurns([]); turnsRef.current = []; setAssessment(null); setResult(null); setAnswers({});
    try {
      await disconnect();
      const created = await startTeachingSession({
        student_id: Number(studentId), subject_id: Number(subjectId), lesson_id: Number(lessonId), language,
      });
      setSession(created.session);
      sessionRef.current = created.session;
      appendTurn("teacher", "Your classroom is ready. Let's begin!");
      await connect(created.session.conversation_url);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not start the live class.");
      await disconnect();
    } finally { setLoading(false); }
  }

  function sendMessage() {
    const text = message.trim();
    if (!text || !callRef.current || !session) return;
    appendTurn("student", text);
    try {
      callRef.current.sendAppMessage({
        message_type: "conversation", event_type: "conversation.interrupt",
        conversation_id: session.tavus_conversation_id,
      }, "*");
      callRef.current.sendAppMessage({
        message_type: "conversation", event_type: "conversation.respond",
        conversation_id: session.tavus_conversation_id, properties: { text },
      }, "*");
      setMessage("");
    } catch (err) { setError(err instanceof Error ? err.message : "Could not send your question."); }
  }

  async function toggleMic() {
    if (!callRef.current) return;
    try {
      const enabled = await callRef.current.localAudio();
      await callRef.current.setLocalAudio(!enabled);
      setMicOn(!enabled);
    } catch { setError("Could not change microphone state. Check browser permissions."); }
  }

  async function endClass() {
    if (!session) return;
    setLoading(true); setError(null);
    try {
      await disconnect();
      const transcript = turnsRef.current.map((turn) => ({ role: turn.role, content: turn.text }));
      const finished = await finishTeachingSession(session.public_id, {
        transcript,
        covered_concepts: [],
        summary: "Class transcript saved. The student completed the live lesson.",
      });
      setSession(finished.session);
      if (finished.assessment) setAssessment(finished.assessment);
      else setError(finished.assessment_status === "pending" ? "Class saved, but a quiz could not be generated yet. Check that lesson materials are indexed in Qdrant." : null);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not finish the class."); }
    finally { setLoading(false); }
  }

  function startAnotherClass() {
    setSession(null); sessionRef.current = null; setTurns([]); turnsRef.current = [];
    setAssessment(null); setResult(null); setAnswers({}); setError(null);
    setLessonId("");
  }

  async function submitQuiz() {
    if (!session || !assessment) return;
    setLoading(true); setError(null);
    try {
      const submitted = await submitClassAssessment(session.public_id, assessment.questions.map((q) => ({
        question_id: q.id, selected_option: answers[q.id] ?? -1,
      })).filter((answer) => answer.selected_option >= 0));
      setResult(submitted);
    } catch (err) { setError(err instanceof Error ? err.message : "Could not submit assessment."); }
    finally { setLoading(false); }
  }

  useEffect(() => () => { void disconnect(); }, []);

  return (
    <>
      <PageHeader title="Live AI Classroom" description="A syllabus-aligned virtual teacher powered by Tavus, Gemini and your curriculum knowledge base." />
      {error && <ErrorBanner message={error} onRetry={() => setError(null)} />}

      {!session && (
        <Card className="mb-5 p-5">
          <div className="mb-4 flex items-center gap-2"><Sparkles className="size-5 text-brand-violet" /><h2 className="font-semibold text-slate-900">Start a class</h2></div>
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            <label className="text-sm font-medium text-slate-700">Student
              <select value={studentId} onChange={(e) => { setStudentId(e.target.value); setSubjectId(""); setLessonId(""); }} className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3">
                <option value="">Select student</option>{students.map((student) => <option key={student.id} value={student.id}>{student.name} · Grade {student.grade}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">Subject
              <select value={subjectId} onChange={(e) => { setSubjectId(e.target.value); setLessonId(""); }} disabled={!studentId} className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3">
                <option value="">Select subject</option>{gradeSubjects.map((subject) => <option key={subject.id} value={subject.id}>{subject.name}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">Lesson
              <select value={lessonId} onChange={(e) => setLessonId(e.target.value)} disabled={!subjectId} className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3">
                <option value="">Select published lesson</option>{subjectLessons.map((lesson) => <option key={lesson.id} value={lesson.id}>{lesson.order}. {lesson.title}</option>)}
              </select>
            </label>
            <label className="text-sm font-medium text-slate-700">Teaching language
              <select value={language} onChange={(e) => setLanguage(e.target.value as "en" | "ml")} className="mt-1 h-10 w-full rounded-lg border border-slate-200 bg-white px-3">
                <option value="en">English</option><option value="ml">Malayalam</option>
              </select>
            </label>
          </div>
          <button onClick={startClass} disabled={loading || !studentId || !subjectId || !lessonId} className="mt-5 inline-flex h-10 items-center gap-2 rounded-lg bg-brand-blue px-4 text-sm font-semibold text-white disabled:opacity-50">
            {loading ? <Loader2 className="size-4 animate-spin" /> : <BookOpen className="size-4" />} Start live class
          </button>
        </Card>
      )}

      {session && session.status === "Active" && (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(360px,1fr)]">
          <Card className="overflow-hidden p-0">
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3">
              <div><p className="text-xs text-slate-500">GRADE {session.grade} · {session.subject_name}</p><h2 className="font-semibold text-slate-900">{session.lesson_title}</h2></div>
              <Badge value={speaking ? "Teacher speaking" : connected ? "Live" : "Connecting"} />
            </div>
            <div className="relative aspect-video bg-slate-950">
              <video ref={videoRef} autoPlay playsInline className="h-full w-full object-cover" />
              <audio ref={audioRef} autoPlay className="hidden" />
              {!connected && <div className="absolute inset-0 flex items-center justify-center text-sm text-white">Connecting to your teacher…</div>}
            </div>
            <div className="flex flex-wrap items-center gap-2 p-4">
              <button onClick={toggleMic} className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 text-sm">{micOn ? <Mic className="size-4" /> : <MicOff className="size-4" />}{micOn ? "Mute microphone" : "Unmute microphone"}</button>
              <button onClick={() => callRef.current?.sendAppMessage({ message_type: "conversation", event_type: "conversation.respond", conversation_id: session.tavus_conversation_id, properties: { text: "Please resume the lesson from exactly where you paused, without repeating the previous explanation." } }, "*")} className="inline-flex h-10 items-center gap-2 rounded-lg border border-slate-200 px-3 text-sm">Resume lesson</button>
              <button onClick={endClass} disabled={loading} className="ml-auto inline-flex h-10 items-center gap-2 rounded-lg bg-rose-600 px-3 text-sm font-semibold text-white disabled:opacity-50"><PhoneOff className="size-4" /> End class</button>
            </div>
          </Card>
          <Card className="flex min-h-[520px] flex-col p-0">
            <div className="border-b border-slate-100 px-5 py-4"><h2 className="font-semibold text-slate-900">Class conversation</h2><p className="text-xs text-slate-500">Interrupt or type a doubt at any time.</p></div>
            <div className="flex-1 space-y-3 overflow-y-auto p-4">
              {turns.map((turn) => <div key={turn.id} className={`max-w-[90%] rounded-xl px-3 py-2 text-sm ${turn.role === "student" ? "ml-auto bg-blue-50 text-blue-950" : "bg-slate-100 text-slate-800"}`}><p className="mb-1 text-[10px] font-bold uppercase tracking-wide opacity-60">{turn.role === "student" ? "Student" : "Teacher"}</p>{turn.text}</div>)}
              {turns.length === 0 && <p className="py-12 text-center text-sm text-slate-400">Your lesson conversation will appear here.</p>}
            </div>
            <div className="border-t border-slate-100 p-3">
              <div className="flex gap-2"><input value={message} onChange={(e) => setMessage(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") sendMessage(); }} placeholder="Ask your teacher a question…" className="h-10 min-w-0 flex-1 rounded-lg border border-slate-200 px-3 text-sm" /><button onClick={sendMessage} disabled={!message.trim()} className="inline-flex h-10 items-center gap-2 rounded-lg bg-brand-blue px-3 text-sm font-semibold text-white disabled:opacity-50"><Send className="size-4" /> Send</button></div>
            </div>
          </Card>
        </div>
      )}

      {session && session.status === "Completed" && assessment && (
        <Card className="p-5">
          <h2 className="mb-1 text-lg font-semibold text-slate-900">Lesson assessment</h2>
          <p className="mb-5 text-sm text-slate-500">Answer these five questions to check your understanding.</p>
          <div className="space-y-6">
            {assessment.questions.map((question, index) => <fieldset key={question.id} className="space-y-2">
              <legend className="font-medium text-slate-800">{index + 1}. {question.question}</legend>
              {question.options.map((option, optionIndex) => <label key={optionIndex} className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 p-3 text-sm hover:bg-slate-50"><input type="radio" name={question.id} checked={answers[question.id] === optionIndex} onChange={() => setAnswers((old) => ({ ...old, [question.id]: optionIndex }))} disabled={!!result} />{option}</label>)}
            </fieldset>)}
          </div>
          {!result ? <button onClick={submitQuiz} disabled={loading || Object.keys(answers).length !== assessment.questions.length} className="mt-6 h-10 rounded-lg bg-brand-blue px-4 text-sm font-semibold text-white disabled:opacity-50">{loading ? "Submitting…" : "Submit assessment"}</button> : <div className="mt-6 rounded-xl bg-emerald-50 p-4"><p className="font-semibold text-emerald-900">Your score: {result.score}/{result.max_score}</p><p className="mt-1 text-sm text-emerald-800">{result.feedback}</p></div>}
          <button onClick={startAnotherClass} className="mt-5 h-10 rounded-lg border border-slate-200 px-4 text-sm font-medium text-slate-700">Start another class</button>
        </Card>
      )}

      {session && session.status === "Completed" && !assessment && <Card className="p-5"><p className="font-medium">Class completed.</p><p className="mt-1 text-sm text-slate-500">An assessment will appear once the lesson materials are indexed in Qdrant.</p><button onClick={startAnotherClass} className="mt-4 h-10 rounded-lg border border-slate-200 px-4 text-sm font-medium text-slate-700">Start another class</button></Card>}
    </>
  );
}
