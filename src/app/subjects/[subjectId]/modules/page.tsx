import { Suspense } from "react";
import type { Metadata } from "next";
import { SubjectModulesView } from "./SubjectModulesView";

export const metadata: Metadata = { title: "Class Modules · AI Teacher Admin" };

export default function SubjectModulesPage({
  params,
}: {
  params: Promise<{ subjectId: string }>;
}) {
  return (
    <Suspense fallback={<p className="text-sm text-slate-500">Loading modules...</p>}>
      <SubjectModulesContent params={params} />
    </Suspense>
  );
}

async function SubjectModulesContent({ params }: { params: Promise<{ subjectId: string }> }) {
  const { subjectId } = await params;
  return <SubjectModulesView subjectId={subjectId} />;
}
