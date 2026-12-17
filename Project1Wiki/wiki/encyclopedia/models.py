from django.db import models


class Entry(models.Model):
    title = models.CharField(max_length=255, unique=True)
    content = models.TextField()
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name_plural = "entries"

    def __str__(self):
        return self.title
