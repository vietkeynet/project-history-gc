import sqlite3,tempfile
from pathlib import Path
with tempfile.TemporaryDirectory() as d:
 c=sqlite3.connect(Path(d)/'history.db')
 c.executescript('''create table history(id integer primary key,prompt text,cwd text,session_id text);create virtual table history_fts using fts5(prompt,content='history',content_rowid='id');create trigger history_ai after insert on history begin insert into history_fts(rowid,prompt) values(new.id,new.prompt);end;create trigger history_ad after delete on history begin insert into history_fts(history_fts,rowid,prompt) values('delete',old.id,old.prompt);end;create table session_titles(session_id text);create table session_recaps(session_id text,cwd text);create table composer_prediction_offers(id integer primary key,session_id text);create table composer_prediction_accepts(offer_id integer);insert into history values(1,'obsolete','/gone','a'),(2,'retained','/keep','b');insert into session_titles values('a'),('b');insert into session_recaps values('a','/gone'),('b','/keep');insert into composer_prediction_offers values(1,'a'),(2,'b');insert into composer_prediction_accepts values(1),(2);''')
 with c:
  c.execute("delete from composer_prediction_accepts where offer_id in (select id from composer_prediction_offers where session_id='a')")
  for t in ('composer_prediction_offers','session_titles','session_recaps','history'): c.execute('delete from '+t+' where session_id=?',('a',))
 assert c.execute("select rowid from history_fts where history_fts match 'obsolete'").fetchall()==[]
 assert c.execute("select rowid from history_fts where history_fts match 'retained'").fetchall()==[(2,)]
 assert c.execute('select offer_id from composer_prediction_accepts').fetchall()==[(2,)]
 for t in ('history','session_titles','session_recaps','composer_prediction_offers'): assert c.execute('select session_id from '+t).fetchall()==[('b',)]
 c.execute("insert into history_fts(history_fts,rank) values('integrity-check',1)"); assert c.execute('pragma integrity_check').fetchone()[0]=='ok';c.close()
 print('OMP_FTS_SELECTIVE_SYNTHETIC_PASS')
