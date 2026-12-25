from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from . import tasks as crtasks
from .tasks import backgroundCrossSeedTask
from .tasks import checkTaskExists, killAllBackgroupTasks
from django.contrib.auth.decorators import login_required
from .forms import ParamSettingForm, DownloadClientForm
from .models import (ProcessParam, DownloadClient, TorClientSetting,
                     CrossTorrent, SearchedHistory, ProcessLog, TaskControl,
                     FixedLink, CLIENT_TYPES)
from .torclient import getDownloadClient
from ajax_datatable.views import AjaxDatatableView
from django.core import serializers
from django.contrib import messages
import os
import glob
import errno
import stat


def getConfig():
    c = ProcessParam.objects.all().first()
    if c:
        return c
    else:
        return ProcessParam()


def getClients():
    return list(DownloadClient.objects.filter(enabled=True).order_by('id'))


def getClient():
    """Return the legacy single client setting (used for migration/settings bootstrap)."""
    c = TorClientSetting.objects.all().first()
    if c:
        return c
    else:
        return TorClientSetting()


# @login_required
def settingsView(request):
    config = getConfig()
    clients = DownloadClient.objects.all().order_by('id')
    if request.method == "POST":
        form = ParamSettingForm(request.POST)
        if form.is_valid():
            config.jackett_prowlarr = form.cleaned_data['jackett_prowlarr']
            config.jackett_url = form.cleaned_data['jackett_url']
            config.jackett_api_key = form.cleaned_data['jackett_api_key']
            config.trackers = form.cleaned_data['jackett_trackers']
            config.skip_CJK = not form.cleaned_data['include_cjk']
            config.category_indexers = form.cleaned_data['category_indexers']
            config.indexer_movietv = form.cleaned_data['indexer_movietv']
            config.indexer_music = form.cleaned_data['indexer_music']
            config.indexer_ebook = form.cleaned_data['indexer_ebook']
            config.indexer_audio = form.cleaned_data['indexer_audio']
            config.indexer_other = form.cleaned_data['indexer_other']
            config.fc_count = form.cleaned_data['fc_count']
            config.fc_interval = form.cleaned_data['fc_interval']
            config.cyclic_reload = form.cleaned_data['cyclic_reload']
            config.reload_interval_min = form.cleaned_data[
                'reload_interval_min']
            config.map_from_path = form.cleaned_data['map_from_path']
            config.map_to_path = form.cleaned_data['map_to_path']
            # TODO: shoud this be configurable
            # config.max_size_difference = 10
            config.max_size_difference = form.cleaned_data['max_size_difference']

            config.save()
            # Keep legacy row in sync for backwards compatibility / env introspection.
            legacy = TorClientSetting.objects.first()
            first_client = clients.first()
            if legacy and first_client:
                legacy.clienttype = first_client.clienttype
                legacy.host = first_client.host
                legacy.port = first_client.port
                legacy.username = first_client.username
                legacy.password = first_client.password
                legacy.process_param = config
                legacy.save()
            crtasks.startCrossSeedRoutine()
            return redirect('cs_list')
        else:
            messages.error(request, "请检查错误提示信息")
            return render(request, 'crseed/settings.html', {
                'form': form, 'clients': clients,
            })

    form = ParamSettingForm(
        initial={
            "jackett_prowlarr": config.jackett_prowlarr,
            "jackett_url": config.jackett_url,
            "jackett_api_key": config.jackett_api_key,
            "jackett_trackers": config.trackers,
            "include_cjk": not config.skip_CJK,
            "category_indexers": config.category_indexers,
            "indexer_movietv": config.indexer_movietv,
            "indexer_music": config.indexer_music,
            "indexer_ebook": config.indexer_ebook,
            "indexer_audio": config.indexer_audio,
            "indexer_other": config.indexer_other,
            "fc_count": config.fc_count,
            "fc_interval": config.fc_interval,
            "cyclic_reload": config.cyclic_reload,
            "reload_interval_min": config.reload_interval_min,
            "map_from_path": config.map_from_path,
            "map_to_path": config.map_to_path,
            # TODO: shoud this be configurable
            "max_size_difference": config.max_size_difference,
        })
    return render(request, 'crseed/settings.html', {
        'form': form,
        'clients': clients,
    })


