"""Local version information without an inherited external redirect."""
from django.conf import settings
from django.shortcuts import redirect


def release_notes(request, version=None):
    # Old version/stats bookmarks remain usable; they do not claim this local
    # installation has published a release history for the requested version.
    destination = settings.DATATRACKER_RELEASE_NOTES_URL
    return redirect(destination) if destination else redirect("releaseabout")
