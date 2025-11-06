# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('employee', '0009_add_attendance_missed_checkout_field'),
    ]

    operations = [
        migrations.AddField(
            model_name='hr',
            name='profile_picture',
            field=models.ImageField(blank=True, null=True, upload_to='hr_profiles/'),
        ),
    ] 