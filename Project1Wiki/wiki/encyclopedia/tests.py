from django.test import TestCase
from django.urls import reverse

from . import util
from .models import Entry


class WikiEntryTests(TestCase):
    def test_seeded_entries_present(self):
        titles = util.list_entries()
        self.assertEqual(titles, ["CSS", "David", "Django", "Git", "HTML", "Python"])
        self.assertEqual(Entry.objects.count(), 6)

    def test_get_entry_exact_and_case_insensitive(self):
        self.assertIsNotNone(util.get_entry("Python"))
        self.assertIsNotNone(util.get_entry("python"))
        self.assertIsNone(util.get_entry("DoesNotExist"))

    def test_save_entry_create_and_update_without_filesystem(self):
        util.save_entry("TypeScript", "# TypeScript\n\nTyped JS.")
        self.assertIn("TypeScript", util.list_entries())
        self.assertEqual(util.get_entry("typescript"), "# TypeScript\n\nTyped JS.")

        util.save_entry("typescript", "# TypeScript\n\nUpdated.")
        self.assertEqual(Entry.objects.filter(title__iexact="typescript").count(), 1)
        self.assertEqual(util.get_entry("TypeScript"), "# TypeScript\n\nUpdated.")

    def test_views_and_invalid_form_paths(self):
        resp = self.client.get(reverse("wiki:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Django")

        resp_invalid_new = self.client.post(reverse("wiki:newPage"), {"title": "", "MDContent": ""})
        self.assertEqual(resp_invalid_new.status_code, 200)

        resp_invalid_edit = self.client.post(
            reverse("wiki:saveEditedPage"), {"title": "Django", "MDContent": ""}
        )
        self.assertEqual(resp_invalid_edit.status_code, 200)
        self.assertContains(resp_invalid_edit, 'Edit "Django"')

    def test_random_page_when_empty(self):
        Entry.objects.all().delete()
        resp = self.client.get(reverse("wiki:randomPage"))
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, reverse("wiki:index"))
