"""Complete copies of the database and the documents, with a restore that is really tested.

    python -m app.backup create            make a copy
    python -m app.backup verify FILE       restore it into a temporary place and check everything
    python -m app.backup restore FILE      put it back, only into an empty database and an empty folder

docs/BACKUP_AND_RECOVERY.md explains when to use which command and where to keep the files.
"""
