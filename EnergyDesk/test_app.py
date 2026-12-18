"""Integration checks against an isolated copy, never the review database."""
import tempfile,shutil,os,json,io,zipfile
from pathlib import Path
tmp=tempfile.TemporaryDirectory();base=Path(__file__).resolve().parent
shutil.copy2(base/'data/energy.sqlite3',Path(tmp.name)/'test.sqlite3')
os.environ['ENERGY_DB']=str(Path(tmp.name)/'test.sqlite3');os.environ['DJANGO_SETTINGS_MODULE']='settings'
import django
django.setup()
from django.test import Client
from django.contrib.auth.models import User,Group
from django.db import connection
from app import query,report_data,record_hash
from openpyxl import load_workbook
from docx import Document
u=User.objects.create_user('integration-editor',password='Temporary-Test-Only-985!');u.groups.add(Group.objects.get(name='Editors'))
viewer=User.objects.create_user('integration-viewer',password='Temporary-Test-Only-985!')
c=Client();assert c.get('/').status_code==302;c.force_login(u)
for url in ['/','/records/projects/','/records/institutions/','/records/enquiries/','/records/fleet/','/records/districts/','/records/lines/','/records/transformers/','/reports/','/reports/1/','/records/projects/1/']:
 response=c.get(url);assert response.status_code==200,(url,response.status_code,response.content[:400])
assert len(query('SELECT id FROM projects'))==932
assert len(query('SELECT id FROM institutions'))==2324
assert len(query('SELECT id FROM enquiries'))==137
assert len(query('SELECT id FROM fleet'))==14
# Filtered exports must contain only the selected records and literal cell values.
res=c.get('/export/projects/xlsx/?q=Ndawana');assert res.status_code==200
w=load_workbook(io.BytesIO(res.content));assert w.worksheets[1].max_row==2
assert w.worksheets[1].cell(2,1).value=='Ndawana Primary'
for kind in ['projects','institutions','enquiries','costs','quality','fleet']:
 res=c.get('/export/'+kind+'/xlsx/');assert res.status_code==200;load_workbook(io.BytesIO(res.content))
 res=c.get('/export/'+kind+'/docx/?q=Ndawana');assert res.status_code==200;Document(io.BytesIO(res.content))
response=c.post('/reports/',{'title':'Integration weekly','start':'2026-11-09','end':'2026-11-13','district_id':'1','notes':'Test narrative'});assert response.status_code==302
rid=query('SELECT MAX(id) AS id FROM weekly_reports')[0]['id'];snap=query('SELECT payload FROM weekly_reports WHERE id=%s',[rid])[0]['payload']
assert c.get('/reports/'+str(rid)+'/').status_code==200
assert c.get('/reports/'+str(rid)+'/export/xlsx/').status_code==200
doc=c.get('/reports/'+str(rid)+'/export/docx/');assert doc.status_code==200;Document(io.BytesIO(doc.content))
ref=c.get('/reports/1/export/docx/');assert b''.join(ref.streaming_content)==(base/'data/weekly_reference.docx').read_bytes()
assert c.get('/export/weekly/xlsx/?start=2026-11-31').status_code==400
assert c.post('/reports/',{'title':'bad','start':'2026-11-15','end':'2026-11-01'}).status_code==200
row=query('SELECT * FROM projects WHERE id=1')[0];payload={k:v for k,v in row.items() if k!='id' and v is not None};payload={k:(str(v)[:10] if k in ['start_date','energized_date','vcc_date','physical_completion_date','target_completion_date'] else v) for k,v in payload.items()};payload['version']='stale'
res=c.post('/records/projects/1/',payload);assert res.status_code==200;assert b'Someone changed' in res.content
payload['version']=record_hash(row);payload['project_name']='Integration edit';res=c.post('/records/projects/1/',payload);assert res.status_code==302
assert query('SELECT payload FROM weekly_reports WHERE id=%s',[rid])[0]['payload']==snap
assert query("SELECT COUNT(*) AS n FROM change_log WHERE username='integration-editor'")[0]['n']==1
c.force_login(viewer);assert c.get('/records/projects/1/').status_code==403;assert c.post('/reports/',{}).status_code==403;assert c.post('/backup/').status_code==403
csrf=Client(enforce_csrf_checks=True);csrf.force_login(u);assert csrf.post('/reports/',{}).status_code==403
with connection.cursor() as cursor:cursor.execute('PRAGMA foreign_key_check');assert not cursor.fetchall()
Path(base/'verification.txt').write_text('PASS: system pages, imported record counts, viewer/editor permissions, CSRF, stale-edit rejection, audited save, immutable weekly snapshot, filtered XLSX, all report XLSX/DOCX exports, exact reference Word export, invalid-date handling and foreign-key integrity.\n')
connection.close();tmp.cleanup();print('All integration checks passed.')

