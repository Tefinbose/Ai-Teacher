"use client";

import { useEffect, useState } from "react";
import { PageHeader } from "@/components/ui";
import { CrudTable, SelectOption } from "@/components/ui/CrudTable";
import { apiList, School, Subject, Teacher } from "@/lib/api";

export default function TeachersPage() {
  const [schoolOpts, setSchoolOpts] = useState<SelectOption[]>([]);
  const [subjectOpts, setSubjectOpts] = useState<SelectOption[]>([]);

  useEffect(() => {
    apiList<School>("/schools/")
      .then((list) => setSchoolOpts(list.map((s) => ({ value: s.id, label: s.name }))))
      .catch(() => {});
    apiList<Subject>("/subjects/")
      .then((list) =>
        setSubjectOpts(list.map((sub) => ({ value: sub.id, label: `${sub.name} (Grade ${sub.grade})` }))),
      )
      .catch(() => {});
  }, []);

  return (
    <>
      <PageHeader title="Teacher Management" description="Manage teachers, their subjects and assigned classes." />
      <CrudTable<Teacher>
        entity="Teacher"
        endpoint="/teachers/"
        columns={[
          { key: "id", label: "ID" },
          { key: "name", label: "Name" },
          { key: "email", label: "Email" },
          { key: "subject_name", label: "Subject" },
          { key: "school_name", label: "School" },
          { key: "class_count", label: "Classes" },
          { key: "status", label: "Status", type: "badge" },
        ]}
        fields={[
          { key: "name", label: "Full name" },
          { key: "email", label: "Email", type: "email" },
          { key: "phone", label: "Phone", required: false },
          { key: "school", label: "School", type: "select", valueType: "number", options: schoolOpts },
          {
            key: "subject",
            label: "Subject",
            type: "select",
            valueType: "number",
            allowEmpty: true,
            emptyLabel: "— None —",
            options: subjectOpts,
          },
          { key: "status", label: "Status", type: "select", defaultValue: "Active", options: ["Active", "Inactive"] },
        ]}
      />
    </>
  );
}
