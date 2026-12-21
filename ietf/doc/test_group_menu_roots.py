"""Check demo menu selection without altering any group records."""
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from ietf.doc.templatetags.wg_menu import _configured_menu_parents


def group(pk, acronym, parent_id=None):
    return SimpleNamespace(pk=pk, acronym=acronym, parent_id=parent_id)


class ConfiguredMenuRootTests(SimpleTestCase):
    @override_settings(
        DATATRACKER_DEMO_ROOTS=["communities", "cswg", "devops", "mcp", "csrg"],
        DATATRACKER_DEMO_ARCHIVES=["nom", "nomcon"],
    )
    def test_demo_roots_hide_inherited_branches_and_keep_archive_parent(self):
        groups = [group(1, "art"), group(2, "communities"), group(3, "cswg"),
                  group(4, "devops"), group(5, "gen"), group(6, "mcp"),
                  group(7, "nom"), group(8, "nomcon", 7), group(9, "ops"),
                  group(10, "csrg"), group(11, "iab"), group(12, "irtf")]
        selected = _configured_menu_parents(groups)
        self.assertEqual([g.acronym for g in selected],
                         ["communities", "cswg", "devops", "mcp", "nom", "csrg"])
        self.assertEqual(len(groups), 12)
        self.assertEqual(groups[7].parent_id, 7)

    @override_settings(DATATRACKER_DEMO_ROOTS=[], DATATRACKER_DEMO_ARCHIVES=[])
    def test_without_demo_configuration_preserve_all_parents(self):
        groups = [group(1, "gen"), group(2, "ops"), group(3, "iab")]
        self.assertIs(_configured_menu_parents(groups), groups)

    @override_settings(DATATRACKER_DEMO_ROOTS=["cswg"], DATATRACKER_DEMO_ARCHIVES=[])
    def test_missing_configured_group_does_not_expose_unrelated_groups(self):
        self.assertEqual(_configured_menu_parents([group(1, "gen")]), [])
