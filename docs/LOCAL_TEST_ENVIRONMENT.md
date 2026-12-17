# Local ERPNext + HRMS test environment

A private copy of Frappe v15.102.1, ERPNext v15.101.0 and HRMS v15.58.3 (same as live) running in Docker on this Mac.
Use it to try scripts and settings before doing them on the live server.
It has no connection to the live server.

- URL: http://localhost:8080
- Login: `Administrator` / `admin`
- Test employees (if seeded): `employee1@example.com`, `employee2@example.com`, `employee3@example.com`, password `<test-password>`

## What's in this folder

| Path | What it is |
|---|---|
| `compose.yml` | The Docker services (ERPNext, MariaDB 10.6, Redis, workers, web) |
| `apps.json` | Apps baked into the image (erpnext + hrms, pinned to the live versions) |
| `frappe_docker/` | Official frappe_docker repo, used to build the image |
| `scripts/` | Python scripts to run against the site (mounted at `/scripts`) |
| `backups/` | Drop live backups here (mounted at `/backups`) |
| `run.sh` | Runs a script from `scripts/` against the site |

## Start and stop

The Docker engine is Colima. Start it first after a reboot.

```bash
colima start
```

```bash
cd ~/Development/erpnext-test && docker compose up -d
```

```bash
cd ~/Development/erpnext-test && docker compose stop
```

```bash
colima stop
```

If you restart only the `backend` container, also restart `frontend`, or the page shows
**502 Bad Gateway** (nginx keeps the backend's old address). Fix:

```bash
cd ~/Development/erpnext-test && docker compose restart frontend
```

Data lives in Docker volumes, so it survives `stop`/`start`.
To wipe everything and start from a fresh site (deletes all test data):

```bash
cd ~/Development/erpnext-test && docker compose down -v
```

## Run a script

Put the file in `scripts/`, then:

```bash
cd ~/Development/erpnext-test && ./run.sh scripts/employee_permissions.py
```

`run.sh` connects as Administrator, the same as `bench --site frontend console`.
The script decides whether to commit (`frappe.db.commit()`); nothing is saved otherwise.

Other ways in:

```bash
docker compose exec backend bench --site frontend console
```

```bash
docker compose exec backend bench --site frontend mariadb
```

## Server Scripts vs. this folder's scripts

Server Scripts are turned on for this test site (`server_script_enabled` = 1).
Server Scripts run in a restricted sandbox: `import` statements and functions like
`add_permission` are not allowed. Scripts like `employee_permissions.py` must run
through `./run.sh` here, or through `bench console` on a real server.

## Undo a script

There are two ways to undo, and both were tested here: apply, then undo, gave back exactly the same permissions as before.

### A. Snapshot and restore (test site, undoes everything)

```bash
cd ~/Development/erpnext-test && ./snapshot.sh
```

Run your script, then, to go back to the newest snapshot:

```bash
cd ~/Development/erpnext-test && ./restore.sh
```

This rewinds the whole database, so anything else done after the snapshot is lost too.

### B. Rollback script (test site or live, undoes only the permission script)

`scripts/employee_permissions_fixed.py` saves an undo file each time it really applies
(`<site>/private/permission_undo/employee_permissions_<time>.json`). It records the
Custom DocPerm rows of every doctype it touches, the User Permissions it creates, the users it
gives the Employee role to, and their old default workspace.
`scripts/employee_permissions_rollback.py` reads the newest undo file and puts all of that back.

1. Dry run first (`DRY_RUN = True` in the file):

```bash
cd ~/Development/erpnext-test && ./run.sh scripts/employee_permissions_rollback.py
```

2. Set `DRY_RUN = False` in the file and run the same command again.

On live, paste the same file into `bench --site <your-site> console` (dry run first, then with
`DRY_RUN = False`). The original script (`employee_permissions.py`) does not save an undo file,
so only runs of the fixed version can be rolled back this way.

On live, also take a backup right before running anything, as a last resort:
`bench --site <your-site> backup`.

## Load a copy of live data

1. On live, take a backup (`bench --site <site> backup --with-files`, or System Settings > Backups).
2. Copy the `*-database.sql.gz` (and the files tarballs, optional) into `~/Development/erpnext-test/backups/`.
3. Restore it into the test site:

```bash
docker compose exec backend bench --site frontend --force restore /backups/<file>-database.sql.gz --db-root-username root --db-root-password admin
```

```bash
docker compose exec backend bench --site frontend migrate
```

4. Live outgoing email settings come along with the backup. Turn email off on the test site so it never mails real people:

```bash
docker compose exec backend bench --site frontend set-config mute_emails 1
```

The live Administrator password also comes along; reset it with
`docker compose exec backend bench --site frontend set-admin-password admin`.

The live server must run the same major version (v15) for the restore to work.

## Rebuild the image (e.g. after live is upgraded: change the tags in apps.json and FRAPPE_BRANCH)

```bash
cd ~/Development/erpnext-test/frappe_docker && docker buildx build --load --build-arg=BASE_TAG=version-15 --build-arg=FRAPPE_BRANCH=v15.102.1 --secret=id=apps_json,src=../apps.json --tag=erpnext-hrms:15 --file=../Containerfile.pinned .
```

```bash
cd ~/Development/erpnext-test && docker compose up -d && docker compose exec backend bench --site frontend migrate
```
