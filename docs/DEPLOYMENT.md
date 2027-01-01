# Deployment

## Environments

| Environment | How | Differences |
| --- | --- | --- |
| Trial | GitHub Codespaces | HTTPS, development passwords, open only to the owner of the codespace |
| Local | [`scripts/local`](LOCAL.md), without Docker | HTTP, development passwords, reachable only from the same computer, daily backups |
| Development | `docker compose up` or the processes directly | HTTP, development passwords |
| Test | CI | Separate database, wiped by tests |
| Staging | Production files with `GOS_ENVIRONMENT=staging` | Its own server, domain and secrets |
| Production | Below | HTTPS required; refuses development passwords and privileged database roles |

All settings are environment variables: see [`.env.example`](../.env.example) and
`apps/api/src/gradeorsell/core/config.py`.

## Try it without a server

[Open the repository in GitHub Codespaces](https://codespaces.new/Almogma/GradeOrSell) and
choose "Create codespace". GitHub starts a private computer and builds the application there.
When the terminal shows the address, open it and create the first account. Any
device that is signed in to the same GitHub account can open it, a phone included. In the
list of ports, leave port 8080 private: the passwords inside are the development ones.

It is for trying, not for keeping: GitHub pauses a codespace that is not used, and later
deletes it with everything in it. Export your collection before that. To continue, start the
same codespace from [the list](https://github.com/codespaces) instead of creating another.

Estimated prices are on here, from sources for personal use only: see [Prices](#prices). To
turn them off, run `GOS_PRICE_PROVIDERS= docker compose up --detach` in the terminal. Sales of
graded cards are on too, and `GOS_GRADED_SALES=` turns those off.

## One server

Start with 2 vCPU, 4 GB of memory and 40 GB of disk, running a current Ubuntu or Debian, on
an Intel, AMD or ARM processor. See [Measured load](#measured-load) for what that carries.
Point the domain's DNS at the server's IPv4 address. A free name works too, for example from
[DuckDNS](https://www.duckdns.org): whoever runs that service then controls where the name
leads. Then, on the server:

```sh
curl -fsSLO https://raw.githubusercontent.com/Almogma/GradeOrSell/main/scripts/install-server.sh
sudo bash install-server.sh
```

The [script](../scripts/install-server.sh) asks for the domain and your account. It installs
Docker, a firewall, limits on sign-in attempts to the server and automatic security updates,
creates the secrets on the server, and starts the application from `/opt/gradeorsell`. If it
is interrupted, run it again. Registration in the browser stays closed: further accounts come
from `gos exec api python -m gradeorsell.cli create-user you@example.com --name "You"`.

`gos` is a command that the script adds: Docker Compose with the production files.

Caddy obtains and renews the HTTPS certificate by itself. Database passwords are set
when the volume is first created; changing them later also needs `ALTER ROLE`.

Browsers open the live camera of the card scanner only over HTTPS or on `localhost`.
Over plain HTTP, scanning still works by choosing a photo.

## Moving from your own computer

A collection that is in the [local installation](LOCAL.md) moves with its account, cards, sales,
prices and photos. Answer yes when the install script asks whether the account comes from your
computer. Then, on that computer, stop GradeOrSell, get the newest version with "GradeOrSell: update",
and run "GradeOrSell: move to a server", or:

```sh
apps\api\.venv\Scripts\python scripts\local\move.py 203.0.113.7
```

It makes a backup and sends it over SSH to [`gos receive`](../scripts/receive.sh). The server fills
a new database, and exchanges the two only when all of it worked. What was on the server stays there
under the name that it shows. Everybody signs in again, two-step sign-in continues, and
notifications in browsers have to be turned on again. Keys of outside services do not move: see below.

From then on use the server only. Changes on the computer do not get there, and moving again
replaces what is on the server.

If it says that it cannot locate a revision, the computer has the newer version: run `gos update`
on the server first.

## Connecting services

`gos connect` lists what can be connected, and what already is. `gos connect telegram` asks for
the key, saves it in `.env` and restarts. The names are `telegram`, `email`, `ebay`, `ebay-sold`,
`psa`, `pricecharting`, `prices`, `graded-sales`, `assistant`, `backup` and `photos`. The sections below say
where each key comes from.

## Two-step sign-in

Each user can turn it on in Settings. `GOS_SECRETS_KEY` encrypts the secrets of their
authenticator apps. Keep a copy of it apart from the backups: after it is lost or changed,
codes from the apps stop working and only recovery codes do.

For a user who lost the phone and the recovery codes, make sure who is asking, then run:

```sh
gos exec api python -m gradeorsell.cli turn-off-two-factor them@example.com
```

## Prices

No price source is on by default. To see estimated prices, set `GOS_PRICE_PROVIDERS` and
restart. The first sync starts within the hour and takes several minutes. To start it at
once: `gos exec api python -m gradeorsell.cli sync-prices`.

| Source | Covers | Terms |
| --- | --- | --- |
| `tcgcsv` | TCGplayer market prices in US dollars: One Piece, Pokémon (English and Japanese), Dragon Ball, Lorcana | Treated as personal use only: see [ADR 0014](adr/0014-estimated-prices.md). The application refuses it where anyone can register |
| `cardmarket` | Cardmarket's price trend in euros: Japanese One Piece sets, starter decks and closed products | The same: see [ADR 0022](adr/0022-second-price-source.md) |

The product pictures come from `tcgcsv` too. The browser loads them from TCGplayer, which
sees its address: see [ADR 0035](adr/0035-product-pictures.md).

Several sources are separated by a comma: `GOS_PRICE_PROVIDERS=tcgcsv,cardmarket`. A card
gets its price from the first one that covers its game and language.

If a source does not answer, or its answer cannot be right (most prices are gone, or most moved five
times or more), the last good prices stay and the page “System” shows the source as failing. It is
asked again with each round. When a look at the source shows that the prices are right after all:
`gos exec api python -m gradeorsell.cli sync-prices --trust`.

The history of prices starts with this first round. TCGCSV's archive of past prices was taken down on
2026-12-31, so a new installation cannot fill in the time before. What an older one filled in stays, as
long as `purge-prices tcgcsv` is not run: it cannot be fetched again.

How to replace a source, and compare another one before: [SOURCES.md](SOURCES.md).

To remove everything from a source, turn it off and run
`gos exec api python -m gradeorsell.cli purge-prices tcgcsv`.

## Sales of graded cards

`GOS_GRADED_SALES=assetra,oneprice` fills in what the cards of the collections sell for as PSA 9
and PSA 10. Neither source needs a key, and either can be left out.

- [Assetra](https://assetra.co) has the completed sales themselves. It allows 600 requests a day.
  A whole set is recognised with a few, and then each printing takes one, so the first round over
  2,000 printings takes three to four days. The cards for which grading can pay most easily come first.
- [OnePrice](https://oneprice.io) has medians of English One Piece cards, 50 cards in one
  request. They arrive within the first hour, and need the prices of `tcgcsv`.

This is for personal use only. Assetra does not say how it gets the sales or whether they may be
kept, and the application refuses the setting where anyone can register. The names, numbers and sets of the
cards are sent as search words, or their product ids, and nothing about you. See
[ADR 0037](adr/0037-collected-graded-sales.md) and
[ADR 0039](adr/0039-graded-prices-that-appear-by-themselves.md).

To remove everything from both, turn them off and run
`gos exec api python -m gradeorsell.cli purge-graded-sales`. Sales that users recorded stay.

## Single sales of raw cards

Off, and not needed for anything else. `gos connect market-sales` turns on [PokeInvest](https://www.pokeinvest.io), which has
single sales of English Pokémon cards, on TCGplayer with their condition. Without a key it allows 10 requests a day, with a
free one 500 a month; each request is one card. It asks for “Prices by PokeInvest” with a link where its prices show, and
does not allow passing them on, so the application refuses it where anyone can register. Product ids of cards that may be
worth buying are sent, and nothing about you.

The free key is at [pokeinvest.io/data-api/free](https://www.pokeinvest.io/data-api/free): enter an email address, and the key shows on the
page at once. An account there is not needed. One address gets one key, and entering it again sends the same key by email. Then run
`gos connect market-sales` on the server and paste it. Nothing shows while you paste, and the key is only in `.env` there.

Read on 2026-12-31: the free key may [store what it downloads](https://www.pokeinvest.io/data/commercial-use) as long as it is active, and what is
there stays usable afterwards. The application asks about 16 cards a day, each again after four weeks, so about 450 cards. That is
the upper part of the ranking and not all of it. Only sales on TCGplayer state the condition. Of the newest 50 sales of one card these were
17, and three of them near mint.

To remove everything from it, turn it off and run
`gos exec api python -m gradeorsell.cli purge-market-sales pokeinvest`.

## Looking up single cards

These add buttons to the page of a card. Nothing they answer is stored or used in a calculation:
see [ADR 0030](adr/0030-look-up-one-card-at-a-time.md).

| What | Where the key comes from | Settings |
| --- | --- | --- |
| For sale on eBay | developer.ebay.com, a free "Production" keyset | `GOS_EBAY_CLIENT_ID`, `GOS_EBAY_CLIENT_SECRET` |
| Sold on eBay | The same keys, after eBay approved them for the Marketplace Insights API | `GOS_EBAY_SOLD=true` |
| PSA certificates | psacard.com/publicapi, free for 100 requests a day | `GOS_PSA_TOKEN` |
| PriceCharting | A paid subscription, for your own use only | `GOS_PRICECHARTING_TOKEN` |

## Exchange rates

The worker fetches the European Central Bank's daily rates from `api.frankfurter.dev`, from
2010 on. Nothing about you or your cards is sent. `GOS_EXCHANGE_RATES=false` turns it off,
and amounts then stay in their own currencies.

## Assistant

Off until `GOS_ASSISTANT_API_KEY` has a key from <https://platform.claude.com>. Anthropic
bills each question by use. `GOS_ASSISTANT_QUESTIONS_PER_DAY` limits each user, 50 by
default, and a spending limit in Anthropic's console limits the whole account.

With a key, every question sends its text, the earlier questions and answers of the
conversation, and the records that were looked up to Anthropic: card names, what was paid,
estimates, recorded sales, advice and submissions. Names and email addresses of users, notes,
certification numbers, purchase sources and tracking numbers are not sent. The default model
needs 30 days of data retention at Anthropic. See
[ADR 0024](adr/0024-assistant-over-real-records.md).

## Alerts outside the application

Notifications on phones and computers work without any setting, over HTTPS. Users turn them on
in Settings. On an iPhone, the application must first be added to the home screen.

**Telegram.** Open @BotFather in Telegram, send `/newbot` and choose a name. Put the token it
gives into `.env` as `GOS_TELEGRAM_BOT_TOKEN`. Whoever has the token controls the bot. One bot
belongs to one server.

**Email.** Any mail provider works that gives a server name, a user name and a password for
SMTP. Many personal accounts want an "app password" for this. Set `GOS_SMTP_HOST`,
`GOS_SMTP_USER`, `GOS_SMTP_PASSWORD` and `GOS_EMAIL_FROM`. On port 465 also set
`GOS_SMTP_PORT=465` and `GOS_SMTP_SECURITY=tls`. This also turns on "Forgot your password?".

After a change in `.env`, start the application again (`gos up -d`). Then use "Send a test" in
Settings.

What leaves the server: the names of the cards in an alert, their prices and a link. Telegram
and the mail provider can read that. Push services cannot.

## Updating

```sh
gos update
```

It makes a backup, fetches the newest `main`, builds it and restarts. Expect a few seconds of downtime.
Then it checks that the site answers, that the worker works, and that every list opens with the real
data. If anything fails, the version before runs again, and the output says which step it was.

To do this every night without anybody there, give a time and its time zone:

```sh
gos update nightly on 04:30 Europe/Berlin
gos update nightly status
gos update nightly off
```

A version that did not work is not tried again at night until there is a newer one; `gos update` by hand
does try it. The System page shows the result of each night as `system.update`, and administrators get an
alert when an update failed. Details stay on the server, in `/var/lib/gradeorsell-update` and
`journalctl -u gradeorsell-update`. See [ADR 0079](adr/0079-updates-that-go-back.md).

Once, on a server from before this existed: run `gos update`, then
`sudo bash /opt/gradeorsell/scripts/update.sh nightly on` with the time.

## Rolling back

An update that fails goes back by itself. This is for a version that works, but not as it should.

Migrations must stay compatible with the previous release, so rolling back code needs
no database change. Check out the previous commit, then restart without migrating:

```sh
cd /opt/gradeorsell && sudo git checkout <previous-commit>
gos build api web
gos up --detach --no-deps api worker scheduler web
```

While a commit is checked out this way, the server does not update at night.
Before the next update, return to the latest version with `sudo git checkout main`.

Avoid `alembic downgrade` in production: it deletes new columns and their data. If
data is damaged, restore a backup.

## Backups

The `backup` service writes a verified dump each day to `GOS_BACKUP_DIR` and keeps 14
days. Card photos are mirrored to `photos` in the same directory. The System page shows when
the last backup was made and warns after 36 hours without one.

**Those backups are on the same server as the database.** For a copy that survives the server,
make a bucket at any provider of S3-compatible storage, with a key that may only use that
bucket, and set in `.env`:

```sh
GOS_OFFSITE_REPOSITORY=s3:https://<address of the provider>/<bucket>
GOS_OFFSITE_KEY_ID=...
GOS_OFFSITE_KEY=...
GOS_OFFSITE_PASSWORD=...   # the install script made one already
```

Then `gos up -d`, and `gos exec backup sh /backup-loop.sh offsite` to copy at once. From then on
it happens after each daily backup. The copy is encrypted on the server with restic, so the
provider cannot read it. It keeps 14 days, 8 weeks and 12 months, sends only what is new, and
reads a part back each day to check it. The System page shows when it last worked.

**Keep `GOS_OFFSITE_PASSWORD` away from the server too.** Without it the copy cannot be read by
anyone. To get the files back on any machine that has restic, set the same repository, password
and keys as `RESTIC_REPOSITORY`, `RESTIC_PASSWORD`, `AWS_ACCESS_KEY_ID` and
`AWS_SECRET_ACCESS_KEY`, and run `restic restore latest --target <directory>`.

An account that its user deleted stays in the backups until they expire. After restoring one,
delete such accounts again: the audit log of the damaged database lists them as `user.deleted`.

Dumps are readable by root only. To restore one into a new database beside the live one:

```sh
cd /opt/gradeorsell
export COMPOSE_ARGS="-f docker-compose.yml -f infrastructure/deployment/docker-compose.production.yml --env-file .env"
sudo --preserve-env=COMPOSE_ARGS scripts/restore.sh /srv/gradeorsell/backups/<file>.dump gradeorsell_restored
```

Check the restored data. To switch, stop `api`, `worker` and `scheduler`, then rename
both databases with `ALTER DATABASE ... RENAME TO ...` and start them again. The
damaged database stays available under its new name.

**Photos in a bucket.** With `GOS_PHOTO_BUCKET`, `GOS_S3_ENDPOINT`, `GOS_S3_KEY_ID` and `GOS_S3_KEY`
set, photos are kept there instead of on the server. Use another bucket than for backups. Copy
the photos that are already on the server with `gos exec api python -m gradeorsell.cli
copy-photos`, right after the start. The daily backup does not include a bucket, so turn on
versioning at its provider.

Photos on the server are matched by name, so to restore them copy the files from `backups/photos` back
into the `photos` volume, owned by user 10001.

CI restores a backup when something about backups changes (`scripts/test-backup.sh`). Rehearse on the real
server every few months too.

## Monitoring

- Point an external uptime check at `https://<domain>/api/health/ready`. Nothing on
  the server can report that the server is down.
- The System page shows the worker heartbeat, last backup, database size and recent jobs. It
  also shows whether each data source works, and the jobs that failed in the last week. With a
  managed database that makes its own backups, the backup line stays red.
- Set `GOS_SENTRY_DSN` for error alerts and `GOS_OTLP_ENDPOINT` for traces.
- `gos logs --follow api` shows JSON logs since the last update. Search by `request_id`.
- `gos exec api python -m gradeorsell.cli logs --problems` shows the warnings and errors of the last
  weeks, also from before an update: see [Log files](#log-files).
- Watch free disk space and `docker stats`.

## Log files

The API and the workers also write their logs to files, in the volume `logs`. Each week has its own,
from Monday 00:00 UTC, such as `api-2026-12-28.log`. The files of 8 weeks stay, with the current one;
`GOS_LOG_KEEP_WEEKS` in `.env` changes that, after `gos up -d`. A week of more than 50 MB goes on in
`api-2026-12-28.2.log`, and each of the two keeps at most 10 files, 500 MB, whatever their weeks.

```sh
gos exec api python -m gradeorsell.cli logs --problems          # warnings and errors
gos exec api python -m gradeorsell.cli logs --find <request ID>  # one request, or any other text
gos exec api python -m gradeorsell.cli logs --last 500          # the newest 500 lines, 100 without it
```

They hold no request bodies, searches, email addresses or values from an error. The logs of the
database, the proxy, the web pages and the backup are only in `gos logs`, and end with an update that
replaces their container. The log files are not in the backups.

## Networks

Only the proxy listens to the outside. The database and Redis are on a Docker network without a
way to the internet. `GOS_IPV6=true` in `.env` lets the application see the addresses of visitors
with IPv6, which its limits on sign-in need. Without it they share one. The install script sets it
where the server has IPv6. Where it has none, the application cannot start with it.

## Managed database and Redis

On the managed database, as its owner role, run
`infrastructure/docker/postgres/roles.sql` once. Then set `GOS_DATABASE_URL` to the
`gradeorsell_app` role, `GOS_MIGRATION_DATABASE_URL` to the owner, and `GOS_REDIS_URL`.
Require TLS in the URLs (`?sslmode=verify-full`, `rediss://`). Redis must use the
`noeviction` policy, or queued tasks can vanish. With a connection pooler, use
transaction mode at most; the workspace setting is transaction-local by design. Add the
`outbound` network to `migrate` and `scheduler`, which otherwise reach only the local ones.

## Measured load

Measured on 2026-12-25 on one development machine that also ran the test program, so treat
the numbers as a guide, not a promise.

30 people used the application at once, each pausing half a second on average between requests.
Each of the 8 accounts had about 2,500 printings.

| API processes (`GOS_API_PROCESSES`) | Requests a second | Half answered within | 95% answered within |
| --- | --- | --- | --- |
| 1 | 23 | 0.81 s | 1.8 s |
| 2 (production default) | 32 | 0.36 s | 1.3 s |

No request failed. With two API processes, all containers together used about 1.1 GB of
memory at rest.

One account with about 25,000 cards, one request at a time:

| Action | Time |
| --- | --- |
| Open a card | under 0.1 s |
| First page of cards, or a search | 0.5 s |
| Portfolio value | 1.1 s |
| History of one year | 2 s |
| Advice for all cards | 4 s |
| Cards to submit within a budget | 4.5 s |
| Export to a spreadsheet | 7 to 9 s |

## Growing

1. More background work: add `worker` containers, or workers for one queue. Keep
   exactly one `scheduler`.
2. More traffic: run several `api` and `web` containers behind any load balancer.
   They hold no state.
3. Another cloud: anything that runs containers, PostgreSQL and Redis works. Nothing
   depends on one provider.

## Cost

Hosting a personal instance needs one small server, off-site backup storage and a
domain. Market data will probably cost more than hosting: the feasibility assessment
lists PriceCharting at $49 a month.
