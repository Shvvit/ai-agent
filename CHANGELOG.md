# Changelog

## Unreleased

- Added atomic oldest-first task claiming to the SQLite task store.
- Added recovery that requeues tasks left in the running state after an interrupted process.
- Added tests for queue ordering, restart recovery, attempt counting and concurrent worker claims.
- Kept the default model in offline/unconfigured mode; no API credentials or paid services were activated.
