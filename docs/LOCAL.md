# On one computer, without Docker

For one person who runs GradeOrSell on their own Windows or Linux computer. Only that computer can open it.

You need Python 3.12 or newer, Node.js, Git and [PostgreSQL](https://www.postgresql.org/download/).
An installed PostgreSQL is only used for its programs: GradeOrSell makes a database server of its
own, on port 5440, and leaves others alone.

```sh
git clone https://github.com/Almogma/GradeOrSell.git
cd GradeOrSell
python scripts/local/install.py
```

It adds four buttons to VS Code ("Run and Debug") and PyCharm. The same from a terminal, with
`apps\api\.venv\Scripts\python` on Windows and `apps/api/.venv/bin/python` elsewhere:

| Button | Script | What it does |
| --- | --- | --- |
| GradeOrSell | `scripts/local/start.py` | Runs it at <http://localhost:3000>. Ctrl+C or the stop button ends it |
| GradeOrSell: back up now | `scripts/local/backup.py` | Makes a backup, also while it runs |
| GradeOrSell: restore a backup | `scripts/local/restore.py` | Shows the backups and brings one back |
| GradeOrSell: update | `scripts/local/update.py` | Makes a backup, then gets the newest version |

The first start of each version prepares the pages, which takes a minute or two. To change the
program itself and see every edit at once, run `pnpm dev` in `apps/web` instead: see
[CONTRIBUTING.md](../CONTRIBUTING.md).

The database and the photos are in the folder `.local`. **Do not delete it.**

## Backups

There is one every day that the application runs: when it starts, and once a day while it stays
open. The database of an older version is backed up before a new version changes it. The System
page shows the last one, and an alert says when they stop.

They are in the folder `GradeOrSell backups` in your home folder. The last 14 days are kept, and
one for each of the last 12 months. That is the same disk as the collection, so it does not help
when the disk breaks. To keep them on another disk or in a folder that a cloud service copies,
create a file `.env` in the folder GradeOrSell with a line like this:

```sh
GOS_LOCAL_BACKUP_FOLDER=D:\GradeOrSell backups
```

A backup holds the whole collection and is not encrypted. It has the names and prices of your
cards, and your photos.

## Restore

Stop GradeOrSell and run "restore a backup". It fills a new database first, and exchanges the two
only when all of it worked. The database from before stays, under the name that it shows. Photos
that are missing come back, and none are removed.

On another computer: install, set `GOS_LOCAL_BACKUP_FOLDER` to where the backups are, and restore.
