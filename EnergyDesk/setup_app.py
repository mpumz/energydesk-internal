"""Idempotent first-run setup. Never touches the original Access database."""
import os,json,sqlite3,secrets,datetime
from pathlib import Path
os.environ.setdefault('DJANGO_SETTINGS_MODULE','settings')
import django
django.setup()
from django.core.management import call_command
from django.contrib.auth.models import User,Group
BASE=Path(__file__).resolve().parent
def initialize():
 call_command('migrate',interactive=False,verbosity=0)
 c=sqlite3.connect(BASE/'data/energy.sqlite3')
 additions={'projects':{'physical_completion_date':'DATE','target_completion_date':'DATE','households_access':'INTEGER','weekly_progress':'TEXT','outstanding_materials':'TEXT','cost_currency':'TEXT'},'institutions':{'physical_completion_date':'DATE'}}
 for t,cols in additions.items():
  existing={x[1] for x in c.execute('PRAGMA table_info('+t+')')}
  for n,typ in cols.items():
   if n not in existing:c.execute('ALTER TABLE '+t+' ADD COLUMN '+n+' '+typ)
 c.execute('CREATE TABLE IF NOT EXISTS fleet (id INTEGER PRIMARY KEY,vehicle_type TEXT,registration TEXT,licence_status TEXT,condition TEXT,defects TEXT,last_reviewed DATE)')
 c.execute('CREATE TABLE IF NOT EXISTS weekly_reports (id INTEGER PRIMARY KEY,title TEXT,period_start DATE,period_end DATE,created_at TEXT,created_by TEXT,payload TEXT,source_kind TEXT)')
 c.execute('CREATE TABLE IF NOT EXISTS change_log (id INTEGER PRIMARY KEY,username TEXT,table_name TEXT,record_id INTEGER,changed_at TEXT,before_json TEXT,after_json TEXT)')
 ref=BASE/'data/reference.json'
 if ref.exists() and not c.execute("SELECT COUNT(*) FROM weekly_reports WHERE source_kind='reference'").fetchone()[0]:
  raw=json.loads(ref.read_text());titles=['District summary','Completed projects','Energised / commissioned institutions','Grid works — Buhera','Grid works — Bikita','Grid works — Chimanimani','Grid works — Chipinge','Grid works — Makoni','Grid works — Mutasa','Grid works — Mutare','Grid works — Nyanga','Solar works','Biogas works','Micro hydro works','Vehicle performance','Vehicle defects']
  p={'title':'Weekly report · 9–13 November 2026 (supplied reference)','start':'2026-11-09','end':'2026-11-13','captured':'Imported from supplied document','source':'Historical reference, transcribed from the supplied Word report. Values and original spelling are unchanged. This report has not overwritten the operational registers. Word export returns the original document.','notes':'\n'.join(x for x in raw['paragraphs'] if x.strip()),'sections':[{'title':titles[i],'headers':t[0],'rows':t[1:]} for i,t in enumerate(raw['tables'])]}
  c.execute('INSERT INTO weekly_reports (title,period_start,period_end,created_at,created_by,payload,source_kind) VALUES (?,?,?,?,?,?,?)',[p['title'],p['start'],p['end'],datetime.datetime.now().isoformat(timespec='seconds'),'Initial import',json.dumps(p),'reference'])
  if not c.execute('SELECT COUNT(*) FROM fleet').fetchone()[0]:
   for row in raw['tables'][15][1:]:c.execute('INSERT INTO fleet (vehicle_type,registration,licence_status,condition,defects,last_reviewed) VALUES (?,?,?,?,?,?)',[x.strip() for x in row]+['2026-11-13'])
 c.commit();c.close()
 from upgrade_data import upgrade
 upgrade(BASE/'data/energy.sqlite3')
 for name in ['Editors','Viewers']:Group.objects.get_or_create(name=name)
 if not User.objects.filter(is_superuser=True).exists():
  password=secrets.token_urlsafe(15);User.objects.create_superuser('admin',password=password)
  (BASE/'LOCAL_LOGIN.txt').write_text('EnergyDesk local review\n\nURL: http://127.0.0.1:8765\nUsername: admin\nPassword: '+password+'\n\nChange this password in Users & permissions before LAN deployment.\nThis file is local to this installation.\n')
 print('Setup complete. Login details are in LOCAL_LOGIN.txt.')
if __name__=='__main__':initialize()
