import django.contrib.postgres.search
import django.db.models.deletion
from django.db import migrations, models

# The table is created empty, so the index is built on nothing and the migration takes no time on any database.
# The rows are added afterwards, a document at a time, by `manage.py build_search_index`. The block table itself
# (about 1.2 million rows) is not touched.
CREATE = "CREATE INDEX legislation_blocksearch_vector_gin ON legislation_blocksearch USING gin (vector)"
DROP = "DROP INDEX IF EXISTS legislation_blocksearch_vector_gin"


def forwards(apps, schema_editor):
    # SQLite (local runs) has neither the vector type nor this kind of index; its search reads the stored text directly.
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(CREATE)


def backwards(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute(DROP)


class Migration(migrations.Migration):

    dependencies = [
        ('legislation', '0006_change_summary'),
    ]

    operations = [
        migrations.CreateModel(
            name='BlockSearch',
            fields=[
                ('block', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, primary_key=True, related_name='search', serialize=False, to='legislation.textblock')),
                ('config', models.CharField(help_text='Text search configuration the vector was built with: dutch, french, german or simple', max_length=10)),
                ('vector', django.contrib.postgres.search.SearchVectorField()),
            ],
        ),
        migrations.AddField(
            model_name='documenttext',
            name='search_version',
            field=models.CharField(blank=True, default='', help_text='Version of the search index rule its paragraphs were indexed with (legislation.searchindex); empty: not in the index. Always empty on SQLite, which has no index', max_length=20),
        ),
        migrations.RunPython(forwards, backwards),
    ]
