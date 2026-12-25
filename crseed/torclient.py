import base64
from datetime import datetime
import glob, os
import qbittorrentapi
import transmission_rpc
import deluge_client
import logging
import pytz
import time
import re
import urllib.parse
from abc import abstractmethod, ABCMeta

logger = logging.getLogger(__name__)


MAX_RETRIES = 5
def getDownloadClient(scsetting, log=None):
    if scsetting.clienttype == 'qb':
        scobj = QbDownloadClient(scsetting, log)
    elif scsetting.clienttype == 'tr':
        scobj = TrDownloadClient(scsetting, log)
    elif scsetting.clienttype == 'de':
        scobj = DeDownloadClient(scsetting, log)
    else:
        return None
    scobj.client_name = getattr(scsetting, 'name', '')
    return scobj


class DownloadClientBase(metaclass=ABCMeta):
    def __init__(self, scsetting, log=None):
        self.scsetting = scsetting
        self.logger = log

    @abstractmethod
    def connect(self):
        pass

    def log(self, msg):
        if self.logger:
            self.logger.message(msg)
        else:
            logger.debug(msg)


class TrDownloadClient(DownloadClientBase):
    def __init__(self, scsetting, log=None):
        self.scsetting = scsetting
        self.trClient = None
        self.logger = log

    def connect(self):
        self.trClient = None
        try:
            self.trClient = transmission_rpc.Client(
                host=self.scsetting.host,
                port=self.scsetting.port,
                username=self.scsetting.username,
                password=self.scsetting.password)
        except transmission_rpc.error.TransmissionError as e:
            self.log("TransmissionError: check settings")
            return None

        return self.trClient

    def mkSeedTor(self, trTor):
        if not trTor:
            return None
        st = SeedingTorrent(
            torrent_hash=trTor.hashString,
            name=trTor.name,
            size=trTor.total_size,
            tracker=self.abbrevTracker(trTor.fields['trackers'][0]['announce']),
            added_date=trTor.added_date,
            status=trTor.status,
            save_path=trTor.download_dir,
        )
        return st

    def abbrevTracker(self, trackerstr):
        if len(trackerstr) < 2:
            return ''
        hostnameList = urllib.parse.urlparse(trackerstr).netloc.split('.')
        if len(hostnameList) == 2:
            abbrev = hostnameList[0]
        elif len(hostnameList) == 3:
            abbrev = hostnameList[1]
        else:
            abbrev = ''
        return abbrev

    # def abbrevTracker(self, trackerJson):
    #     hostnameList = urllib.parse.urlparse(
    #         trackerJson["announce"]).netloc.split('.')
    #     if len(hostnameList) == 2:
    #         abbrev = hostnameList[0]
    #     elif len(hostnameList) == 3:
    #         abbrev = hostnameList[1]
    #     else:
    #         abbrev = ''
    #     return abbrev

    def loadTorrents(self):
        self.trClient = self.connect()
        if not self.trClient:
            return []
        torList = self.trClient.get_torrents(arguments=[
            'id', 'name', 'hashString', 'downloadDir', 'totalSize', 'trackers',
            'addedDate', 'status'
        ])
        activeList = []
        for trTor in torList:
            st = self.mkSeedTor(trTor)
            activeList.append(st)
        return activeList

    def getTorrentFiles(self, tor_hash):
        """Return expected relative file paths for a torrent in Transmission."""
        if not self.trClient:
            self.connect()
        if not self.trClient:
            return []
        try:
            trTor = self.trClient.get_torrent(
                tor_hash,
                arguments=['id', 'name', 'hashString', 'downloadDir',
                           'files', 'priorities', 'wanted'])
        except Exception as e:
            self.log('Failed to get torrent files: ' + repr(e))
            return []
        return [f.name for f in trTor.get_files()]

    def removeTorrentKeepData(self, tor_hash):
        """Remove a torrent from Transmission without deleting local data."""
        if not self.trClient:
            self.connect()
        if not self.trClient:
            return False
        try:
            self.trClient.remove_torrent(tor_hash, delete_data=False)
            return True
        except Exception as e:
            self.log('Failed to remove torrent: ' + repr(e))
            return False

    def addTorrentUrl(self, tor_url, download_location, tor_title, indexer):
        if not self.trClient:
            self.connect()
        newtor = None
        if self.trClient:
            try:
                newtor = self.trClient.add_torrent(
                    tor_url, paused=True, download_dir=download_location)
            except Exception as e:
                self.log('Torrent not added. Torrent already in session..')
                return None

        return self.getTorrent(newtor.hashString)

    def getTorrent(self, tor_hash):
        try:
            logger.info('Double checking that the torrent was added.')
            trTor = self.trClient.get_torrent(tor_hash,
                                              arguments=[
                                                  'id', 'name', 'hashString',
                                                  'downloadDir', 'totalSize',
                                                  'trackers', 'addedDate',
                                                  'status'
                                              ])

        except Exception as e:
            self.log('Torrent was not added! maybe exists.')
            return None
        else:
            if trTor:
                self.log('Torrent added!')
                st = self.mkSeedTor(trTor)
                return st
            else:
                self.log('Torrent not added! Maybe exists.')
                return None


