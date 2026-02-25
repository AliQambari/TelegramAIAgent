#!/bin/sh
set -eu

DATA_DIR="${DATA_DIR:-/data}"
mkdir -p "$DATA_DIR"

link_db() {
    db_name="$1"
    data_path="$DATA_DIR/$db_name"
    app_path="/app/$db_name"

    if [ ! -f "$data_path" ]; then
        touch "$data_path"
    fi

    ln -sf "$data_path" "$app_path"
}

link_db "bot_memory.db"
link_db "channel_schedules.db"
link_db "scheduled_tasks.db"

exec python main.py
