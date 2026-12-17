from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework import status
from rest_framework.test import APIClient

from .models import Attachment, AttachmentType, Content, Doc, Resource, User
from .serializers import ContentSerializer, ContentTreeSerializer, ResourceSerializer
from .storage import AutoResourceCloudinaryStorage


class FuseDocsRefactorTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="author1", email="author1@example.com", password="password123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.doc = Doc.objects.create(name="Test Doc", author=self.user)
        self.root = Content.objects.create(
            name="Test Doc", document=self.doc, author=self.user, level=0
        )
        self.doc.root_content_node = self.root
        self.doc.save()

    def test_content_html_content_aggregation_and_backwards_compat_patch(self):
        chapter = Content.objects.create(
            name="Chapter 1",
            parent=self.root,
            document=self.doc,
            author=self.user,
            level=1,
            order=0,
        )
        child = Content.objects.create(
            name="Section 1.1",
            parent=chapter,
            document=self.doc,
            author=self.user,
            level=2,
            order=0,
            html_content="<p>Child body</p>",
        )

        html_file = SimpleUploadedFile(
            "chapter.html", b"<h1>Chapter Title</h1>", content_type="text/html"
        )
        response = self.client.patch(
            f"/api/content/{chapter.id}",
            {"file": html_file},
            format="multipart",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        chapter.refresh_from_db()
        self.assertFalse(bool(chapter.file))
        self.assertEqual(chapter.html_content, "<h1>Chapter Title</h1>")

        file_resp = self.client.get(
            f"/api/content/{chapter.id}/file?include_children=true"
        )
        self.assertEqual(file_resp.status_code, status.HTTP_200_OK)
        self.assertIn("<h1>Chapter Title</h1>", file_resp.data["content"])
        self.assertIn("<p>Child body</p>", file_resp.data["content"])

        tree_data = ContentTreeSerializer(self.root).data
        self.assertIsNone(tree_data["file"])
        self.assertEqual(child.get_aggregated_content(False), "<p>Child body</p>\n")

    def test_content_serializer_create_with_file_does_not_write_file_field(self):
        html_file = SimpleUploadedFile(
            "node.html", b"<p>Created via file</p>", content_type="text/html"
        )
        serializer = ContentSerializer(
            data={
                "name": "Uploaded Node",
                "document": str(self.doc.id),
                "parent": str(self.root.id),
                "level": 1,
                "order": 1,
                "file": html_file,
            }
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        node = serializer.save(author=self.user)
        self.assertFalse(bool(node.file))
        self.assertEqual(node.html_content, "<p>Created via file</p>")

    def test_delete_never_accesses_file_path(self):
        node = Content.objects.create(
            name="Legacy Node",
            document=self.doc,
            author=self.user,
            parent=self.root,
            level=1,
            html_content="<p>hi</p>",
        )
        node.file = "content_files/nonexistent.html"
        node.save()

        with patch.object(
            type(node.file), "path", new_callable=lambda: property(lambda s: (_ for _ in ()).throw(NotImplementedError))
        ):
            node.delete()
        self.assertFalse(Content.objects.filter(pk=node.pk).exists())

        node2 = Content.objects.create(
            name="Node 2",
            document=self.doc,
            author=self.user,
            parent=self.root,
            level=1,
        )
        att = Attachment.objects.create(
            content=node2,
            name="doc.pdf",
            file="attachments/test/doc.pdf",
            type=AttachmentType.OTHER,
        )
        with patch.object(
            type(att.file), "path", new_callable=lambda: property(lambda s: (_ for _ in ()).throw(NotImplementedError))
        ):
            att.delete()
        self.assertFalse(Attachment.objects.filter(pk=att.pk).exists())

    def test_seed_resources_idempotent_and_resource_serializer_static_url(self):
        call_command("seed_resources")
        call_command("seed_resources")

        self.assertEqual(Resource.objects.count(), 27)
        self.assertFalse(Resource.objects.get(name="main.js").is_active)
        self.assertFalse(Resource.objects.get(name="replace-me-with-path.js").is_active)
        self.assertEqual(Resource.objects.get(name="head.load.min.js").order, 1)

        resp = self.client.get("/api/resources")
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp.data), 25)
        for item in resp.data:
            self.assertIn(f"/static/authoring_tool/resources/{item['name']}", item["file_url"])

        serializer = ResourceSerializer(Resource.objects.get(name="style.css"))
        self.assertTrue(
            serializer.data["file_url"].endswith("/static/authoring_tool/resources/style.css")
        )

    def test_batch_patch_content_node(self):
        child = Content.objects.create(
            name="Batch Child",
            parent=self.root,
            document=self.doc,
            author=self.user,
            level=1,
            order=0,
        )
        boundary = "batch_test123"
        changeset_boundary = "changeset_cs123"
        body = (
            f"--{boundary}\r\n"
            f"Content-Type: multipart/mixed; boundary={changeset_boundary}\r\n\r\n"
            f"--{changeset_boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 1\r\n\r\n"
            f"PATCH /api/content/{child.id} HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            '{"order": 3}\r\n'
            f"--{changeset_boundary}--\r\n"
            f"--{boundary}--\r\n"
        )
        resp = self.client.post(
            "/api/$batch",
            data=body.encode("utf-8"),
            content_type=f"multipart/mixed; boundary={boundary}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp_text = resp.content.decode("utf-8")
        self.assertIn("boundary=changesetresponse_", resp_text)
        self.assertIn("Content-ID: 1", resp_text)
        child.refresh_from_db()
        self.assertEqual(child.order, 3)

    def test_batch_changeset_cascade_delete_and_rollback(self):
        parent = Content.objects.create(
            name="Parent",
            parent=self.root,
            document=self.doc,
            author=self.user,
            level=1,
            order=0,
        )
        child = Content.objects.create(
            name="Child",
            parent=parent,
            document=self.doc,
            author=self.user,
            level=2,
            order=1,
        )
        boundary = "batch_del123"
        changeset_boundary = "changeset_del123"
        body = (
            f"--{boundary}\r\n"
            f"Content-Type: multipart/mixed; boundary={changeset_boundary}\r\n\r\n"
            f"--{changeset_boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 1\r\n\r\n"
            f"DELETE /api/content/{parent.id} HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            "{}\r\n"
            f"--{changeset_boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 2\r\n\r\n"
            f"DELETE /api/content/{child.id} HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            "{}\r\n"
            f"--{changeset_boundary}--\r\n"
            f"--{boundary}--\r\n"
        )
        resp = self.client.post(
            "/api/$batch",
            data=body.encode("utf-8"),
            content_type=f"multipart/mixed; boundary={boundary}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        resp_text = resp.content.decode("utf-8")
        self.assertIn("boundary=changesetresponse_", resp_text)
        self.assertNotIn("Changeset failed", resp_text)
        self.assertFalse(Content.objects.filter(id=parent.id).exists())
        self.assertFalse(Content.objects.filter(id=child.id).exists())

        # Transactional rollback when second sub-request in changeset fails (404)
        keep_node = Content.objects.create(
            name="Keep",
            parent=self.root,
            document=self.doc,
            author=self.user,
            level=1,
            order=0,
        )
        rollback_body = (
            f"--{boundary}\r\n"
            f"Content-Type: multipart/mixed; boundary={changeset_boundary}\r\n\r\n"
            f"--{changeset_boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 1\r\n\r\n"
            f"PATCH /api/content/{keep_node.id} HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            '{"order": 99}\r\n'
            f"--{changeset_boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 2\r\n\r\n"
            "PATCH /api/does-not-exist HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            "{}\r\n"
            f"--{changeset_boundary}--\r\n"
            f"--{boundary}--\r\n"
        )
        rb_resp = self.client.post(
            "/api/$batch",
            data=rollback_body.encode("utf-8"),
            content_type=f"multipart/mixed; boundary={boundary}",
        )
        self.assertEqual(rb_resp.status_code, status.HTTP_200_OK)
        self.assertIn("Changeset failed", rb_resp.content.decode("utf-8"))
        keep_node.refresh_from_db()
        self.assertEqual(keep_node.order, 0)

    def test_batch_standalone_resolver_404(self):
        boundary = "batch_404"
        body = (
            f"--{boundary}\r\n"
            "Content-Type: application/http\r\n"
            "Content-Transfer-Encoding: binary\r\n"
            "Content-ID: 1\r\n\r\n"
            "GET /api/nonexistent-endpoint HTTP/1.1\r\n"
            "Content-Type: application/json; charset=utf-8\r\n\r\n"
            f"--{boundary}--\r\n"
        )
        resp = self.client.post(
            "/api/$batch",
            data=body.encode("utf-8"),
            content_type=f"multipart/mixed; boundary={boundary}",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        self.assertIn("HTTP/1.1 404 Not Found", resp.content.decode("utf-8"))

    def test_content_serializer_empty_file_and_invalid_utf8(self):
        node = Content.objects.create(
            name="Empty Target",
            parent=self.root,
            document=self.doc,
            author=self.user,
            level=1,
            html_content="<p>old</p>",
        )
        empty_file = SimpleUploadedFile(
            "empty.html", b"", content_type="text/html"
        )
        resp = self.client.patch(
            f"/api/content/{node.id}",
            {"file": empty_file},
            format="multipart",
        )
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        node.refresh_from_db()
        self.assertEqual(node.html_content, "")

        bad_utf8 = SimpleUploadedFile(
            "bad.html", b"\xff\xfe\xfd", content_type="text/html"
        )
        bad_resp = self.client.patch(
            f"/api/content/{node.id}",
            {"file": bad_utf8},
            format="multipart",
        )
        self.assertEqual(bad_resp.status_code, status.HTTP_400_BAD_REQUEST)

    @override_settings(
        CLOUDINARY_STORAGE={"CLOUD_NAME": "demo", "API_KEY": "k", "API_SECRET": "s"}
    )
    def test_auto_resource_cloudinary_storage_routing(self):
        storage = AutoResourceCloudinaryStorage()
        storage._image_storage = MagicMock()
        storage._video_storage = MagicMock()
        storage._raw_storage = MagicMock()

        self.assertIs(storage._get_storage("attachments/1/pic.png"), storage._image_storage)
        self.assertIs(storage._get_storage("attachments/1/clip.mp4"), storage._video_storage)
        self.assertIs(storage._get_storage("attachments/1/audio.mp3"), storage._video_storage)
        self.assertIs(storage._get_storage("attachments/1/manual.pdf"), storage._raw_storage)
        self.assertIs(storage._get_storage("attachments/1/archive.zip"), storage._raw_storage)
