"""Idempotent data upgrade; preserves records and existing manual project choices."""
import sqlite3,collections,json,datetime
from pathlib import Path
def upgrade(path):
 path=Path(path);c=sqlite3.connect(path);c.execute('PRAGMA foreign_keys=ON')
 c.execute('CREATE TABLE IF NOT EXISTS app_upgrades (name TEXT PRIMARY KEY,applied_at TEXT,details TEXT)')
 if c.execute("SELECT 1 FROM app_upgrades WHERE name='districts_and_project_links_v1'").fetchone():c.close();return
 backup=path.parent/'backups'/('before_project_links_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')+'.sqlite3');backup.parent.mkdir(exist_ok=True)
 target=sqlite3.connect(backup);c.backup(target);target.close()
 try:
  c.execute('BEGIN')
  groups=collections.defaultdict(list)
  for i,name in c.execute('SELECT id,district_name FROM districts ORDER BY id'):groups[(name or '').strip().casefold()].append(i)
  for name,ids in groups.items():
   if not name:continue
   keep=ids[0]
   for old in ids[1:]:
    for t in ['projects','institutions','enquiries']:c.execute('UPDATE '+t+' SET district_id=? WHERE district_id=?',(keep,old))
    c.execute('DELETE FROM districts WHERE id=?',(old,))
   c.execute('UPDATE districts SET district_name=? WHERE id=?',(name.title(),keep))
  if 'project_id' not in [r[1] for r in c.execute('PRAGMA table_info(institutions)')]:c.execute('ALTER TABLE institutions ADD COLUMN project_id INTEGER REFERENCES projects(id) ON DELETE RESTRICT')
  lookup=collections.defaultdict(list)
  for i,name,district in c.execute('SELECT id,project_name,district_id FROM projects'):
   if name:lookup[(name.strip().casefold(),district)].append(i)
  matched=0;review=[]
  for i,name,reference,district,pid in c.execute('SELECT id,institution_name,project_name_reference,district_id,project_id FROM institutions').fetchall():
   if pid is not None:continue
   candidates=lookup.get((str(reference or '').strip().casefold(),district),[])
   if len(candidates)==1:c.execute('UPDATE institutions SET project_id=? WHERE id=?',(candidates[0],i));matched+=1
   else:review.append({'institution':name,'original_reference':reference,'reason':'Multiple matches' if len(candidates)>1 else 'No unique match'})
  assert not c.execute('PRAGMA foreign_key_check').fetchall()
  result={'linked':matched,'unlinked_to_review':len(review),'districts':c.execute('SELECT COUNT(*) FROM districts').fetchone()[0]}
  c.execute('INSERT INTO app_upgrades VALUES (?,?,?)',('districts_and_project_links_v1',datetime.datetime.now().isoformat(),json.dumps(result)));c.commit()
 except Exception:c.rollback();raise
 finally:c.close()
 (path.parent/'project_link_review.json').write_text(json.dumps(review,indent=2),encoding='utf-8')
 print('Data upgrade:',json.dumps(result))
if __name__=='__main__':upgrade(Path(__file__).resolve().parent/'data/energy.sqlite3')
