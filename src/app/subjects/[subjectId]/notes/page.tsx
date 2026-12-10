import { Suspense } from "react";
import type { Metadata } from "next";
import { ClassNotesView } from "./ClassNotesView";

export const metadata: Metadata = { title: "Class Notes · AI Teacher Admin" };

export default function ClassNotesPage({
  params,
}: {
  params: Promise<{ subjectId: string }>;
}) {
  return (
    <Suspense fallback={<p className="text-sm text-slate-500">Loading class notes...</p>}>
      <ClassNotesContent params={params} />
    </Suspense>
  );
}

async function ClassNotesContent({ params }: { params: Promise<{ subjectId: string }> }) {
  const { subjectId } = await params;
  return <ClassNotesView subjectId={subjectId} />;
}
