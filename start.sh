#!/bin/sh
#cd /code/seedcross
# Restart the background worker periodically so any C-level allocator
# fragmentation or third-party cache growth cannot accumulate indefinitely.
while true; do
    python manage.py process_tasks --duration=3600
    sleep 1
done &
python manage.py runserver 0.0.0.0:8019