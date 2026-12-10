import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from knowledge.models import Document

from .models import Lesson, Subject

TEMP_MEDIA = tempfile.mkdtemp()


def build_simple_pdf(lines: list[str]) -> bytes:
    """Create a minimal valid 1-page PDF containing `lines` of text readable by pypdf."""
    escaped = [ln.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") for ln in lines]
    ops = ["BT", "/F1 12 Tf", "50 750 Td", "16 TL"]
    for idx, ln in enumerate(escaped):
        ops.append(f"({ln}) Tj" if idx == 0 else f"T* ({ln}) Tj")
    ops.append("ET")
    stream_bytes = "\n".join(ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n",
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        f"5 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
        + stream_bytes
        + b"\nendstream\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return bytes(out)


@override_settings(MEDIA_ROOT=TEMP_MEDIA)
class SubjectLessonAPITests(APITestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)
    def setUp(self):
        self.subject = Subject.objects.create(name="Mathematics", code="MATH8", grade=8)

    def test_subject_gets_qdrant_collection(self):
        self.assertEqual(self.subject.qdrant_collection, "curriculum_mathematics")

    def test_create_lesson(self):
        res = self.client.post(
            "/api/lessons/", {"subject": self.subject.id, "title": "Linear Equations", "duration_minutes": 35}
        )
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["subject_name"], "Mathematics")
        self.assertEqual(res.data["grade"], 8)

    def test_csv_import_creates_and_updates(self):
        csv_v1 = (
            "title,order,duration_minutes,status,description\n"
            "Linear Equations,1,35,Published,Solve for x\n"
            "Quadratic Equations,2,40,Draft,\n"
            ",3,20,Draft,missing title\n"
            "Bad Status,4,20,Maybe,\n"
        )
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("lessons.csv", csv_v1.encode(), content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["created"], 2)
        self.assertEqual(len(res.data["errors"]), 2)

        csv_v2 = "title,duration_minutes,status\nLinear Equations,50,Published\n"
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("lessons.csv", csv_v2.encode(), content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.data["updated"], 1)
        self.assertEqual(Lesson.objects.get(title="Linear Equations").duration_minutes, 50)

    def test_csv_without_title_column_rejected(self):
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("x.csv", b"name\nfoo\n", content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)

    def test_import_subjects_and_lessons_in_one_csv(self):
        csv_data = (
            "subject_code,subject_name,grade,lesson_title,lesson_order,duration_minutes,lesson_status\n"
            "SCI8,Science,Grade 8,Photosynthesis,1,30,Published\n"
            "SCI8,,,Cells,2,35,Draft\n"
            "MATH8,,,Fractions,,25,Published\n"   # existing subject, no name needed
            "ENG9,English,9,,,,\n"                # subject only
            "HIS7,History,,Mughals,1,20,Draft\n"  # missing grade -> error
            ",Nothing,8,X,1,10,Draft\n"           # missing code -> error
        )
        res = self.client.post(
            "/api/subjects/import/",
            {"file": SimpleUploadedFile("curriculum.csv", csv_data.encode(), content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["subjects_created"], 2)  # SCI8, ENG9
        self.assertEqual(res.data["subjects_updated"], 1)  # MATH8
        self.assertEqual(res.data["lessons_created"], 3)
        self.assertEqual(len(res.data["errors"]), 2)
        sci = Subject.objects.get(code="SCI8")
        self.assertEqual(sci.grade, 8)
        self.assertEqual(sci.qdrant_collection, "curriculum_science")
        self.assertEqual(list(sci.lessons.values_list("title", flat=True)), ["Photosynthesis", "Cells"])

    def test_import_subjects_requires_subject_code_column(self):
        res = self.client.post(
            "/api/subjects/import/",
            {"file": SimpleUploadedFile("x.csv", b"name,grade\nMaths,8\n", content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)

    def test_import_subjects_handles_long_codes_negative_numbers_and_utf16(self):
        csv_utf16 = (
            "subject_code,subject_name,grade,lesson_title,lesson_order,duration_minutes,lesson_status\n"
            "ENVIRONMENTAL_SCIENCE_10,Environmental Science,10,Ecosystems,1,30,Published\n"
            "ENV10,Environmental Science,10,Bad Duration,1,-5,Published\n"
            "ENV10,,,Ecosystems,1,30,Published\n"
        ).encode("utf-16")
        res = self.client.post(
            "/api/subjects/import/",
            {"file": SimpleUploadedFile("env.csv", csv_utf16, content_type="text/csv")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["subjects_created"], 1)
        self.assertEqual(res.data["lessons_created"], 1)
        self.assertEqual(len(res.data["errors"]), 2)

    def test_import_curriculum_from_pdf_creates_subject_lessons_and_document(self):
        pdf_bytes = build_simple_pdf(
            [
                "Environmental Science - Grade 8",
                "Lesson 1: Ecosystems and Food Chains",
                "Producers, consumers, and decomposers transfer energy across ecosystems.",
                "Lesson 2: Water Cycle and Conservation",
                "Evaporation, condensation, precipitation, and rainwater harvesting.",
                "Lesson 3: Renewable Energy Sources",
                "Solar, wind, and hydroelectric power reduce carbon emissions.",
            ]
        )
        res = self.client.post(
            "/api/subjects/import/",
            {"file": SimpleUploadedFile("environmental_science.pdf", pdf_bytes, content_type="application/pdf")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["subjects_created"], 1)
        self.assertEqual(res.data["lessons_created"], 3)
        self.assertEqual(res.data["documents_stored"], 1)
        self.assertEqual(
            res.data["lessons"],
            [
                "Ecosystems and Food Chains",
                "Water Cycle and Conservation",
                "Renewable Energy Sources",
            ],
        )
        doc = Document.objects.filter(subject_id=res.data["subject"]["id"]).first()
        self.assertIsNotNone(doc)
        self.assertEqual(doc.status, "Ready")

    def test_import_lessons_from_pdf_into_existing_subject(self):
        pdf_bytes = build_simple_pdf(
            [
                "Grade 8 Mathematics Syllabus",
                "Chapter 1: Linear Equations",
                "Solving equations in one variable.",
                "Chapter 2: Algebraic Identities",
                "Standard binomial products and factorisation.",
            ]
        )
        res = self.client.post(
            f"/api/subjects/{self.subject.id}/import-lessons/",
            {"file": SimpleUploadedFile("math_chapters.pdf", pdf_bytes, content_type="application/pdf")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["created"], 2)
        self.assertEqual(res.data["documents_stored"], 1)

    def test_corrupted_pdf_returns_400_instead_of_500(self):
        res = self.client.post(
            "/api/subjects/import/",
            {"file": SimpleUploadedFile("broken.pdf", b"not-a-valid-pdf", content_type="application/pdf")},
            format="multipart",
        )
        self.assertEqual(res.status_code, 400)

