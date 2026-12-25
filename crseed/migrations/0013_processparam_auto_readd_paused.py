from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0012_crosstorrent_readd_meta'),
    ]

    operations = [
        migrations.AddField(
            model_name='processparam',
            name='auto_readd_paused',
            field=models.BooleanField(default=True),
        ),
    ]
