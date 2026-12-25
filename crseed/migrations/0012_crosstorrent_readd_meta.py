from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0011_fixedlink'),
    ]

    operations = [
        migrations.AddField(
            model_name='crosstorrent',
            name='download_url',
            field=models.CharField(blank=True, default='', max_length=1024),
        ),
        migrations.AddField(
            model_name='crosstorrent',
            name='download_dir',
            field=models.CharField(blank=True, default='', max_length=512),
        ),
        migrations.AddField(
            model_name='crosstorrent',
            name='indexer',
            field=models.CharField(blank=True, default='', max_length=128),
        ),
    ]