def clientAddView(request):
    if request.method == "POST":
        form = DownloadClientForm(request.POST)
        if form.is_valid():
            client = form.save()
            # If this is the first client and no legacy setting exists yet,
            # mirror it so older code paths keep working.
            if not TorClientSetting.objects.exists():
                syncLegacyClient(client)
            crtasks.startCrossSeedRoutine()
            return redirect('cs_setting')
    else:
        form = DownloadClientForm()
    return render(request, 'crseed/client_edit.html', {
        'form': form, 'client': None,
    })


def clientEditView(request, id):
    client = get_object_or_404(DownloadClient, pk=id)
    if request.method == "POST":
        old_host, old_port = client.host, client.port
        form = DownloadClientForm(request.POST, instance=client)
        if form.is_valid():
            client = form.save()
            legacy = TorClientSetting.objects.first()
            if legacy and legacy.host == old_host and int(legacy.port) == int(old_port):
                syncLegacyClient(client)
            crtasks.startCrossSeedRoutine()
            return redirect('cs_setting')
    else:
        form = DownloadClientForm(instance=client)
    return render(request, 'crseed/client_edit.html', {
        'form': form, 'client': client,
    })


def clientDeleteView(request, id):
    client = get_object_or_404(DownloadClient, pk=id)
    if request.method == "POST":
        legacy = TorClientSetting.objects.first()
        if legacy and legacy.host == client.host and int(legacy.port) == int(client.port):
            legacy.delete()
        client.delete()
        crtasks.startCrossSeedRoutine()
    return redirect('cs_setting')


def syncLegacyClient(client):
    legacy = TorClientSetting.objects.first()
    if not legacy:
        legacy = TorClientSetting()
    legacy.clienttype = client.clienttype
    legacy.host = client.host
    legacy.port = client.port
    legacy.username = client.username
    legacy.password = client.password
    config = ProcessParam.objects.first()
    if config:
        legacy.process_param = config
    legacy.save()


def validSettings():
    config = getConfig()
    has_client = DownloadClient.objects.filter(enabled=True).exists()
    return has_client and config.jackett_url.startswith(
        'http') and config.jackett_api_key


def StartTask():
    taskctrl = TaskControl.objects.all().last()
    if not taskctrl:
        taskctrl = TaskControl()
    taskctrl.cancel_task = 0
    taskctrl.save()
    # The task itself creates a fresh live ProcessLog on start; do not leave
    # an empty placeholder row that shows stale zeros in the UI.


def StopTask():
    taskctrl = TaskControl.objects.all().last()
    if taskctrl:
        taskctrl.cancel_task = 1
        taskctrl.save()
    log = ProcessLog.objects.all().last()
    if log and log.live:
        log.log_message += 'User canceled! \n'
        log.save(update_fields=['log_message'])


# @login_required
def proceedCrossSeed(request):
    killAllBackgroupTasks()

    if not validSettings():
        print('config not ready...')
        return redirect('cs_setting')

    StartTask()

    vname = "proceed_cross_seed"
    backgroundCrossSeedTask(schedule=0, verbose_name=vname)
    return redirect('cs_list')


# @login_required
def cancelTasks(request):
    StopTask()
    return JsonResponse({'stopped': True})


