"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/ui";
import { CrudTable, SelectOption } from "@/components/ui/CrudTable";
import { Tabs } from "@/components/ui/Tabs";
import { apiList, ClassRoom, School, Teacher } from "@/lib/api";

const gradeOptions: SelectOption[] = Array.from({ length: 12 }, (_, i) => ({
  value: i + 1,
  label: `Grade ${i + 1}`,
}));

export default function SchoolsPage() {
  const [schoolOpts, setSchoolOpts] = useState<SelectOption[]>([]);
  const [teacherOpts, setTeacherOpts] = useState<SelectOption[]>([]);

  useEffect(() => {
    apiList<School>("/schools/")
      .then((list) => setSchoolOpts(list.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {});
    apiList<Teacher>("/teachers/")
      .then((list) =>
        setTeacherOpts(list.map((t) => ({ value: t.id, label: `${t.name} (${t.school_name})` }))),
      )
      .catch(() => {});
  }, []);

  return (
    <>
      <PageHeader title="School & Class Management" description="Manage partner schools and their classes." />
      <Tabs
        tabs={[
          {
            label: "Schools",
            content: (
              <CrudTable<School>
                entity="School"
                endpoint="/schools/"
                columns={[
                  { key: "id", label: "ID" },
                  { key: "name", label: "School" },
                  { key: "curriculum", label: "Curriculum" },
                  { key: "city", label: "City" },
                  { key: "principal", label: "Principal" },
                  { key: "student_count", label: "Students" },
                  { key: "class_count", label: "Classes" },
                  { key: "status", label: "Status", type: "badge" },
                ]}
                fields={[
                  { key: "name", label: "School name" },
                  { key: "curriculum", label: "Curriculum", type: "select", defaultValue: "SCERT", options: [{ value: "SCERT", label: "Kerala SCERT / State Syllabus" }, { value: "CBSE", label: "CBSE" }, { value: "NCERT", label: "NCERT" }, { value: "OTHER", label: "Other" }] },
                  { key: "city", label: "City", required: false },
                  { key: "principal", label: "Principal", required: false },
                  { key: "email", label: "Email", type: "email", required: false },
                  { key: "phone", label: "Phone", required: false },
                  { key: "status", label: "Status", type: "select", defaultValue: "Active", options: ["Active", "Inactive"] },
                ]}
              />
            ),
          },
          {
            label: "Classes",
            content: (
              <CrudTable<ClassRoom>
                entity="Class"
                endpoint="/classes/"
                columns={[
                  { key: "id", label: "ID" },
                  { key: "name", label: "Class" },
                  { key: "school_name", label: "School" },
                  { key: "grade", label: "Grade" },
                  { key: "class_teacher_name", label: "Class Teacher" },
                  { key: "student_count", label: "Students" },
                ]}
                fields={[
                  { key: "name", label: "Class name (e.g. 8-A)" },
                  { key: "school", label: "School", type: "select", valueType: "number", options: schoolOpts },
                  { key: "grade", label: "Grade", type: "select", valueType: "number", defaultValue: 8, options: gradeOptions },
                  {
                    key: "class_teacher",
                    label: "Class teacher",
                    type: "select",
                    valueType: "number",
                    allowEmpty: true,
                    emptyLabel: "— Unassigned —",
                    options: teacherOpts,
                  },
                ]}
              />
            ),
          },
        ]}
      />
    </>
  );
}
