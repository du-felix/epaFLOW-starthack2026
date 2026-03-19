from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0007_apikey'),
    ]

    operations = [
        migrations.CreateModel(
            name='ErrorLog',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('source', models.CharField(default='frontend', max_length=20)),
                ('level', models.CharField(default='error', max_length=10)),
                ('message', models.TextField()),
                ('detail', models.JSONField(blank=True, default=dict)),
                ('path', models.CharField(blank=True, default='', max_length=512)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
            ],
            options={
                'db_table': 'error_log',
                'ordering': ['-created_at'],
            },
        ),
    ]
