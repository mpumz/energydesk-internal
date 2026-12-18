import os,tempfile,sqlite3
from pathlib import Path
base=Path(__file__).resolve().parent;tmp=tempfile.TemporaryDirectory();db=Path(tmp.name)/'test.sqlite3'
src=sqlite3.connect(base/'data/energy.sqlite3');dest=sqlite3.connect(db);src.backup(dest);dest.close();src.close()
os.environ['ENERGY_DB']=str(db);os.environ['DJANGO_SETTINGS_MODULE']='settings'
import django
django.setup()
from django.test import Client
from django.contrib.auth.models import User
from django.db import connection,transaction,IntegrityError
from app import query,make_form,select_records
from upgrade_data import upgrade
upgrade(db)
assert len(query('SELECT * FROM districts'))==8
assert query('SELECT COUNT(*) AS n FROM institutions WHERE project_id IS NOT NULL')[0]['n']==725
before=query('SELECT id,project_id FROM institutions ORDER BY id');upgrade(db);assert before==query('SELECT id,project_id FROM institutions ORDER BY id')
u=User.objects.create_superuser('relationship-test',password='Temporary-Test-Only-985!');c=Client();c.force_login(u)
row=query('SELECT * FROM institutions WHERE project_id IS NOT NULL LIMIT 1')[0];pid=row['project_id']
assert c.get('/records/institutions/'+str(row['id'])+'/').status_code==200
assert b'Project name' in c.get('/records/institutions/'+str(row['id'])+'/').content
assert b'Linked rural institutions' in c.get('/records/projects/'+str(pid)+'/').content
assert all(x['project_id']==pid for x in select_records('institutions',{'project_id':str(pid)}))
for t in ['transformers','lines']:
 response=c.get('/records/'+t+'/');assert response.status_code==200;assert b'Institution Name' in response.content;assert b'Institution Id' not in response.content
assert make_form('institutions').fields['project_id'].label=='Project name'
assert make_form('institutions').fields['district_id'].label=='District name'
for field in ['project_id','district_id']:assert not any('(#' in str(label) for _,label in make_form('institutions').fields[field].choices)
try:
 with transaction.atomic():
  with connection.cursor() as cursor:cursor.execute('UPDATE institutions SET project_id=-999999 WHERE id=%s',[row['id']]);cursor.execute('PRAGMA foreign_key_check');assert cursor.fetchall()
except IntegrityError:pass
else:raise AssertionError('Invalid foreign key was accepted')
response=c.post('/records/districts/new/',{'district_name':' BUHERA '});assert response.status_code==200;assert b'already exists' in response.content
assert not query('PRAGMA foreign_key_check')
connection.close();tmp.cleanup();print('Relationship, district cleanup, named controls, duplicate prevention and foreign-key checks passed.')
