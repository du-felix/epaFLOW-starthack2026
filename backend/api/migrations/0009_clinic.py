from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0008_errorlog'),
    ]

    operations = [
        migrations.CreateModel(
            name='Clinic',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=128, unique=True)),
                ('clinic_key', models.CharField(blank=True, default='', max_length=16, unique=True)),
                ('first_seen', models.DateTimeField(auto_now_add=True)),
                ('last_seen', models.DateTimeField(auto_now=True)),
                ('total_rows', models.IntegerField(default=0)),
                ('clean_rows', models.IntegerField(default=0)),
                ('corrupted_rows', models.IntegerField(default=0)),
                ('files_imported', models.IntegerField(default=0)),
            ],
            options={
                'db_table': 'clinic',
                'ordering': ['name'],
            },
        ),
    ]