class CrossedTorrentTable(AjaxDatatableView):
    model = CrossTorrent
    title = '辅种记录'
    show_column_filters = False
    initial_order = [
        ["added_date", "desc"],
    ]
    length_menu = [[30, 50], [30, 50]]
    column_defs = [
        {
            'name': 'added_date',
            'visible': True,
            'title': '添加时间',
            'searchable': False,
        },
        {
            'name': 'client',
            'foreign_field': 'client__name',
            'title': '下载器',
            'visible': True,
            'searchable': True,
        },
        {
            'name': 'name',
            'visible': True,
            'title': '种子名称',
            'searchable': True,
        },
        {
            'name': 'sizeStr',
            'visible': True,
            'title': '大小',
            'sort_field': 'size',
            'searchable': False,
        },
        {
            'name': 'tracker',
            'title': '站点',
            'visible': True,
            'searchable': False,
        },
        {
            'name': 'crossed_with',
            'foreign_field': 'crossed_with__name',
            'title': '对应本地种子',
            'visible': True,
            'searchable': True,
        },
        {
            'name': 'crossed_with_tracker',
            'foreign_field': 'crossed_with__tracker',
            'title': '本地站点',
            'visible': True,
            'searchable': False,
        },
        {
            'name': 'location',
            'visible': True,
            'title': '保存路径',
            'searchable': False,
        },
        {
            'name': 'fixbtn',
            'title': '修复',
            'className': 'dt-center',
            'placeholder': True,
            'searchable': False,
            'orderable': False,
        },
        {
            'name': 'fixed',
            'visible': False,
            'title': '已修复',
            'searchable': False,
        },
    ]

    def customize_row(self, row, obj):
        if obj and obj.crossed_with and (obj.name != obj.crossed_with.name):
            row['fixbtn'] = """
                        <a href="#" class="btn btn-outline-primary btn-sm fix-btn"
                        onclick="return seedcrossFixPath(this, '/crseed/fix_path/');">
                        修复
                        </a>
                        <a href="#" class="btn btn-outline-info btn-sm"
                        onclick="return seedcrossFixReadd(this, '/crseed/fix_readd/');"
                        title="按种子文件列表建立硬链，并以暂停状态重新添加种子（不自动开始/校验）">
                        修复并重加(暂停)
                        </a>
            """
        else:
            row['fixbtn'] = ''


# @login_required
def crossTorrentListView(request):
    livelog = ProcessLog.objects.all().last()
    return render(request, 'crseed/list.html', {'log_data': livelog})


class SearchHistoryTable(AjaxDatatableView):
    model = SearchedHistory
    title = '搜索历史'
    show_column_filters = False
    initial_order = [
        ["added_date", "desc"],
    ]
    length_menu = [[30, 50], [30, 50]]
    column_defs = [
        {
            'name': 'added_date',
            'visible': True,
            'title': '添加时间',
            'searchable': False,
        },
        {
            'name': 'client',
            'foreign_field': 'client__name',
            'title': '下载器',
            'visible': True,
            'searchable': True,
        },
        {
            'name': 'name',
            'visible': True,
            'title': '种子名称',
        },
        {
            'name': 'sizeStr',
            'visible': True,
            'title': '大小',
            'sort_field': 'size',
            'searchable': False,
        },
        {
            'name': 'location',
            'title': '保存路径',
            'visible': True,
            'searchable': False,
        },
        {
            'name': 'tracker',
            'title': '站点',
            'visible': True,
            'searchable': False,
        },
        {
            'name': 'delbtn',
            'title': '删除',
            'className': 'dt-center',
            'placeholder': True,
            'searchable': False,
            'orderable': False,
        },
    ]

    def customize_row(self, row, obj):
        row['delbtn'] = """
                    <a href="#" class="btn btn-outline-primary btn-sm del-btn"
                    onclick="var id=this.closest('tr').id.substr(4); $.ajax({url: '/crseed/delete_history/'+ id}); $('#datatable').DataTable().ajax.reload(); return false;">
                    删除
                    </a>
        """


# @login_required
def searchHistoryListView(request):
    return render(request, 'crseed/history.html')


# @login_required
def clearHistory(request):
    SearchedHistory.objects.all().delete()
    ProcessLog.objects.all().delete()
    return render(request, 'crseed/history.html')


