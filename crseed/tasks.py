from background_task import background
from background_task.models import Task
from crseed.models import ProcessLog
from crseed.CrossSeedAutoDL import iterTorrents, checkTaskCanclled, test_download_result
from .torclient import getDownloadClient
from django.utils import timezone
import time


class SeedLog():
    def __init__(self, log_object, client_name=''):
        self.log_object = log_object
        self.client_name = client_name
        self.client_error_abort = 0

    def message(self, str, error_abort=0):
        self.log_object.refresh_from_db()
        prefix = '[{}] '.format(self.client_name) if self.client_name else ''
        self.log_object.log_message += prefix + str + '\n'
        # Keep the progress panel visible whenever a task writes log output,
        # even if the ProcessLog row was created outside StartTask().
        self.log_object.live = True

        if error_abort > 0:
            self.log_object.error_abort += 1
            self.client_error_abort += 1
        self.log_object.save()

    def status(self,
               flow_limit=-1,
               total_in_client=-1,
               progress=-1,
               query_count=-1,
               match_count=-1):
        self.log_object.refresh_from_db()
        self.log_object.client_name = self.client_name
        self.log_object.live = True
        if flow_limit >= 0:
            self.log_object.flow_limit = flow_limit
        if total_in_client >= 0:
            self.log_object.total_in_client = total_in_client
        if progress >= 0:
            self.log_object.progress = progress
        if query_count >= 0:
            self.log_object.query_count = query_count
        if match_count >= 0:
            self.log_object.match_count = match_count
        self.log_object.save()

    def inc(self, download_count=-1, match_count=-1):
        self.log_object.refresh_from_db()
        self.log_object.live = True
        if match_count > 0:
            self.log_object.match_count += match_count
        if download_count > 0:
            self.log_object.download_count += download_count
        self.log_object.save()

    def canceled(self):
        self.log_object.refresh_from_db()
        return not self.log_object.live

    def abort(self):
        return self.client_error_abort > 0

    def finish(self):
        self.log_object.live = False
        self.log_object.save()


@background(schedule=0)
def backgroundCrossSeedTask():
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
