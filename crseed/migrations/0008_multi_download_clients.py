# Generated for multi-download-client support

from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


def migrate_clients(apps, schema_editor):
    DownloadClient = apps.get_model('crseed', 'DownloadClient')
    TorClientSetting = apps.get_model('crseed', 'TorClientSetting')
    SearchedHistory = apps.get_model('crseed', 'SearchedHistory')
    CrossTorrent = apps.get_model('crseed', 'CrossTorrent')
    ProcessParam = apps.get_model('crseed', 'ProcessParam')
    legacy = TorClientSetting.objects.first()
    if legacy and legacy.host:
        client, _ = DownloadClient.objects.get_or_create(
            name='Default',
            defaults={
                'clienttype': legacy.clienttype or 'de',
                'host': legacy.host,
                'port': legacy.port,
                'username': legacy.username or '',
                'password': legacy.password or '',
                'enabled': True,
            },
        )
        param = ProcessParam.objects.first()

        # Associate existing history with the migrated client when its
        # location (save path) matches the configured download path prefixes.
        prefixes = []
        if param:
            prefixes = [p for p in (param.map_from_path, param.map_to_path) if p]
        if prefixes:
            for model in (SearchedHistory, CrossTorrent):
                for obj in model.objects.filter(client__isnull=True):
                    loc = obj.location or ''
                    if loc and any(loc.startswith(p) for p in prefixes):
                        obj.client = client
                        obj.save(update_fields=['client'])

        if param and legacy.process_param_id is None:
            legacy.process_param = param
            legacy.save(update_fields=['process_param'])


def reverse_clients(apps, schema_editor):
    DownloadClient = apps.get_model('crseed', 'DownloadClient')
    TorClientSetting = apps.get_model('crseed', 'TorClientSetting')
    legacy = TorClientSetting.objects.first()
    client = DownloadClient.objects.first()
    if legacy and client:
        legacy.clienttype = client.clienttype
        legacy.host = client.host
        legacy.port = client.port
        legacy.username = client.username
        legacy.password = client.password
        legacy.save()


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0007_auto_20220505_1133'),
    ]

    operations = [
        migrations.CreateModel(
            name='DownloadClient',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=128, unique=True)),
                ('clienttype', models.CharField(choices=[('qb', 'qbittorrent'), ('tr', 'transmission'), ('de', 'deluge')], default='qb', max_length=2)),
                ('host', models.CharField(max_length=128)),
                ('port', models.IntegerField(default=8091)),
                ('username', models.CharField(blank=True, default='', max_length=64)),
                ('password', models.CharField(blank=True, default='', max_length=64)),
                ('enabled', models.BooleanField(default=True)),
                ('added_date', models.DateTimeField(default=django.utils.timezone.now)),
            ],
            options={
                'db_table': 'crseed_download_client',
            },
        ),
        migrations.AddField(
            model_name='searchedhistory',
            name='client',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='searched_history', to='crseed.downloadclient'),
        ),
        migrations.AddField(
            model_name='crosstorrent',
            name='client',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='crossed_torrents', to='crseed.downloadclient'),
        ),
        migrations.AddField(
            model_name='processlog',
            name='client_name',
            field=models.CharField(default='', max_length=128),
        ),
        migrations.AlterField(
            model_name='processparam',
            name='fc_count',
            field=models.IntegerField(default=100),
        ),
        migrations.AlterField(
            model_name='processparam',
            name='fc_interval',
            field=models.IntegerField(default=10),
        ),
        migrations.AlterField(
            model_name='processparam',
            name='max_size_difference',
            field=models.IntegerField(default=1024000),
        ),
        migrations.RunPython(migrate_clients, reverse_clients),
    ]
