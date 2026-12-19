"""Eligibility for explicitly referenced, active public meeting materials."""

from ietf.doc.models import Document
from django.db.models import F


def eligible_reference_materials(queryset):
    active = Document.states.through.objects.filter(
        state__type_id=F("document__type_id"), state__slug="active"
    ).values("document_id")
    deleted = Document.states.through.objects.filter(
        state__type_id=F("document__type_id"), state__slug="deleted"
    ).values("document_id")
    return queryset.filter(type_id__in=("slides", "minutes"), pk__in=active).exclude(
        pk__in=deleted
    )


def explicitly_referenced_materials(clist, group):
    """Public group references, excluding owned documents and tracking rules."""
    if clist.pk is None or clist.group_id != group.pk or clist.person_id is not None:
        return Document.objects.none()
    return (
        eligible_reference_materials(clist.added_docs.all())
        .exclude(group=group)
        .select_related("group", "type")
        .order_by("title", "name")
    )
