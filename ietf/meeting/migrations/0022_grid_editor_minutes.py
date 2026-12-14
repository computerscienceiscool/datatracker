# Generated manually for the Datatracker-owned Grid Editor minutes mapping.

from django.db import migrations, models
import django.db.models.deletion
import ietf.utils.models


class Migration(migrations.Migration):

    dependencies = [
        ("doc", "0038_rpcactionholderopenentry"),
        ("person", "0007_remove_personal_api_keys"),
        ("meeting", "0021_correct_ietf_meeting_dates"),
    ]

    operations = [
        migrations.CreateModel(
            name="GridEditorMinutesImport",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("request_key", models.CharField(max_length=255, unique=True)),
                ("state", models.CharField(choices=[("pending", "Pending"), ("complete", "Complete"), ("failed", "Failed")], default="pending", max_length=16)),
                ("attempt_count", models.PositiveIntegerField(default=0)),
                ("last_error", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="grid_editor_minutes_imports", to="person.person")),
                ("meeting_minutes", models.OneToOneField(db_column="meeting_minutes_id", on_delete=django.db.models.deletion.CASCADE, related_name="grid_editor_import", to="doc.document")),
            ],
        ),
        migrations.CreateModel(
            name="GridEditorMinutesMapping",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("grid_editor_document_id", models.CharField(max_length=255, unique=True)),
                ("grid_editor_url", models.URLField(max_length=1000)),
                ("import_request_key", models.CharField(max_length=255, unique=True)),
                ("current_review_snapshot_id", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="grid_editor_minutes_mappings", to="person.person")),
                ("reviewed_by", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="grid_editor_minutes_reviews", to="person.person")),
                ("reviewed_at", models.DateTimeField(blank=True, null=True)),
                ("meeting_minutes", models.OneToOneField(db_column="meeting_minutes_id", on_delete=django.db.models.deletion.CASCADE, related_name="grid_editor_mapping", to="doc.document")),
            ],
        ),
        migrations.CreateModel(
            name="GridEditorReviewSnapshot",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("grid_editor_snapshot_id", models.CharField(max_length=255, unique=True)),
                ("label", models.CharField(blank=True, max_length=255)),
                ("grid_editor_url", models.URLField(blank=True, max_length=1000)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("created_by", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="grid_editor_review_snapshots", to="person.person")),
                ("mapping", ietf.utils.models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="review_snapshots", to="meeting.grideditorminutesmapping")),
            ],
            options={"ordering": ("-created_at", "-id")},
        ),
        migrations.CreateModel(
            name="GridEditorLifecycleAudit",
            fields=[
                ("id", models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("action", models.CharField(max_length=32)),
                ("http_status", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("capability_expires_at", models.DateTimeField(blank=True, null=True)),
                ("failure_category", models.CharField(blank=True, max_length=64)),
                ("grid_editor_document_id", models.CharField(blank=True, max_length=255)),
                ("grid_editor_snapshot_id", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("actor", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="grid_editor_lifecycle_audits", to="person.person")),
                ("mapping", ietf.utils.models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="lifecycle_audits", to="meeting.grideditorminutesmapping")),
                ("meeting_minutes", ietf.utils.models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="grid_editor_lifecycle_audits", to="doc.document")),
            ],
            options={"ordering": ("-created_at", "-id")},
        ),
    ]
