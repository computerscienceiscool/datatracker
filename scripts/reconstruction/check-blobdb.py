"""Write or read one fictional bucket object in the disposable BlobDB."""

import hashlib
import json
import os

from django.conf import settings
from django.db import connections
from django.test import override_settings

from ietf.blobdb.models import Blob
from ietf.doc.storage_utils import retrieve_bytes, store_bytes


assert settings.DATATRACKER_DISPOSABLE_RECONSTRUCTION
assert settings.BLOBDB_DATABASE == "blobdb"
assert not settings.BLOBDB_REPLICATION["ENABLED"]
assert settings.ENABLE_BLOBSTORAGE
assert Blob._meta.db_table in connections["blobdb"].introspection.table_names()
phase = os.environ["DT_BLOB_PROOF_PHASE"]
name = "zz-recon-fictional-storage-check.md"
payload = b"Fictional isolated BlobDB storage.\n"
if phase == "write":
    with override_settings(SERVER_MODE="development"):
        store_bytes("minutes", name, payload, content_type="text/markdown")
elif phase != "restart":
    raise ValueError(f"Unsupported BlobDB check phase {phase}")
blob = Blob.objects.get(bucket="minutes", name=name)
assert blob._state.db == "blobdb"
assert blob.content_type == "text/markdown"
assert retrieve_bytes("minutes", name) == payload
assert blob.checksum == hashlib.sha384(payload).hexdigest()
print(json.dumps({"database": blob._state.db, "bytes": len(payload), "checksum": blob.checksum}))
