import os

from cloudinary_storage.storage import (
    MediaCloudinaryStorage,
    RawMediaCloudinaryStorage,
    VideoMediaCloudinaryStorage,
)
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

IMAGE_EXTENSIONS = frozenset(
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".gif",
        ".webp",
        ".bmp",
        ".svg",
        ".ico",
        ".tiff",
        ".tif",
        ".avif",
        ".heic",
        ".heif",
    }
)

VIDEO_AUDIO_EXTENSIONS = frozenset(
    {
        ".mp4",
        ".m4v",
        ".mov",
        ".avi",
        ".mkv",
        ".webm",
        ".ogv",
        ".flv",
        ".wmv",
        ".3gp",
        ".mp3",
        ".wav",
        ".ogg",
        ".oga",
        ".aac",
        ".flac",
        ".m4a",
        ".opus",
        ".wma",
    }
)


@deconstructible
class AutoResourceCloudinaryStorage(Storage):
    """
    Delegates Cloudinary storage operations by file resource type so IMAGE,
    VIDEO/AUDIO, and OTHER (raw/PDF/ZIP) attachments all upload and resolve cleanly.
    """

    def __init__(self):
        self._image_storage = None
        self._video_storage = None
        self._raw_storage = None

    @property
    def image_storage(self):
        if self._image_storage is None:
            self._image_storage = MediaCloudinaryStorage()
        return self._image_storage

    @property
    def video_storage(self):
        if self._video_storage is None:
            self._video_storage = VideoMediaCloudinaryStorage()
        return self._video_storage

    @property
    def raw_storage(self):
        if self._raw_storage is None:
            self._raw_storage = RawMediaCloudinaryStorage()
        return self._raw_storage

    def _get_storage(self, name, content=None):
        ext = os.path.splitext(name or "")[1].lower()
        if ext in IMAGE_EXTENSIONS:
            return self.image_storage
        if ext in VIDEO_AUDIO_EXTENSIONS:
            return self.video_storage
        if not ext and content is not None:
            content_type = (getattr(content, "content_type", "") or "").lower()
            if content_type.startswith("image/"):
                return self.image_storage
            if content_type.startswith("video/") or content_type.startswith("audio/"):
                return self.video_storage
        return self.raw_storage

    def _open(self, name, mode="rb"):
        return self._get_storage(name)._open(name, mode=mode)

    def _save(self, name, content):
        return self._get_storage(name, content=content)._save(name, content)

    def save(self, name, content, max_length=None):
        return self._get_storage(name, content=content).save(
            name, content, max_length=max_length
        )

    def delete(self, name):
        return self._get_storage(name).delete(name)

    def exists(self, name):
        return self._get_storage(name).exists(name)

    def size(self, name):
        return self._get_storage(name).size(name)

    def url(self, name):
        return self._get_storage(name).url(name)

    def get_available_name(self, name, max_length=None):
        return self._get_storage(name).get_available_name(
            name, max_length=max_length
        )

    def get_valid_name(self, name):
        return self._get_storage(name).get_valid_name(name)

    def listdir(self, path):
        return self.image_storage.listdir(path)
