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


# Experimental recipient scope, shared by navigation, curation and search.
MATERIAL_REFERENCE_GROUP_TYPES = ("area", "team", "wg")


def supports_material_references(group):
    return group.type_id in MATERIAL_REFERENCE_GROUP_TYPES


def can_manage_material_references(user, group):
    """Curate references only; does not grant draft or publication authority."""
    from ietf.group.models import Role
    from ietf.ietfauth.utils import has_role

    if not user or not user.is_authenticated or not supports_material_references(group):
        return False
    if has_role(user, "Secretariat"):
        return True
    roles = {
        "area": ("ad",),
        "team": ("chair", "delegate"),
        "wg": group.features.groupman_roles,
    }[group.type_id]
    return Role.objects.filter(group=group, person__user=user, name_id__in=roles).exists()
