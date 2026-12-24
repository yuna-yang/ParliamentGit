from django.db import migrations

CREATE = """
CREATE FUNCTION sources_snapshot_immutable() RETURNS trigger AS $$
BEGIN RAISE EXCEPTION 'sources_sourcesnapshot rows are immutable evidence'; END; $$ LANGUAGE plpgsql;
CREATE TRIGGER sources_snapshot_immutable BEFORE UPDATE OR DELETE ON sources_sourcesnapshot
FOR EACH ROW EXECUTE FUNCTION sources_snapshot_immutable();
"""
DROP = """
DROP TRIGGER IF EXISTS sources_snapshot_immutable ON sources_sourcesnapshot;
DROP FUNCTION IF EXISTS sources_snapshot_immutable();
"""


def forwards(apps, schema_editor):
    # The rule must hold outside the ORM too. SQLite (local test runs only) relies on the ORM guard.
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(CREATE)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(DROP)


class Migration(migrations.Migration):
    dependencies = [("sources", "0001_initial")]
    operations = [migrations.RunPython(forwards, backwards)]
