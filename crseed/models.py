import os
import stat

from django.db import models
from django.utils import timezone
from .humanbytes import HumanBytes

CLIENT_TYPES = [
    ('qb', 'qbittorrent'),
    ('tr', 'transmission'),
    ('de', 'deluge'),
]

INDEXER_TYPES = [
    (0, 'Jackett'),
    (1, 'Prowlarr'),
]


class DownloadClient(models.Model):
    """A configured download client (qBittorrent / Transmission / Deluge)."""
    name = models.CharField(max_length=128, unique=True)
    clienttype = models.CharField(
        max_length=2, choices=CLIENT_TYPES, default='qb')
    host = models.CharField(max_length=128)
    port = models.IntegerField(default=8091)
    username = models.CharField(max_length=64, blank=True, default='')
    password = models.CharField(max_length=64, blank=True, default='')
    enabled = models.BooleanField(default=True)
    added_date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'crseed_download_client'

    def __str__(self):
        return self.name

    def display_name(self):
        return '{} ({})'.format(self.name, self.get_clienttype_display())


class SearchedHistory(models.Model):
    torrent_id = models.BigAutoField(primary_key=True)
    client = models.ForeignKey(
        DownloadClient,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='searched_history',
    )
    hash = models.CharField(max_length=255)
    name = models.CharField(max_length=255)
    size = models.BigIntegerField(default=0)
    location = models.CharField(max_length=255, null=True)
    tracker = models.CharField(max_length=255, null=True)
    root_dir = models.CharField(max_length=255, null=True)
    added_date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'crseed_searched_torrent'

    @property
    def sizeStr(self):
        return HumanBytes.format(self.size)

    def natural_key(self):
        return self.name

    def __str__(self):
        return self.name


class CrossTorrent(models.Model):
    torrent_id = models.BigAutoField(primary_key=True)
    client = models.ForeignKey(
        DownloadClient,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='crossed_torrents',
    )
    hash = models.CharField(max_length=255, default='', blank=True)
    name = models.CharField(max_length=255)
    size = models.BigIntegerField(default=0)
    location = models.CharField(max_length=255, null=True)
    tracker = models.CharField(max_length=255, null=True)
    root_dir = models.CharField(max_length=255, null=True)
    crossed_with = models.ForeignKey(
        SearchedHistory,
        null=True,
        on_delete=models.SET_NULL,
    )
    added_date = models.DateTimeField(default=timezone.now)
    fixed = models.BooleanField(default=False)
    download_url = models.CharField(max_length=1024, default='', blank=True)
    indexer = models.CharField(max_length=128, default='', blank=True)
    download_dir = models.CharField(max_length=512, default='', blank=True)

    class Meta:
        db_table = 'crseed_cross_torrent'

    @property
    def sizeStr(self):
        return HumanBytes.format(self.size)

    def __str__(self):
        return self.name

LINK_TYPES = [
    ('symlink', '软链接'),
    ('hardlink', '硬链接'),
]


class FixedLink(models.Model):
    """Record of a link created by the Fix feature, for later management."""
    link_id = models.BigAutoField(primary_key=True)
    crossed_torrent = models.ForeignKey(
        CrossTorrent,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='fixed_links',
    )
    client = models.ForeignKey(
        DownloadClient,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='fixed_links',
    )
    link_type = models.CharField(max_length=16, choices=LINK_TYPES, default='hardlink')
    source_path = models.CharField(max_length=1024)
    link_path = models.CharField(max_length=1024, unique=True)
    inode = models.CharField(max_length=64, default='', blank=True)
    device = models.CharField(max_length=64, default='', blank=True)
    created_date = models.DateTimeField(default=timezone.now)

    class Meta:
        db_table = 'crseed_fixed_link'
        ordering = ['-created_date']

    def __str__(self):
        return self.link_path

    def status(self):
        """Return (code, label): ok / missing / changed / broken_symlink / orphan."""
        try:
            st = os.lstat(self.link_path)
        except FileNotFoundError:
            return 'missing', '链接不存在'
        except OSError:
            return 'missing', '无法访问链接'
        if self.link_type == 'symlink':
            if stat.S_ISLNK(st.st_mode):
                if os.path.exists(self.link_path):
                    return 'ok', '正常'
                return 'broken_symlink', '断链'
            return 'changed', '目标已不是软链接'
        if self.inode and (str(st.st_ino) != self.inode or str(st.st_dev) != self.device):
            return 'changed', '硬链接 inode 已变化'
        if not os.path.exists(self.link_path):
            return 'missing', '链接不存在'
        return 'ok', '正常'


class ProcessLog(models.Model):
    log_id = models.BigAutoField(primary_key=True)
    added_date = models.DateTimeField(auto_now_add=True)
    live = models.BooleanField(default=False)
    total_in_client = models.IntegerField(default=0)
    flow_limit = models.IntegerField(default=0)
    progress = models.IntegerField(default=0)
    query_count = models.IntegerField(default=0)
    match_count = models.IntegerField(default=0)
    download_count = models.IntegerField(default=0)
    log_message = models.TextField()
    error_abort = models.IntegerField(default=0)
    client_name = models.CharField(max_length=128, default='')


class TaskControl(models.Model):
    task_control_id = models.BigAutoField(primary_key=True)
    cancel_task = models.IntegerField(default=0)
    

class ProcessParam(models.Model):
    process_id = models.BigAutoField(primary_key=True)
    jackett_prowlarr = models.IntegerField(default=0, choices=INDEXER_TYPES)
    jackett_url = models.CharField(max_length=128)
    jackett_api_key = models.CharField(max_length=255)
    delay = models.IntegerField(default=5)
    trackers = models.CharField(max_length=255, default='', null=True)
    # progress = models.IntegerField(default=0)
    strict_size = models.BooleanField(default=False)
    skip_CJK = models.BooleanField(default=True)
    category_indexers = models.BooleanField(default=False)
    indexer_movietv = models.CharField(max_length=255, default='', null=True)
    indexer_music = models.CharField(max_length=255, default='', null=True)
    indexer_audio = models.CharField(max_length=255, default='', null=True)
    indexer_ebook = models.CharField(max_length=255, default='', null=True)
    indexer_other = models.CharField(max_length=255, default='', null=True)
    fc_count = models.IntegerField(default=100)
    fc_interval = models.IntegerField(default=10)
    cyclic_reload = models.BooleanField(default=False)
    reload_interval_min = models.IntegerField(default=1440)
    last_load = models.DateTimeField(auto_now=True)
    max_size_difference = models.IntegerField(default=1024000)
    map_dir = models.BooleanField(default=False)
    map_from_path = models.CharField(max_length=128, default='', null=True)
    map_to_path = models.CharField(max_length=128, default='', null=True)
    auto_readd_paused = models.BooleanField(default=True)

    class Meta:
        db_table = 'crseed_process_param'


class TorClientSetting(models.Model):
    client_id = models.BigAutoField(primary_key=True)
    host = models.CharField(max_length=128)
    port = models.IntegerField(default=8091)
    username = models.CharField(max_length=64)
    password = models.CharField(max_length=64)
    clienttype = models.CharField(max_length=2,
                                  choices=CLIENT_TYPES,
                                  default='de')
    inprocess = models.BooleanField(default=False)
    process_param = models.ForeignKey(
        ProcessParam,
        null=True,
        on_delete=models.SET_NULL,
    )

    class Meta:
        db_table = 'crseed_torrent_client'

    def __str__(self):
        return self.name