# @login_required
def clearCrossed(request):
    CrossTorrent.objects.all().delete()
    return redirect('cs_list')


# @login_required
def ajaxRefreshProcessLog(request):
    log = ProcessLog.objects.all().last()
    if not log:
        log = ProcessLog()
    data = serializers.serialize(
        "json", [log],
        fields=('live', 'total_in_client', 'flow_limit', 'progress',
                'query_count', 'match_count', 'download_count',
                'client_name', 'log_message'))
    # log.refresh_from_db()
    if len(log.log_message) > 0:
        log.log_message = ''
        log.save(update_fields=['log_message'])
    return HttpResponse(data, content_type="application/json")


# # @login_required
# def ajaxRefreshProcessLog2(request):
#     log = ProcessLog.objects.all().last()
#     return render(request, 'crseed/logdiv.html', {
#         'log_data': livelog,
#     })


def startCrossSeedRoutine():
    crtasks.startCrossSeedRoutine()


def _errno_hint(e):
    code = getattr(e, 'errno', None)
    if code == errno.EOPNOTSUPP:
        return '挂载文件系统不支持此操作（常见于 SMB/CIFS 挂载，errno 95）'
    if code in (errno.EACCES, errno.EPERM):
        return '权限不足（请检查容器/LXC 的 uid/gid 与目录权限）'
    if code == errno.EXDEV:
        return '源与目标不在同一文件系统，无法创建硬链接'
    if code == errno.EEXIST:
        return '目标已存在'
    return str(e)


def createTorrentLink(fromLoc, toLoc, tor=None, client=None):
    """Create a symlink (preferred) or hardlink (fallback), never copy.

    Records the created link in FixedLink so it can be managed/cleaned later.
    Returns (success, message).
    """
    if os.path.islink(fromLoc):
        msg = '源路径本身是符号链接，跳过: ' + fromLoc
        print('\033[31m' + msg + '\033[0m')
        return False, msg
    if not os.path.isfile(fromLoc):
        msg = '源文件不存在或不是普通文件: ' + fromLoc
        print('\033[31m' + msg + '\033[0m')
        return False, msg
    if os.path.lexists(toLoc):
        msg = '目标已存在: ' + toLoc
        print('\033[32m' + msg + '\033[0m')
        return False, msg

    dest_dir = os.path.dirname(toLoc)
    try:
        os.makedirs(dest_dir, exist_ok=True)
    except OSError as e:
        msg = '无法创建目标目录 %s: %s' % (dest_dir, _errno_hint(e))
        print('\033[31m' + msg + '\033[0m')
        return False, msg

    errors = []
    # 1. Relative symlink (works on most native and FUSE filesystems)
    rel_target = os.path.relpath(fromLoc, dest_dir)
    try:
        print('ln -s', rel_target, toLoc)
        os.symlink(rel_target, toLoc)
        return _record_link('symlink', fromLoc, toLoc, tor, client,
                            '已创建软链接: ' + toLoc)
    except OSError as e:
        errors.append('软链(相对): ' + _errno_hint(e))

    # 2. Absolute symlink
    try:
        print('ln -s', fromLoc, toLoc)
        os.symlink(fromLoc, toLoc)
        return _record_link('symlink', fromLoc, toLoc, tor, client,
                            '已创建软链接: ' + toLoc)
    except OSError as e:
        errors.append('软链(绝对): ' + _errno_hint(e))

    # 3. Hardlink fallback (no extra disk space; works on SMB/CIFS mounts)
    try:
        print('ln', fromLoc, toLoc)
        os.link(fromLoc, toLoc)
        st = os.lstat(toLoc)
        return _record_link('hardlink', fromLoc, toLoc, tor, client,
                            '已创建硬链接: ' + toLoc, str(st.st_ino), str(st.st_dev))
    except OSError as e:
        errors.append('硬链: ' + _errno_hint(e))

    msg = '无法创建链接（不会复制文件）: ' + '; '.join(errors)
    print('\033[31m' + msg + '\033[0m')
    return False, msg


