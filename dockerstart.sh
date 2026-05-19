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
from crseed.models import ProcessParam, TorClientSetting

# Create or update TorClientSetting
client = TorClientSetting.objects.first()
if not client:
    client = TorClientSetting()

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
        setattr(client, field, val)
client.save()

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
print('Env-based settings initialized')
"

# Start background task processor and web server
python manage.py process_tasks &
python manage.py runserver 0.0.0.0:8019
