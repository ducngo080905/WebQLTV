import sqlite3
import pytest
from app import create_app,db
from deploy.prune_sqlite import cleanup,RETIRED_TABLES


def legacy(path):
    with sqlite3.connect(path) as connection:
        connection.executescript('''
          CREATE TABLE users(id INTEGER PRIMARY KEY,password_hash TEXT);
          INSERT INTO users VALUES(1,'keep-password-hash');
          CREATE TABLE books(id INTEGER PRIMARY KEY,title TEXT,available INTEGER);
          INSERT INTO books VALUES(1,'Keep book',17);
          CREATE TABLE book_info(book_id INTEGER PRIMARY KEY,description TEXT,shelf TEXT);
          INSERT INTO book_info VALUES(1,'Keep description','A-01');
          CREATE TABLE user_avatars(user_id INTEGER PRIMARY KEY,data BLOB,version TEXT);
          CREATE TABLE library_qr_passes(id INTEGER PRIMARY KEY,nonce TEXT);
          INSERT INTO library_qr_passes VALUES(1,'keep-qr-nonce');
          CREATE TABLE contact_replies(id INTEGER PRIMARY KEY,body TEXT);
          INSERT INTO contact_replies VALUES(1,'Keep reader support');
          CREATE TABLE circulation_config(key TEXT PRIMARY KEY,value TEXT);
          INSERT INTO circulation_config VALUES('bank_account','0012345678');
          INSERT INTO circulation_config VALUES('loan_days','21');
          INSERT INTO circulation_config VALUES('zone_A','Retired zone');
          CREATE TABLE chat_threads(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id));
          INSERT INTO chat_threads VALUES(1,1);
          CREATE TABLE chat_messages(id INTEGER PRIMARY KEY,thread_id INTEGER REFERENCES chat_threads(id));
          INSERT INTO chat_messages VALUES(1,1);
          CREATE TABLE activity_events(id INTEGER PRIMARY KEY);
          CREATE TABLE password_resets(id INTEGER PRIMARY KEY);
          CREATE TABLE mobile_connections(id INTEGER PRIMARY KEY);
        ''')
        connection.execute('INSERT INTO user_avatars VALUES(1,?,?)',(b'\x00\xffavatar','original-version'))


def test_cleanup_dry_run_backup_retention_and_idempotency(tmp_path):
    path=tmp_path/'library.db';legacy(path)
    original=path.read_bytes()
    plan=cleanup(path)
    assert not plan['applied'] and plan['tables']['chat_messages']==1 and plan['drop_shelf']
    assert path.read_bytes()==original and not (tmp_path/'backups').exists()
    result=cleanup(path,apply=True)
    assert result['applied'] and result['retained_tables_verified']==7
    with sqlite3.connect(result['backup']) as backup:
        assert backup.execute('SELECT COUNT(*) FROM chat_messages').fetchone()[0]==1
        assert 'shelf' in [row[1] for row in backup.execute('PRAGMA table_info(book_info)')]
    with sqlite3.connect(path) as connection:
        names={row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert not names.intersection(RETIRED_TABLES)
        assert connection.execute('SELECT * FROM book_info').fetchone()==(1,'Keep description')
        assert connection.execute('SELECT password_hash FROM users').fetchone()[0]=='keep-password-hash'
        assert connection.execute('SELECT nonce FROM library_qr_passes').fetchone()[0]=='keep-qr-nonce'
        assert connection.execute('SELECT available FROM books').fetchone()[0]==17
        assert connection.execute('SELECT data FROM user_avatars').fetchone()[0]==b'\x00\xffavatar'
        assert dict(connection.execute('SELECT * FROM circulation_config'))=={'bank_account':'0012345678','loan_days':'21'}
        assert connection.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    second=cleanup(path,apply=True)
    assert not second['applied'] and second['backup'] is None


def test_cleanup_refuses_unknown_retained_dependency(tmp_path):
    path=tmp_path/'library.db';legacy(path)
    with sqlite3.connect(path) as connection:
        connection.execute('CREATE TABLE keep_me(id INTEGER PRIMARY KEY,thread_id INTEGER REFERENCES chat_threads(id))')
    with pytest.raises(RuntimeError,match='still references'):
        cleanup(path,apply=True)
    with sqlite3.connect(path) as connection:
        assert connection.execute('SELECT COUNT(*) FROM chat_threads').fetchone()[0]==1


def test_fresh_database_never_recreates_retired_features():
    app=create_app({'TESTING':True,'SECRET_KEY':'cleanup-test','SQLALCHEMY_DATABASE_URI':'sqlite:///:memory:'})
    with app.app_context():
        from sqlalchemy import inspect
        names=set(inspect(db.engine).get_table_names())
        assert not names.intersection(RETIRED_TABLES)
        assert 'shelf' not in {row['name'] for row in inspect(db.engine).get_columns('book_info')}
        assert {'users','user_avatars','issues','contact_replies','library_qr_passes','live_presence','account_recoveries'}.issubset(names)
        db.session.remove();db.drop_all()
