"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/ui";
import { CrudTable, SelectOption } from "@/components/ui/CrudTable";
import { apiList, ClassRoom, School, Student } from "@/lib/api";

const gradeOptions: SelectOption[] = Array.from({ length: 12 }, (_, i) => ({
  value: i + 1,
  label: `Grade ${i + 1}`,
}));

export default function StudentsPage() {
  const [schoolOpts, setSchoolOpts] = useState<SelectOption[]>([]);
  const [classOpts, setClassOpts] = useState<SelectOption[]>([]);

  useEffect(() => {
    apiList<School>("/schools/")
      .then((list) => setSchoolOpts(list.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {});
    apiList<ClassRoom>("/classes/")
      .then((list) =>
        setClassOpts(list.map((c) => ({ value: c.id, label: `${c.name} (${c.school_name})` }))),
      )
      .catch(() => {});
  }, []);

  return (
    <>
      <PageHeader title="Student Management" description="Search, add and edit students across all schools." />
      <CrudTable<Student>
        entity="Student"
        endpoint="/students/"
        columns={[
          { key: "id", label: "ID" },
          { key: "name", label: "Name" },
          { key: "email", label: "Email" },
          { key: "school_name", label: "School" },
          { key: "grade", label: "Grade" },
          { key: "classroom_name", label: "Class" },
          { key: "progress", label: "Progress", type: "progress" },
          { key: "status", label: "Status", type: "badge" },
        ]}
        fields={[
          { key: "name", label: "Full name" },
          { key: "email", label: "Email", type: "email" },
          { key: "school", label: "School", type: "select", valueType: "number", options: schoolOpts },
          {
            key: "classroom",
            label: "Class",
            type: "select",
            valueType: "number",
            allowEmpty: true,
            emptyLabel: "— Unassigned —",
            options: classOpts,
          },
          { key: "grade", label: "Grade", type: "select", valueType: "number", defaultValue: 8, options: gradeOptions },
          { key: "progress", label: "Progress (%)", type: "number", defaultValue: 0 },
          { key: "status", label: "Status", type: "select", defaultValue: "Active", options: ["Active", "Inactive"] },
        ]}
      />
    </>
  );
}
