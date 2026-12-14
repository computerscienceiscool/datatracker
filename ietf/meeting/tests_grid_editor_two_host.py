"""Opt-in proof that the documented Grid Editor two-host path still passes.

The proof is intentionally skipped unless a staging/private-network environment
is supplied outside Git. It runs Grid Editor's documented temporary-node
acceptance target; it does not use or modify a deployed Grid Editor data root.
"""

import os
import subprocess

from django.test import SimpleTestCase


class GridEditorTwoHostProofTests(SimpleTestCase):
    def test_documented_two_host_private_network_proof(self):
        repository = os.environ.get("GRID_EDITOR_TWO_HOST_PROOF_REPOSITORY")
        remote_ssh = os.environ.get("GRID_EDITOR_TWO_HOST_PROOF_REMOTE_SSH")
        if not repository or not remote_ssh:
            self.skipTest(
                "Set GRID_EDITOR_TWO_HOST_PROOF_REPOSITORY and "
                "GRID_EDITOR_TWO_HOST_PROOF_REMOTE_SSH in the staging/Tailscale environment."
            )
        environment = os.environ.copy()
        environment["DTLS_REMOTE_SSH"] = remote_ssh
        subprocess.run(
            ["make", "dtls-two-host-acceptance-proof"],
            cwd=repository,
            env=environment,
            check=True,
        )
