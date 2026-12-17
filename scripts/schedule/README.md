# Weekday NAV Refresh Scheduler

The scheduler incrementally fetches all configured schemes from mfapi.in, appends only new NAV dates, and rebuilds `data/raw/live_nav_all.csv`. Both schedules run at **8:00 PM local time, Monday through Friday**, and pass `--run-etl` so the ETL pipeline runs after a full or partial refresh.

## Linux/macOS: cron

1. Ensure dependencies are installed in the project's `venv`.
2. From the project root, create the log directory:

   ```sh
   mkdir -p logs
   ```

3. Open `scripts/schedule/crontab.txt` and replace every `/path/to/mf-analytics` placeholder with the project's absolute path.
4. Install the entry:

   ```sh
   crontab -e
   ```

   Paste the uncommented cron entry, save, and verify it with `crontab -l`.

For a one-time manual cron test, run the same Python command directly before waiting for the next scheduled run.

## Windows: Task Scheduler

The PowerShell script creates a task named `Ratnesh_BluestockMF_NavRefresh`. It expects the virtual environment at `venv\Scripts\python.exe` and uses the project root as the working directory.

From the project root, inspect the configuration without changing the system:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\schedule\register_windows_task.ps1
```

This dry run is the default. Explicitly pass `-Register` to create or replace the task:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\schedule\register_windows_task.ps1 -Register
```

Registration uses the current user's context and may require appropriate Windows permissions.

## Manual execution and testing

Run during a weekday without ETL:

```sh
python scripts/scheduled_nav_refresh.py
```

Run and then execute the ETL pipeline:

```sh
python scripts/scheduled_nav_refresh.py --run-etl
```

Bypass the Saturday/Sunday guard:

```sh
python scripts/scheduled_nav_refresh.py --force --run-etl
```

The default maximum is three fetch attempts per scheme. Override it, or redirect output data and logs for isolated testing, with:

```sh
python scripts/scheduled_nav_refresh.py --retries 3 --raw-dir /tmp/nav-test/raw --log-file /tmp/nav-test/refresh.log
```

Without `--force`, a Saturday/Sunday invocation performs no fetches and exits successfully.

## Logs

- Scheduler log: `logs/scheduled_nav_refresh.log`
- Rotation: 1,048,576 bytes per file, with five backups
- Cron stdout/stderr log: `logs/cron_nav.log`

Windows Task Scheduler and manual runs write scheduler details to the rotating scheduler log. Cron additionally captures Python and ETL console output in `cron_nav.log`.

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | Every scheme succeeded, or the run was skipped by the weekend guard. |
| `1` | Partial refresh: at least one scheme succeeded and at least one failed; a successful ETL run does not change this status. |
| `2` | Every scheme failed, rebuilding `live_nav_all.csv` failed, or a requested ETL run failed. |

