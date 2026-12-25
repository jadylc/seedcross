from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):

    dependencies = [
        ('crseed', '0010_preserve_added_date'),
    ]

    operations = [
        migrations.CreateModel(
            name='FixedLink',
            fields=[
                ('link_id', models.BigAutoField(primary_key=True, serialize=False)),
                ('link_type', models.CharField(choices=[('symlink', '软链接'), ('hardlink', '硬链接')], default='hardlink', max_length=16)),
                ('source_path', models.CharField(max_length=1024)),
                ('link_path', models.CharField(max_length=1024, unique=True)),
                ('inode', models.CharField(blank=True, default='', max_length=64)),
                ('device', models.CharField(blank=True, default='', max_length=64)),
                ('created_date', models.DateTimeField(default=django.utils.timezone.now)),
                ('client', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='fixed_links', to='crseed.downloadclient')),
                ('crossed_torrent', models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='fixed_links', to='crseed.crosstorrent')),
            ],
            options={
                'db_table': 'crseed_fixed_link',
                'ordering': ['-created_date'],
            },
        ),
    ]
