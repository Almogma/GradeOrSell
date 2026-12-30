# On one computer, without Docker

For one person who runs GradeOrSell on their own Windows or Linux computer. Only that computer can
open it, and your own phone if you allow it.

You need Python 3.12 or newer, Node.js, Git and [PostgreSQL](https://www.postgresql.org/download/).
An installed PostgreSQL is only used for its programs: GradeOrSell makes a database server of its
own, on port 5440, and leaves others alone.

```sh
git clone https://github.com/Almogma/GradeOrSell.git
cd GradeOrSell
python scripts/local/install.py
```

It adds six buttons to VS Code ("Run and Debug") and PyCharm. The same from a terminal, with
`apps\api\.venv\Scripts\python` on Windows and `apps/api/.venv/bin/python` elsewhere:

| Button | Script | What it does |
| --- | --- | --- |
| GradeOrSell | `scripts/local/start.py` | Runs it at <http://localhost:3000>. Ctrl+C or the stop button ends it |
| GradeOrSell: back up now | `scripts/local/backup.py` | Makes a backup, also while it runs |
| GradeOrSell: restore a backup | `scripts/local/restore.py` | Shows the backups and brings one back |
| GradeOrSell: update | `scripts/local/update.py` | Makes a backup, then gets the newest version |
| GradeOrSell: open on the phone | `scripts/local/phone.py` | Lets your own phone in: see below |
| GradeOrSell: move to a server | `scripts/local/move.py` | Sends the collection to [your own server](DEPLOYMENT.md#moving-from-your-own-computer) |

The first start of each version prepares the pages, which takes a minute or two. To change the
program itself and see every edit at once, run `pnpm dev` in `apps/web` instead: see
[CONTRIBUTING.md](../CONTRIBUTING.md).

The database, the photos and the log files (`logs`) are in the folder `.local`. **Do not delete it.**

## On your phone

[Tailscale](https://tailscale.com/download) connects your own devices in a private network. It works
from anywhere, as long as the computer is on and GradeOrSell runs.

1. Install Tailscale on the computer and on the phone, and sign in to the same account on both.
2. Run "open on the phone". The first time, Tailscale can
   show a link to allow HTTPS for your network. Open it, allow it, and run the script again if it
   stopped.
3. Start GradeOrSell again. It shows the address for the phone, such as
   `https://my-pc.tail1a2b.ts.net`.
4. Open that address in the phone's browser and sign in. The camera works there, because the address
   uses HTTPS. "Add to Home Screen" in the browser gives it an icon.

Only devices in your Tailscale network can open it, and those of people with whom you share this
computer in Tailscale. Never use `tailscale funnel` for it: that opens it to everybody. HTTPS
certificates are listed publicly, so the names of the computer and the network can be seen, but not
opened. The address is kept in the file `.env`, which is not part of the repository.

`scripts/local/phone.py --off` takes the address away again.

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
