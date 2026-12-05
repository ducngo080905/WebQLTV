"""Remove retired library features from SQLite after a verified full backup.

Dry run: python deploy/prune_sqlite.py instance/library.db
Apply with the web stopped: python deploy/prune_sqlite.py instance/library.db --apply
"""
import argparse
from datetime import datetime
import hashlib
from pathlib import Path
import sqlite3


# Child tables precede their parents. Never infer deletion from an empty table.
RETIRED_TABLES = (
    'chat_group_members', 'chat_groups', 'chat_reactions', 'chat_attachments',
    'chat_changes', 'chat_states', 'chat_contacts', 'chat_blocks',
    'chat_messages', 'chat_threads', 'mobile_connections',
    'activity_events', 'activity_presence', 'mail_records', 'password_resets',
)
RETIRED_CONFIG = ('zone_A','zone_B','zone_C','zone_D','shelves_proposed')


def quote(name):
    return '"'+name.replace('"','""')+'"'


def tables(connection):
    return {row[0] for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}


def columns(connection, name):
    return list(connection.execute(f'PRAGMA table_info({quote(name)})'))


def plan(connection):
    names=tables(connection)
    retired={name:connection.execute(f'SELECT COUNT(*) FROM {quote(name)}').fetchone()[0]
             for name in RETIRED_TABLES if name in names}
    drop_shelf='book_info' in names and 'shelf' in {row[1] for row in columns(connection,'book_info')}
    config_count=0
    if 'circulation_config' in names:
        config_count=connection.execute('SELECT COUNT(*) FROM circulation_config WHERE key IN (?,?,?,?,?)',RETIRED_CONFIG).fetchone()[0]
    return dict(tables=retired,drop_shelf=drop_shelf,config_rows=config_count)


def fingerprint(connection, name):
    info=[row for row in columns(connection,name) if not (name=='book_info' and row[1]=='shelf')]
    fields=', '.join(quote(row[1]) for row in info)
    primary=[row[1] for row in sorted(info,key=lambda row:row[5]) if row[5]]
    order=', '.join(quote(key) for key in primary) if primary else 'rowid'
    where=' WHERE key NOT IN (?,?,?,?,?)' if name=='circulation_config' else ''
    params=RETIRED_CONFIG if where else ()
    digest=hashlib.sha256();count=0
    for row in connection.execute(f'SELECT {fields} FROM {quote(name)}{where} ORDER BY {order}',params):
        for value in row:
            data=value if isinstance(value,bytes) else repr(value).encode('utf-8')
            digest.update(type(value).__name__.encode()+b':'+str(len(data)).encode()+b':'+data)
        count+=1
    return count,digest.hexdigest()


def cleanup(database, apply=False):
    path=Path(database).resolve(strict=True)
    result={'database':str(path),'bytes_before':path.stat().st_size,'applied':False,'backup':None}
    uri=path.as_uri()+'?mode='+('rw' if apply else 'ro')
    connection=sqlite3.connect(uri,uri=True,isolation_level=None,timeout=15)
    try:
        connection.execute('PRAGMA foreign_keys=ON')
        if apply:
            connection.execute('BEGIN IMMEDIATE')
        result.update(plan(connection))
        if not apply or not (result['tables'] or result['drop_shelf'] or result['config_rows']):
            return result
        if result['drop_shelf'] and sqlite3.sqlite_version_info<(3,35,0):
            raise RuntimeError('SQLite 3.35 or later is required to remove the retired shelf column.')
        retained=tables(connection)-set(result['tables'])
        for name in retained:
            for foreign_key in connection.execute(f'PRAGMA foreign_key_list({quote(name)})'):
                if foreign_key[2] in result['tables']:
                    raise RuntimeError(f'Retained table {name} still references retired table {foreign_key[2]}.')
        # Compare every retained value, including passwords, blobs and QR nonces.
        before={name:fingerprint(connection,name) for name in sorted(retained)}
        backup_dir=path.parent/'backups'
        backup_dir.mkdir(exist_ok=True)
        backup=backup_dir/('before-database-cleanup-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.db')
        # A separate read connection can back up while our reserved write lock
        # prevents changes. Backing up the writing connection itself can block.
        with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as reader, sqlite3.connect(backup) as target:
            reader.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise RuntimeError('Backup verification failed; cleanup was not applied.')
        result['backup']=str(backup)
        for name in result['tables']:
            connection.execute(f'DROP TABLE {quote(name)}')
        if result['drop_shelf']:
            connection.execute('ALTER TABLE book_info DROP COLUMN shelf')
        if result['config_rows']:
            connection.execute('DELETE FROM circulation_config WHERE key IN (?,?,?,?,?)',RETIRED_CONFIG)
        after={name:fingerprint(connection,name) for name in sorted(retained)}
        if before!=after:
            raise RuntimeError('Retained data changed unexpectedly; cleanup was rolled back.')
        if connection.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Foreign-key verification failed; cleanup was rolled back.')
        if connection.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
            raise RuntimeError('Integrity verification failed; cleanup was rolled back.')
        connection.commit()
        result['applied']=True
        result['retained_tables_verified']=len(retained)
        # Release the retired pages on disk after committing the verified change.
        connection.execute('VACUUM')
        result['bytes_after']=path.stat().st_size
        return result
    finally:
        if connection.in_transaction:
            connection.rollback()
        connection.close()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('database',type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    import json
    print(json.dumps(cleanup(args.database,args.apply),ensure_ascii=True,indent=2))


if __name__=='__main__':
    main()
