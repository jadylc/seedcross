#!/bin/sh
# Seedcross startup script
# Assumes working directory is /code/seedcross (or wherever manage.py is)

# Ensure db directory exists
mkdir -p db

# Run Django migrations
python3 manage.py migrate

# Initialize settings from environment variables if any SC_* vars are set
python3 manage.py shell -c "
import os, django
django.setup()
from crseed.models import ProcessParam, TorClientSetting, DownloadClient

# Create or update download clients from SC_CLIENT_* env vars.
# Legacy single-client vars (SC_CLIENT_HOST/PORT/...) update the first client;
# indexed vars (SC_CLIENT_1_TYPE, SC_CLIENT_2_HOST, ...) add/update named clients.
legacy_keys = ['SC_CLIENT_HOST', 'SC_CLIENT_PORT', 'SC_CLIENT_USERNAME',
               'SC_CLIENT_PASSWORD', 'SC_CLIENT_TYPE']
has_legacy = any(k in os.environ for k in legacy_keys)

client_specs = []
if has_legacy:
    legacy = TorClientSetting.objects.first()
    if not legacy:
        legacy = TorClientSetting()
    for env_key, field, type_name in [
        ('SC_CLIENT_HOST', 'host', 'str'),
        ('SC_CLIENT_PORT', 'port', 'int'),
        ('SC_CLIENT_USERNAME', 'username', 'str'),
        ('SC_CLIENT_PASSWORD', 'password', 'str'),
        ('SC_CLIENT_TYPE', 'clienttype', 'str'),
    ]:
        if env_key in os.environ:
            val = os.environ[env_key]
            if type_name == 'int':
                val = int(val)
            setattr(legacy, field, val)
    legacy.save()
    if legacy.host:
        client_specs.append({
            'name': os.environ.get('SC_CLIENT_NAME', 'Default'),
            'clienttype': legacy.clienttype or 'de',
            'host': legacy.host,
            'port': legacy.port,
            'username': legacy.username or '',
            'password': legacy.password or '',
        })

indexes = sorted({int(k.split('_')[2]) for k in os.environ
                  if k.startswith('SC_CLIENT_') and len(k.split('_')) >= 4
                  and k.split('_')[2].isdigit()})
for idx in indexes:
    prefix = 'SC_CLIENT_%d_' % idx
    spec = {
        'name': os.environ.get(prefix + 'NAME', 'Client %d' % idx),
        'clienttype': os.environ.get(prefix + 'TYPE', 'qb'),
        'host': os.environ.get(prefix + 'HOST', ''),
        'port': int(os.environ.get(prefix + 'PORT', '8091')),
        'username': os.environ.get(prefix + 'USERNAME', ''),
        'password': os.environ.get(prefix + 'PASSWORD', ''),
    }
    if spec['host']:
        client_specs.append(spec)

for spec in client_specs:
    client = DownloadClient.objects.filter(name=spec['name']).first()
    if not client:
        client = DownloadClient(name=spec['name'])
    for key, val in spec.items():
        if key != 'name':
            setattr(client, key, val)
    client.save()

# Keep the legacy row pointing at the first configured client.
first_client = DownloadClient.objects.first()
if first_client:
    legacy = TorClientSetting.objects.first()
    if not legacy:
        legacy = TorClientSetting()
    legacy.clienttype = first_client.clienttype
    legacy.host = first_client.host
    legacy.port = first_client.port
    legacy.username = first_client.username
    legacy.password = first_client.password
    legacy.save()

# Create or update ProcessParam
config = ProcessParam.objects.first()
if not config:
    config = ProcessParam()

for env_key, field in [
    ('SC_JACKETT_URL', 'jackett_url'),
    ('SC_JACKETT_API_KEY', 'jackett_api_key'),
    ('SC_JACKETT_PROWLARR', 'jackett_prowlarr'),
    ('SC_TRACKERS', 'trackers'),
    ('SC_CATEGORY_INDEXERS', 'category_indexers'),
    ('SC_INDEXER_MOVIE_TV', 'indexer_movietv'),
    ('SC_INDEXER_MUSIC', 'indexer_music'),
    ('SC_INDEXER_EBOOK', 'indexer_ebook'),
    ('SC_INDEXER_AUDIO', 'indexer_audio'),
    ('SC_INDEXER_OTHER', 'indexer_other'),
    ('SC_MAP_FROM', 'map_from_path'),
    ('SC_MAP_TO', 'map_to_path'),
]:
    if env_key in os.environ:
        setattr(config, field, os.environ[env_key])

# Boolean / int fields
for env_key, field, type_name in [
    ('SC_FC_COUNT', 'fc_count', 'int'),
    ('SC_FC_INTERVAL', 'fc_interval', 'int'),
    ('SC_MAX_SIZE_DIFF', 'max_size_difference', 'int'),
    ('SC_RELOAD_INTERVAL_MIN', 'reload_interval_min', 'int'),
    ('SC_INCLUDE_CJK', 'skip_CJK', 'bool_inv'),
    ('SC_CYCLIC_RELOAD', 'cyclic_reload', 'bool'),
]:
    if env_key in os.environ:
        val = os.environ[env_key]
        if type_name == 'int':
            val = int(val)
        elif type_name == 'bool':
            val = val.lower() in ('true', '1', 'yes')
        elif type_name == 'bool_inv':
            val = val.lower() not in ('true', '1', 'yes')
        setattr(config, field, val)

config.save()
if first_client:
    legacy = TorClientSetting.objects.first()
    if legacy:
        legacy.process_param = config
        legacy.save()
print('Env-based settings initialized')
"

# Start background task processor and web server.
# Restart the background worker periodically so any C-level allocator
# fragmentation or third-party cache growth cannot accumulate indefinitely.
while true; do
    python manage.py process_tasks --duration=3600
    sleep 1
done &
python manage.py runserver 0.0.0.0:8019
