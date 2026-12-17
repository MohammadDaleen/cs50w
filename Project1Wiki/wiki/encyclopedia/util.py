from .models import Entry


def list_entries():
    """
    Returns a list of all names of encyclopedia entries.
    """
    return list(Entry.objects.order_by("title").values_list("title", flat=True))


def save_entry(title, content):
    """
    Saves an encyclopedia entry, given its title and Markdown
    content. If an existing entry with the same title already exists,
    it is replaced.
    """
    existing = Entry.objects.filter(title=title).first()
    if existing is None:
        existing = Entry.objects.filter(title__iexact=title).first()
    canonical_title = existing.title if existing is not None else title
    Entry.objects.update_or_create(
        title=canonical_title,
        defaults={"content": content},
    )


def get_entry(title):
    """
    Retrieves an encyclopedia entry by its title. If no such
    entry exists, the function returns None.
    """
    if not title:
        return None
    entry = Entry.objects.filter(title=title).first()
    if entry is None:
        entry = Entry.objects.filter(title__iexact=title).first()
    return entry.content if entry is not None else None