class QbDownloadClient(DownloadClientBase):
    def __init__(self, scsetting, log=None):
        self.scsetting = scsetting
        self.qbClient = None
        self.logger = log

    def connect(self):
        self.qbClient = qbittorrentapi.Client(
            host=self.scsetting.host,
            port=self.scsetting.port,
            username=self.scsetting.username,
            password=self.scsetting.password,
            #   VERIFY_WEBUI_CERTIFICATE = False,
        )
        try:
            self.qbClient.auth_log_in()
        except Exception as ex:
            self.log('There was an error during auth_log_in: ' + repr(ex))
            return None

        return self.qbClient


    # def abbrevTracker(self, trackerstr):
    #     hostnameList = urllib.parse.urlparse(trackerstr).netloc.split('.')
    #     if len(hostnameList) == 2:
    #         abbrev = hostnameList[0]
    #     elif len(hostnameList) == 3:
    #         abbrev = hostnameList[1]
    #     else:
    #         abbrev = ''
    #     return abbrev

    def abbrevTracker(self, trackerstr):
        if len(trackerstr) < 2:
            return ''
        hostnameList = urllib.parse.urlparse(trackerstr).netloc.split('.')
        if len(hostnameList) == 2:
            abbrev = hostnameList[0]
        elif len(hostnameList) == 3:
            abbrev = hostnameList[1]
        else:
            abbrev = ''
        return abbrev

    def mkSeedTor(self, tor):
        ltr = 3 if len(tor.trackers) >= 4 else (len(tor.trackers) -1)
        if len(tor.trackers) < 4:
            print("The Trackers", tor.trackers)
        if ltr > 0:
            trackerstr = tor.tracker if len(tor.tracker)>1 else tor.trackers[ltr]["url"]
        else:
            print("No tracker string")
            trackerstr = 'unknow'
        st = SeedingTorrent(
            torrent_hash=tor.hash,
            name=tor.name,
            size=tor.size,
            tracker=self.abbrevTracker(trackerstr),
            added_date=datetime.utcfromtimestamp(
                tor.added_on).replace(tzinfo=pytz.utc),
            status=tor.state,
            save_path=tor.save_path,
        )
        return st

    def loadTorrents(self):
        if not self.qbClient:
            self.connect()
        if not self.qbClient:
            return []

        torList = self.qbClient.torrents_info()
        activeList = []
        for qbTor in torList:
            st = self.mkSeedTor(qbTor)
            activeList.append(st)
        return activeList

    def cutExt(self, torName):
        if not torName:
            return ''
        tortup = os.path.splitext(torName)
        torext = tortup[1].lower()
        if re.match(r'\.[0-9a-z]{2,8}$', torext, flags=re.I):
            return tortup[0].strip()
        else:
            return torName

    def normalizeTorTitle(self, torTitle):
        torTitle = self.cutExt(torTitle)
        return re.sub(r'\.', ' ', torTitle)

    def _find_existing_torrent(self, tor_title=None, indexer=None):
        """Look up a torrent that may already exist in qBittorrent.

        qBittorrent rejects a duplicate add, but the target torrent may already
        be present from an earlier cross-seed run (e.g. after search history was
        cleared) or because the user already seeds it.  Matching is done by the
        SeedCross tag first, then by exact title against any torrent already
        in the client.
        """
        try:
            # 1. Torrents previously tagged by SeedCross
            tagged = self.qbClient.torrents_info(status_filter='all', tag='seedcross')
            for tor in tagged:
                if tor_title and tor.name == tor_title:
                    return tor
                if indexer:
                    tor_tags = [t.strip() for t in (tor.tags or '').split(',')]
                    if indexer in tor_tags and not tor_title:
                        return tor
            # 2. Exact name match against any torrent already in the client
            if tor_title:
                for tor in self.qbClient.torrents_info(status_filter='all'):
                    if tor.name == tor_title:
                        return tor
        except Exception as e:
            self.log('Failed to check existing torrents in qbit: ' + repr(e))
        return None

    def findJustAdded(self, timestamp, torcount):
        anotherQbClient = qbittorrentapi.Client(
            host=self.scsetting.host,
            port=self.scsetting.port,
            username=self.scsetting.username,
            password=self.scsetting.password,
            #   VERIFY_WEBUI_CERTIFICATE = False,
        )
        anotherQbClient.auth_log_in()
        retrycount = 0
        torList = []
        while (len(torList) < 1) and (retrycount < MAX_RETRIES):
            time.sleep(5)
            torList = anotherQbClient.torrents_info(status_filter='all', category=timestamp)
            self.log('Waiting for qbit to add the torrent, retrying...'+str(retrycount))
            retrycount += 1
        if retrycount >= MAX_RETRIES:
            self.log('Retry count exceeded, torrent added but not found in qbit..')
            return None

        if torList:
            self.log('Added and found in qbit: '+torList[0].name)
            anotherQbClient.torrents_remove_categories(categories=timestamp)
            return torList[0]
        else:
            self.log('Added but not found in qbit.')
            anotherQbClient.torrents_remove_categories(categories=timestamp)
            return None

    def addTorrentUrl(self, tor_url, download_location, tor_title, indexer):
        if not self.qbClient:
            self.connect()
        st = None
        if self.qbClient:
            try:
                torcount = self.qbClient.torrents_count()
                timestamp = str(int(time.time()))
                # If the downloader already contains this release, return the
                # existing torrent so the caller can skip recording it instead
                # of treating the duplicate-add failure as a new download.
                existing = self._find_existing_torrent(
                    tor_title=tor_title, indexer=indexer)
                if existing:
                    self.log('Torrent already exists in qbit: ' + existing.name)
                    return self.mkSeedTor(existing)
                result = self.qbClient.torrents_add(
                    urls=tor_url,
                    is_paused=True,
                    save_path=download_location,
                    use_auto_torrent_management=False,
                    category=timestamp,
                    download_path=download_location,
                    skip_checking=True,
                    tags="seedcross," + indexer,
                    autoTMM=False)

                added_ok = False
                if isinstance(result, str):
                    added_ok = 'OK' in result.upper()
                elif isinstance(result, dict):
                    # qBittorrent Web API 2.14+ returns structured add metadata
                    added_ok = bool(result.get('success_count'))
                    if not added_ok:
                        failed = result.get('failures') or []
                        self.log('Torrent add failed: ' + repr(failed)[:200])
                else:
                    added_ok = bool(result)
                if added_ok:
                    time.sleep(15)
                    qbTor = self.findJustAdded(timestamp, torcount)
                    if qbTor:
                        st = self.mkSeedTor(qbTor)
                    else:
                        # Do not fabricate a temporary SeedingTorrent with an
                        # empty hash: qBittorrent often accepts duplicate adds
                        # with "Ok." without actually adding anything, and
                        # recording such a phantom item pollutes the crossed
                        # torrent list with already-present releases.
                        self.log('Torrent not found in qbit, skipped: ' + tor_title)
                else:
                    self.log('Torrent not added! something wrong with qb connection ...')
            except Exception as e:
                self.log('Torrent not added! Torrent already in session.')
                return None

        return st

    def getTorrent(self, tor_hash):
        try:
            logger.info('Double checking that the torrent was added.')
            qbTor = self.qbClient.torrents_info(torrent_hashes=tor_hash)
        except Exception as e:
            logger.warn('Torrent was not added! ')
            return None
        else:
            if qbTor:
                self.log('Torrent added!')
                st = self.mkSeedTor(qbTor)
                return st
            else:
                self.log('Torrent not added! Maybe exists.')
                return None


