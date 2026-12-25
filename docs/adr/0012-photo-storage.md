# 0012: Keep photos in a directory behind a storage interface

Status: accepted, 2026-12-25

## Decision

- Photos are files in one directory, a Docker volume that the API and the worker share.
  The database holds only their keys and checksums.
- Code reaches them through `ObjectStorage`, which has four operations: put, get, delete
  and list. An S3-compatible bucket can implement it without changes elsewhere.
- Uploads are decoded and written again without metadata, because phones store the place
  of a photo inside the file. Only JPEG is accepted, and size is limited before decoding.
- The browser loads photos through the API, which checks the workspace each time. There
  are no public or signed addresses.
- Deleting removes the row. A daily job deletes files without a row once they are a day
  old, so a failed transaction can lose neither a file that is needed nor the space of one
  that is not.

## Consequences

- One server needs no storage service to run, secure and update.
- Several API servers need a shared volume or a bucket. The S3 implementation was added on
  2026-12-25 with Amazon's own library, which is loaded only when a bucket is set.
- The backup service mirrors the directory beside the database dumps.
