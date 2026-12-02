import type { Metadata } from "next";
import { SubjectModulesView } from "./SubjectModulesView";

export const metadata: Metadata = { title: "Class Modules · AI Teacher Admin" };

export default async function SubjectModulesPage({
  params,
}: {
  params: Promise<{ subjectId: string }>;
}) {
  const { subjectId } = await params;
  return <SubjectModulesView subjectId={subjectId} />;
}