def _record_link(link_type, source_path, link_path, tor, client,
                 message, inode='', device=''):
    try:
        FixedLink.objects.create(
            crossed_torrent=tor,
            client=client,
            link_type=link_type,
            source_path=source_path,
            link_path=link_path,
            inode=inode,
            device=device,
        )
    except Exception as e:
        print('\033[31m记录链接失败: %s\033[0m' % e)
    return True, message


def isMediaFile(torName):
    filename, file_ext = os.path.splitext(torName)
    return file_ext.lower() in ['.mkv', '.mp4', '.iso']


def ensureDir(file_path):
    if os.path.isfile(file_path):
        file_path = os.path.dirname(file_path)
    if not os.path.exists(file_path):
        os.makedirs(file_path)


# @login_required
def ajaxDeleteHistory(request, id):
    tor = get_object_or_404(SearchedHistory, pk=id)
    tor.delete()
    return JsonResponse({'Deleted': True})


def setFixed(tor, val):
    # tor.fixed = val
    # tor.save()
    CrossTorrent.objects.filter(name=tor.name).update(fixed=val)


# @login_required
def ajaxFixSeedPath(request, id):
    tor = get_object_or_404(CrossTorrent, pk=id)
    ret = False
    message = ''
    if not tor.fixed:
        ret, message = fixSeedPath(tor)
        print(str(ret) + ' : ' + tor.name + ' - ' + message)
        if ret:
            setFixed(tor, True)
    else:
        # Unfix: remove only links that were created and tracked by SeedCross,
        # then clear the flag. Never touch files that existed before.
        removed = 0
        for link in FixedLink.objects.filter(crossed_torrent=tor):
            try:
                if os.path.lexists(link.link_path):
                    os.unlink(link.link_path)
                    removed += 1
                link.delete()
            except OSError as e:
                print('\033[31m取消修复时删除链接失败 %s: %s\033[0m' % (link.link_path, e))
        setFixed(tor, False)
        message = '已取消修复标记，并清理 %d 个由 SeedCross 创建的链接' % removed

    return JsonResponse({'Fixed': ret, 'message': message, 'name': tor.name})


def _safe_remove_link(link):
    """Remove a tracked link only after verifying it is still a link we created.

    Returns (ok, message). Never deletes a regular file to avoid data loss.
    """
    try:
        st = os.lstat(link.link_path)
    except FileNotFoundError:
        link.delete()
        return True, '记录已清理（链接已不存在）'
    except OSError as e:
        return False, '无法访问 %s: %s' % (link.link_path, e)

    if link.link_type == 'symlink':
        if not stat.S_ISLNK(st.st_mode):
            return False, '目标已不是软链接，拒绝删除以保护数据: ' + link.link_path
    else:
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode):
            return False, '目标已不是硬链接文件，拒绝删除以保护数据: ' + link.link_path
        if link.inode and (str(st.st_ino) != link.inode or str(st.st_dev) != link.device):
            return False, 'inode 已变化，拒绝删除以保护数据: ' + link.link_path
        # Extra guard: a valid hardlink must have at least 2 links and share
        # the inode with the recorded source.
        if st.st_nlink < 2:
            return False, '链接数不足（可能只剩原文件），拒绝删除: ' + link.link_path
        try:
            src_st = os.stat(link.source_path)
            if (src_st.st_ino, src_st.st_dev) != (st.st_ino, st.st_dev):
                return False, '与源文件 inode 不一致，拒绝删除: ' + link.link_path
        except OSError:
            pass
    try:
        os.unlink(link.link_path)
    except OSError as e:
        return False, '删除失败: %s' % _errno_hint(e)
    link.delete()
    return True, '已删除链接: ' + link.link_path


