import type { Metadata } from "next";
import { ClassNotesView } from "./ClassNotesView";

export const metadata: Metadata = { title: "Class Notes · AI Teacher Admin" };

export default async function ClassNotesPage({
  params,
}: {
  params: Promise<{ subjectId: string }>;
}) {
  const { subjectId } = await params;
  return <ClassNotesView subjectId={subjectId} />;
}
