from django.db import migrations, models
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0009_crosstorrent_hash'),
    ]

    operations = [
        migrations.AlterField(
            model_name='crosstorrent',
            name='added_date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
        migrations.AlterField(
            model_name='searchedhistory',
            name='added_date',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
    ]