def _readd_torrent_paused(client_setting, tor, log):
    """Fix paths to exact torrent file names, then re-add paused (no start).

    Only for Transmission: remove the old torrent entry (keeping data), then
    add again with paused=True so Transmission does not auto-start or verify.
    Returns (success, message).
    """
    if not tor.download_url:
        return False, '该辅种记录没有保存下载链接，无法重新添加'
    if not tor.client or tor.client.clienttype != 'tr':
        return False, '仅支持 Transmission 下载器的重新添加'

    class _QuietLog:
        def message(self, msg, error_abort=0):
            print('[readd] ' + msg)

    dl = getDownloadClient(tor.client or client_setting, _QuietLog())
    if not dl or not dl.connect():
        return False, '无法连接到 Transmission 下载器'

    # 1. Read expected file paths from the torrent already in Transmission
    expected_files = dl.getTorrentFiles(tor.hash)
    if not expected_files:
        return False, '无法读取种子内文件列表（可能已被删除），请先恢复该种子'

    save_dir = mapDockerPathToReal(tor.download_dir or tor.location or '')
    if not save_dir:
        return False, '无法确定种子保存目录'

    # 2. Build a hardlink (never copy) at each exact path the torrent expects
    src_base = mapDockerPathToReal(
        os.path.join(tor.crossed_with.location or '', tor.crossed_with.name))
    created_links = []
    for rel in expected_files:
        rel = rel.lstrip('/')
        if os.path.isabs(rel) or '..' in rel.split('/'):
            return False, '种子内文件路径不合法: ' + rel
        dst = os.path.join(save_dir, rel)
        if os.path.lexists(dst):
            continue  # already present
        if os.path.isfile(src_base):
            src = src_base
        elif os.path.isdir(src_base):
            candidate = os.path.join(src_base, os.path.basename(rel))
            if os.path.isfile(candidate):
                src = candidate
            else:
                first = getFirstMediaFile(src_base)
                if not first:
                    return False, '源目录中没有可用的媒体文件: ' + src_base
                src = os.path.join(src_base, first)
        else:
            return False, '源文件/目录不存在: ' + src_base
        ok, msg = createTorrentLink(src, dst, tor=tor, client=tor.client)
        if not ok:
            return False, '创建链接失败: ' + msg
        created_links.append(dst)

    # 3. Remove the old torrent entry (keep data) and re-add paused
    if not dl.removeTorrentKeepData(tor.hash):
        return False, '移除旧种子失败，已创建的链接保留在链接管理中'
    st = dl.addTorrentUrl(tor.download_url, tor.download_dir or tor.location or '',
                          tor.name, tor.indexer)
    if not st:
        return False, '重新添加种子失败，请检查下载链接是否仍有效'
    tor.hash = getattr(st, 'torrent_hash', '') or tor.hash
    tor.fixed = True
    tor.save(update_fields=['hash', 'fixed'])
    return True, '已按种子文件列表建立 %d 个硬链接，并暂停状态重新添加（不自动开始/校验）' % len(created_links)


def ajaxFixReaddView(request, id):
    """Opt-in: fix paths to exact torrent file layout and re-add paused."""
    tor = get_object_or_404(CrossTorrent, pk=id)
    ok, message = _readd_torrent_paused(None, tor, None)
    return JsonResponse({'ok': ok, 'message': message, 'name': tor.name})


