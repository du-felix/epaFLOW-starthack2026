from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('api', '0009_clinic'),
    ]

    operations = [
        # Remove source_clinic from all 6 tables
        migrations.RemoveField(model_name='importlabsdata', name='source_clinic'),
        migrations.RemoveField(model_name='importicd10data', name='source_clinic'),
        migrations.RemoveField(model_name='importdevicemotiondata', name='source_clinic'),
        migrations.RemoveField(model_name='importdevice1hzmotiondata', name='source_clinic'),
        migrations.RemoveField(model_name='importmedicationinpatientdata', name='source_clinic'),
        migrations.RemoveField(model_name='importnursingdailyreportsdata', name='source_clinic'),
        # Add the clinic mapping table
        migrations.CreateModel(
            name='CaseClinicMap',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('case_id', models.BigIntegerField(db_index=True)),
                ('patient_id', models.BigIntegerField(blank=True, db_index=True, null=True)),
                ('clinic_name', models.CharField(db_index=True, max_length=128)),
            ],
            options={
                'db_table': 'case_clinic_map',
                'ordering': ['clinic_name', 'case_id'],
            },
        ),
        migrations.AlterUniqueTogether(
            name='caseclinicmap',
            unique_together={('case_id', 'clinic_name')},
        ),
    ]
