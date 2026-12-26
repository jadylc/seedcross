from background_task import background
from background_task.models import Task
from django.db import models
from django.db.models.functions import Concat
from django.db.models import Value
from crseed.models import ProcessLog
from crseed.CrossSeedAutoDL import iterTorrents, checkTaskCanclled, test_download_result
from .torclient import getDownloadClient
from django.utils import timezone
import gc
import time


def disable_sql_query_logging():
    """Turn off Django SQL query recording for this (background) process.

    With DEBUG=True, Django stores every SQL query + params + backtrace in
    connection.queries_log and only clears it on HTTP request start. A long-
    running process_tasks worker issues millions of queries and would grow
    unbounded in memory (multi-GB RSS). This disables recording on all current
    and future DB connections.
    """
    from django.db import connections
    for conn in connections.all():
        conn.force_debug_cursor = False
        if hasattr(conn, 'queries_log'):
            conn.queries_log.clear()
    # Persist across connections opened later by the signal receiver
    try:
        from django.db.backends.signals import connection_created

        def _on_connection_created(sender, connection, **kwargs):
            connection.force_debug_cursor = False

        connection_created.connect(_on_connection_created, weak=False)
    except Exception:
        pass


class SeedLog():
    def __init__(self, log_object, client_name=''):
        self.log_object = log_object
        self.client_name = client_name
        self.client_error_abort = 0
        self._tick = 0

    def message(self, str, error_abort=0):
        self._hygiene()
        prefix = '[{}] '.format(self.client_name) if self.client_name else ''
        text = prefix + str + '\n'
        # Atomic append in DB avoids refreshing/saving the whole TEXT field,
        # which shrinks query memory footprint and avoids races.
        ProcessLog.objects.filter(pk=self.log_object.pk).update(
            log_message=Concat(models.F('log_message'), Value(text)),
            live=True,
            error_abort=models.F('error_abort') + 1 if error_abort > 0 else models.F('error_abort'),
        )
        if error_abort > 0:
            self.client_error_abort += 1

    def _hygiene(self):
        """Periodically release allocator arenas to keep RSS bounded."""
        self._tick += 1
        if self._tick % 50 != 0:
            return
        gc.collect()
        try:
            import ctypes
            libc = ctypes.CDLL(None)
            if hasattr(libc, 'malloc_trim'):
                libc.malloc_trim(0)
        except Exception:
            pass
        try:
            from django.db import connections
            for conn in connections.all():
                if hasattr(conn, 'queries_log'):
                    conn.queries_log.clear()
        except Exception:
            pass

    def status(self,
               flow_limit=-1,
               total_in_client=-1,
               progress=-1,
               query_count=-1,
               match_count=-1):
        fields = {'client_name': self.client_name, 'live': True}
        if flow_limit >= 0:
            fields['flow_limit'] = flow_limit
        if total_in_client >= 0:
            fields['total_in_client'] = total_in_client
        if progress >= 0:
            fields['progress'] = progress
        if query_count >= 0:
            fields['query_count'] = query_count
        if match_count >= 0:
            fields['match_count'] = match_count
        ProcessLog.objects.filter(pk=self.log_object.pk).update(**fields)

    def inc(self, download_count=-1, match_count=-1):
        fields = {'live': True}
        if match_count > 0:
            fields['match_count'] = models.F('match_count') + match_count
        if download_count > 0:
            fields['download_count'] = models.F('download_count') + download_count
        ProcessLog.objects.filter(pk=self.log_object.pk).update(**fields)

    def canceled(self):
        self.log_object.refresh_from_db()
        return not self.log_object.live

    def abort(self):
        return self.client_error_abort > 0

    def finish(self):
        ProcessLog.objects.filter(pk=self.log_object.pk).update(live=False)


@background(schedule=0)
def backgroundCrossSeedTask():
    disable_sql_query_logging()
    from . import views as crview
    param = crview.getConfig()
    clients = crview.getClients()

    # Always create a fresh ProcessLog for each run. Reusing the last row
    # (which may be from a previous finished/mid-update session) makes the
    # progress panel show stale zeros while the task is actually running.
    logobj = ProcessLog.objects.create(live=True)
    log = SeedLog(logobj)
    if checkTaskCanclled():
        log.finish()
        return

    s = 'Starting at:' + timezone.localtime(timezone.now()).strftime("%m/%d/%Y, %H:%M:%S")
    log.message(s)
    print(s)
    if not clients:
        log.message('No enabled download clients configured.')
        log.message('Finished of this session')
        log.finish()
        return

    log.message('Configured clients: ' + ', '.join(c.display_name() for c in clients))

    for client_setting in clients:
        if checkTaskCanclled():
            break
        client_log = SeedLog(logobj, client_name=client_setting.name)
        client_log.status(flow_limit=0, total_in_client=0, progress=0,
                          query_count=0, match_count=0)
        client_log.message('Connecting: ' + client_setting.display_name())
        dlclient = getDownloadClient(client_setting, client_log)
        if not dlclient:
            client_log.message('Unsupported client type: ' + client_setting.clienttype)
            continue
        try:
            c = dlclient.connect()
            if c:
                iterTorrents(dlclient, param, client_log, client_setting)
            else:
                client_log.message('Connect failed: ' + client_setting.display_name())
        except Exception as e:
            client_log.message('ERROR: Exception while processing client: ' + repr(e),
                               error_abort=1)
        finally:
            client_log.status(total_in_client=0, progress=0, query_count=0)

    log.message('Finished of this session')
    # time.sleep(5)
    log.finish()


def startCrossSeedRoutine():
    print('Clear old tasks and start...')
    killAllBackgroupTasks()

    from . import views as crview
    if not crview.validSettings():
        print('config not ready...')
        return

    loadtask = crview.getConfig()
    if loadtask.cyclic_reload:
        if loadtask.reload_interval_min > 1:
            crview.StartTask()
            vname = "proceed_cross_seed"
            interval = loadtask.reload_interval_min * 60
            backgroundCrossSeedTask(repeat=interval, verbose_name=vname)
        else:
            print('interval should > 1')

    return


def killAllBackgroupTasks():
    Task.objects.all().delete()


def checkTaskExists(task_vname):
    tasks = Task.objects.filter(verbose_name=task_vname)
    return len(tasks) > 0
