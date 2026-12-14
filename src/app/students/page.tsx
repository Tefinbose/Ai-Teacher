"use client";

import { PageHeader } from "@/components/ui";
import { CrudTable, SelectOption } from "@/components/ui/CrudTable";
import { Student } from "@/lib/api";

const gradeOptions: SelectOption[] = Array.from({ length: 12 }, (_, i) => ({
  value: i + 1,
  label: `Class ${i + 1}`,
}));

export default function StudentsPage() {
  return (
    <>
      <PageHeader
        title="Students"
        description="Manage individual SCERT student profiles (Classes 1–12)."
      />
      <CrudTable<Student>
        entity="Student"
        endpoint="/students/"
        columns={[
          { key: "id", label: "ID" },
          { key: "name", label: "Name" },
          { key: "email", label: "Email" },
          { key: "grade", label: "Class" },
          { key: "progress", label: "Progress", type: "progress" },
          { key: "status", label: "Status", type: "badge" },
        ]}
        fields={[
          { key: "name", label: "Full name" },
          { key: "email", label: "Email", type: "email" },
          { key: "grade", label: "Class", type: "select", valueType: "number", defaultValue: 8, options: gradeOptions },
          { key: "progress", label: "Progress (%)", type: "number", defaultValue: 0 },
          { key: "status", label: "Status", type: "select", defaultValue: "Active", options: ["Active", "Inactive"] },
        ]}
      />
    </>
  );
}