class DeDownloadClient(DownloadClientBase):
    def __init__(self, scsetting, log=None):
        self.scsetting = scsetting
        self.deClient = None
        self.logger = log

    def connect(self):
        if self.scsetting is None:
            return None

        self.log('Connecting to ' + self.scsetting.host + ':' + str(self.scsetting.port))
        try:
            self.deClient = deluge_client.DelugeRPCClient(
                self.scsetting.host, int(self.scsetting.port),
                self.scsetting.username, self.scsetting.password)
        except Exception as e:
            self.log('Could not create DelugeRPCClient Object...')
            return None
        else:
            try:
                self.deClient.connect()
            except Exception as e:
                self.log('Could not connect to Deluge ' + self.scsetting.host)
            else:
                return self.deClient

    def mkSeedTor(self, deTor):
        savePath = deTor[b'download_path'].decode("utf-8") if hasattr(deTor, 'download_path') else deTor[b'save_path'].decode("utf-8")
        # savePath = deTor[b'save_path'].decode("utf-8")
        st = SeedingTorrent(
            torrent_hash=deTor[b'hash'].decode("utf-8"),
            name=deTor[b'name'].decode("utf-8"),
            size=deTor[b'total_size'],
            tracker=self.abbrevTracker(deTor[b'tracker_host'].decode("utf-8")),
            added_date=datetime.utcfromtimestamp(
                deTor[b'time_added']).replace(tzinfo=pytz.utc),
            status=deTor[b'state'].decode("utf-8"),
            save_path=savePath,
        )
        return st

    def getTorrent(self, tor_hash):
        try:
            self.log('Double checking that the torrent was added.')

            # deTor1 = self.get_torrent(tor_hash)
            deTor = self.deClient.call('core.get_torrent_status', tor_hash, [
                'name', 'hash', 'download_location', 'save_path', 'total_size',
                'tracker_host', 'time_added', 'state'
            ])

        except Exception as e:
            self.log('Torrent was not added, Torrent already in session')
            return None
        else:
            if deTor:
                self.log('Torrent added!')
                st = self.mkSeedTor(deTor)
                return st
            else:
                self.log('Torrent was not added! maybe exists.')
                return None

    def addTorrentUrl(self, tor_url, download_location, tor_title, indexer):
        if not self.deClient:
            self.connect()
        torhash = None
        if self.deClient:
            t_options = {}
            t_options['add_paused'] = True
            t_options['save_path'] = download_location
            t_options['download_location'] = download_location
            try:
                torid = self.deClient.call('core.add_torrent_url', tor_url,
                                           t_options)
                torhash = torid.decode("utf-8")

            except Exception as e:
                self.log('Torrent not added, Torrent already in session.')
                return None

        return self.getTorrent(torhash)

    def add_torrent_file(self, filepath, download_location):
        if not self.deClient:
            self.connect()
        torrent_id = False

        if self.deClient:
            # logger.info('Checking if Torrent Exists!')

            torrentcontent = open(filepath, 'rb').read()
            # Deluge expects a lower case hash
            #            hash = str.lower(self.get_the_hash(filepath))

            #            logger.debug('Torrent Hash (load_torrent): "' + hash + '"')
            self.log('FileName (load_torrent): ' + str(os.path.basename(filepath)))

            t_options = {}
            t_options['add_paused'] = True
            t_options['save_path'] = download_location
            t_options['download_location'] = download_location
            try:
                torrent_id = self.deClient.call(
                    'core.add_torrent_file', str(os.path.basename(filepath)),
                    base64.encodestring(torrentcontent), t_options)
            except Exception as e:
                self.log('Torrent not added, Torrent already in session.')
                return None

        return self.getTorrent(torrent_id)

    def find_torrent(self, hash):
        logger.debug('Finding Torrent hash: ' + hash)
        torrent_info = self.getTorrent(hash)
        if torrent_info:
            return True
        else:
            return False

    def abbrevTracker(self, trackerHost):
        if len(trackerHost) < 2:
            return ''
        hostnameList = trackerHost.split('.')
        if len(hostnameList) == 2:
            abbrev = hostnameList[0]
        elif len(hostnameList) == 3:
            abbrev = hostnameList[1]
        else:
            abbrev = ''
        return abbrev

    def loadTorrents(self):
        if not self.deClient:
            self.connect()
        if not self.deClient:
            return []
        torList = self.deClient.call(
            'core.get_torrents_status', {"state": "Seeding"}, [
                'name', 'hash', 'download_location', 'save_path', 'total_size',
                'tracker_host', 'time_added', 'state'
            ])
        activeList = []
        for deTor in torList.values():
            st = self.mkSeedTor(deTor)
            activeList.append(st)
        return activeList


class SeedingTorrent(object):
    def __init__(self, torrent_hash, name, size, tracker, added_date, status,
                 save_path):
        self.torrent_hash = torrent_hash
        self.name = name
        self.size = size
        self.tracker = tracker
        self.added_date = added_date
        self.status = status
        self.save_path = save_path
