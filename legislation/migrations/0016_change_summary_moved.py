from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('legislation', '0015_text_part'),
    ]

    operations = [
        migrations.AddField(
            model_name='changesummary',
            name='moved',
            field=models.PositiveIntegerField(default=0, help_text='Stands elsewhere in the later version, at least 80% alike'),
        ),
        migrations.AlterField(
            model_name='discussedcount',
            name='changed',
            field=models.PositiveIntegerField(default=0, help_text='Paragraphs of the earliest version reworded, moved or removed'),
        ),
    ]
