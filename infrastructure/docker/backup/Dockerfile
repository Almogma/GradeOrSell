# The tools of the database, and restic for the encrypted copy away from the server.
FROM restic/restic:0.18.1 AS restic

FROM postgres:17-alpine
COPY --from=restic /usr/bin/restic /usr/local/bin/restic