def linksView(request):
    """Link management page: list/delete/clean tracked links."""
    if request.method == "POST":
        action = request.POST.get('action')
        if action == 'delete':
            link = get_object_or_404(FixedLink, pk=request.POST.get('id'))
            ok, msg = _safe_remove_link(link)
            return JsonResponse({'ok': ok, 'message': msg})
        elif action == 'clean':
            removed, skipped, errors = 0, 0, []
            for link in FixedLink.objects.all():
                code, _ = link.status()
                if code == 'ok':
                    continue
                if code == 'changed':
                    # Target was replaced by a different file: drop only our
                    # record, never touch the file (avoid data loss).
                    link.delete()
                    removed += 1
                elif code in ('missing', 'broken_symlink'):
                    ok, msg = _safe_remove_link(link)
                    if ok:
                        removed += 1
                    else:
                        skipped += 1
                        errors.append(msg)
                else:
                    skipped += 1
            return JsonResponse({
                'ok': True, 'removed': removed, 'skipped': skipped,
                'message': '已清理 %d 条无效链接记录，跳过 %d 条%s' % (
                    removed, skipped, ('：' + '; '.join(errors[:3])) if errors else ''),
            })
        elif action == 'remove_all':
            removed, skipped, errors = 0, 0, []
            for link in FixedLink.objects.all():
                ok, msg = _safe_remove_link(link)
                if ok:
                    removed += 1
                else:
                    skipped += 1
                    errors.append(msg)
            return JsonResponse({
                'ok': True, 'removed': removed, 'skipped': skipped,
                'message': '已删除 %d 个链接，跳过 %d 个%s' % (
                    removed, skipped, ('：' + '; '.join(errors[:3])) if errors else ''),
            })
        return JsonResponse({'ok': False, 'message': '未知操作'}, status=400)

    links = []
    for link in FixedLink.objects.all():
        code, label = link.status()
        links.append({'obj': link, 'status_code': code, 'status_label': label})
    return render(request, 'crseed/links.html', {'links': links})


def getFirstMediaFile(filePath):
    mediaFiles = getMediaFiles(filePath)
    return mediaFiles[0] if mediaFiles else None


def getMediaFiles(filePath):
    types = ('*.mkv', '*.mp4', '*.ts')
    filesFound = []
    curdir = os.getcwd()
    os.chdir(filePath)
    for files in types:
        filesFound.extend(glob.glob(files))
    os.chdir(curdir)
    return filesFound


def mapDockerPathToReal(inputPath):
    cfg = getConfig()
    if not cfg.map_from_path.strip():
        return inputPath
    mapDockerPath = cfg.map_from_path
    mapRealPath = cfg.map_to_path
    if mapDockerPath and inputPath.startswith(mapDockerPath):
        return inputPath.replace(mapDockerPath, mapRealPath, 1)
    else:
        return inputPath


def fixSeedPath(tor):
    if not tor.crossed_with or tor.name == tor.crossed_with.name:
        return False, '本地种子与辅种名称相同，无需修复'

    srcitem = mapDockerPathToReal(
        os.path.join(tor.crossed_with.location or '', tor.crossed_with.name))
    destitem = mapDockerPathToReal(
        os.path.join(tor.location or '', tor.name))
    print(srcitem, ' ==> ', destitem)
    create = lambda s, d: createTorrentLink(s, d, tor=tor, client=tor.client)
    # src: xxx.mkv  dest: xxyx.mkv
    if isMediaFile(tor.name) and isMediaFile(tor.crossed_with.name):
        return create(srcitem, destitem)
    # src: xxx/
    if os.path.isdir(srcitem):
        # dest: xxxx.mkv
        if isMediaFile(tor.name):
            srcfile = os.path.join(srcitem, tor.name)
            if os.path.isfile(srcfile):
                return create(srcfile, destitem)
            else:
                first = getFirstMediaFile(srcitem)
                if not first:
                    return False, '源目录中没有可链接的媒体文件: ' + srcitem
                srcfile = os.path.join(srcitem, first)
                return create(srcfile, destitem)
        # dest: xxyx/
        else:
            return False, '目录到目录暂不支持，请确认种子文件结构'
    # src: xxx.mkv  dest: xxx/
    if isMediaFile(srcitem):
        ensureDir(destitem)
        return create(srcitem, os.path.join(destitem,
                                            tor.crossed_with.name))
    return False, '无法识别的路径组合: %s ==> %s' % (srcitem, destitem)
