from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0008_multi_download_clients'),
    ]

    operations = [
        migrations.AddField(
            model_name='crosstorrent',
            name='hash',
            field=models.CharField(blank=True, default='', max_length=255),
        ),
    ]
