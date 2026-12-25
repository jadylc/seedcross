from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from . import tasks as crtasks
from .tasks import backgroundCrossSeedTask
from .tasks import checkTaskExists, killAllBackgroupTasks
from django.contrib.auth.decorators import login_required
from .forms import ParamSettingForm, DownloadClientForm
from .models import (ProcessParam, DownloadClient, TorClientSetting,
                     CrossTorrent, SearchedHistory, ProcessLog, TaskControl)
from ajax_datatable.views import AjaxDatatableView
from django.core import serializers
from django.contrib import messages
import os
import glob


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

    log = ProcessLog()
    log.live = True
    log.save()


def StopTask():
    taskctrl = TaskControl.objects.all().last()
    if taskctrl:
        taskctrl.cancel_task = 1
        taskctrl.save()
    log = ProcessLog.objects.all().last()
    if log and log.live:
        log.log_message += 'User canceled! \n'
        log.save()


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


def symbolLink(fromLoc, toLoc):
    """Create a relative symlink from toLoc -> fromLoc (relative to toLoc's dir).

    Returns (success, message) so the UI can show what happened. Relative
    symlinks work on filesystems that reject absolute symlink targets (e.g.
    some overlay/FUSE mounts) and remain valid if the mount root is mapped.
    """
    if os.path.islink(fromLoc):
        msg = '源路径本身是符号链接，跳过: ' + fromLoc
        print('\033[31m' + msg + '\033[0m')
        return False, msg
    if not os.path.exists(fromLoc):
        msg = '源路径不存在: ' + fromLoc
        print('\033[31m' + msg + '\033[0m')
        return False, msg
    if os.path.exists(toLoc):
        msg = '目标已存在: ' + toLoc
        print('\033[32m' + msg + '\033[0m')
        return False, msg

    dest_dir = os.path.dirname(toLoc)
    try:
        os.makedirs(dest_dir, exist_ok=True)
        rel_target = os.path.relpath(fromLoc, dest_dir)
        print('ln -s', rel_target, toLoc)
        os.symlink(rel_target, toLoc)
        return True, '已创建软链接: ' + toLoc
    except OSError as e:
        # Fallback to absolute symlink if relative one is not supported
        try:
            print('ln -s', fromLoc, toLoc)
            os.symlink(fromLoc, toLoc)
            return True, '已创建软链接: ' + toLoc
        except OSError as e2:
            msg = '无法创建软链接（文件系统不支持或权限不足）: %s' % e2
            print('\033[31m' + msg + '\033[0m')
            return False, msg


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
        message = '已标记为修复，取消修复标记（软链接不变）'
        print(message)
        setFixed(tor, False)

    return JsonResponse({'Fixed': ret, 'message': message, 'name': tor.name})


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
    # src: xxx.mkv  dest: xxyx.mkv
    if isMediaFile(tor.name) and isMediaFile(tor.crossed_with.name):
        return symbolLink(srcitem, destitem)
    # src: xxx/
    if os.path.isdir(srcitem):
        # dest: xxxx.mkv
        if isMediaFile(tor.name):
            srcfile = os.path.join(srcitem, tor.name)
            if os.path.isfile(srcfile):
                return symbolLink(srcfile, destitem)
            else:
                first = getFirstMediaFile(srcitem)
                if not first:
                    return False, '源目录中没有可链接的媒体文件: ' + srcitem
                srcfile = os.path.join(srcitem, first)
                return symbolLink(srcfile, destitem)
        # dest: xxyx/
        else:
            return symbolLink(srcitem, destitem)
    # src: xxx.mkv  dest: xxx/
    if isMediaFile(srcitem):
        ensureDir(destitem)
        return symbolLink(srcitem, os.path.join(destitem,
                                                tor.crossed_with.name))
    return False, '无法识别的路径组合: %s ==> %s' % (srcitem, destitem)
