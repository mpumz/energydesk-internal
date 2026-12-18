import json,io,sqlite3,hashlib,zipfile,datetime,collections,re
from pathlib import Path
from xml.sax.saxutils import escape
from django.conf import settings
from django import forms
from django.db import connection,transaction
from django.http import HttpResponse,Http404,FileResponse,HttpResponseForbidden
from django.shortcuts import render,redirect
from django.urls import path
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.contrib import admin,messages
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from django.views.static import serve as serve_static
import django.contrib.admin as admin_module

LABELS={'projects':'Projects','institutions':'Rural institutions','enquiries':'Enquiries','fleet':'Vehicle register','districts':'Districts','transformers':'Transformers','lines':'Lines'}
NAME={'projects':'project_name','institutions':'institution_name','enquiries':'customer_name','fleet':'vehicle_type','districts':'district_name','transformers':'capacity_kva','lines':'line_type'}
SHOW={'projects':['project_name','district','category','status','project_coordinator'],'institutions':['institution_name','district','type','status','project_name'],'enquiries':['customer_name','district','contact_name','date_received','issued_to'],'fleet':['vehicle_type','registration','condition','defects'],'districts':['district_name'],'transformers':['project_name','institution_name','capacity_kva','voltage_kv','quantity_recorded'],'lines':['project_name','institution_name','line_type','value_recorded']}
REPORTS={'weekly':'Provincial weekly report','projects':'Project register','institutions':'Institution coverage','enquiries':'Enquiry pipeline','costs':'Project cost comparison','fleet':'Vehicle performance','quality':'Data quality review'}
def query(sql,args=()):
 with connection.cursor() as c:
  c.execute(sql,args)
  if not c.description:return []
  names=[d[0] for d in c.description];return [dict(zip(names,row)) for row in c.fetchall()]
def run(sql,args=()):
 with connection.cursor() as c:c.execute(sql,args);return c.lastrowid
def columns(t):return query('PRAGMA table_info(['+t+'])')
def safe_table(t):
 if t not in LABELS:raise Http404()
 return t
def localnow():return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=2)))
def today():return localnow().date().isoformat()
def context(**kwargs):return {'nav':LABELS,'can_edit':True,**kwargs}
def allowed(user):return user.is_superuser or user.groups.filter(name='Editors').exists()
def record_hash(row):return hashlib.sha256(json.dumps(row,sort_keys=True,default=str).encode()).hexdigest()
def money(v):
 if v in [None,'']:return None
 s=str(v).strip().replace(',','')
 return float(s) if re.fullmatch(r'-?\d+(\.\d+)?',s) else None
def status(s):
 s=str(s or '').strip().lower()
 return 'In progress' if s=='in progress' else 'Complete' if s in ['energized','energised','electrified','commissioned','commisissioned'] else 'Planned' if s=='planned' else 'Unclassified'
def tech(s):
 s=str(s or '').lower()
 return 'Biogas' if 'biogas' in s else 'Solar' if 'solar' in s else 'Grid' if 'grid' in s else 'Micro hydro' if 'hydro' in s else 'Other'
def district_rows():
 # Present case-only aliases together without changing the preserved source labels.
 grouped={}
 for d in query('SELECT * FROM districts ORDER BY id'):
  k=str(d['district_name'] or '').strip().casefold()
  if k not in grouped:grouped[k]={'id':d['id'],'district_name':k.title()}
 return sorted(grouped.values(),key=lambda d:d['district_name'])
def select_records(t,params):
 safe_table(t);cols=[c['name'] for c in columns(t)];where=[];args=[]
 for key in ['district_id','project_id','status','category','type']:
  if key in cols and params.get(key):
   if key=='district_id':
    where.append('a.district_id IN (SELECT id FROM districts WHERE lower(trim(district_name))=(SELECT lower(trim(district_name)) FROM districts WHERE id=%s))');args.append(params[key])
   else:where.append('a.['+key+']=%s');args.append(params[key])
 if params.get('q'):
  search=[c for c in cols if c in [NAME[t],'ace_number','contact_name','registration','project_name_reference']]
  where.append('('+' OR '.join('CAST(a.['+c+'] AS TEXT) LIKE %s' for c in search)+')');args+=['%'+params['q']+'%']*len(search)
 if t=='institutions':sql='SELECT a.*,d.district_name AS district,p.project_name FROM institutions a LEFT JOIN districts d ON d.id=a.district_id LEFT JOIN projects p ON p.id=a.project_id'
 elif t in ['transformers','lines']:sql='SELECT a.*,p.project_name,i.institution_name FROM ['+t+'] a LEFT JOIN projects p ON p.id=a.project_id LEFT JOIN institutions i ON i.id=a.institution_id'
 elif 'district_id' in cols:sql='SELECT a.*,d.district_name AS district FROM ['+t+'] a LEFT JOIN districts d ON d.id=a.district_id'
 else:sql='SELECT a.* FROM ['+t+'] a'
 if where:sql+=' WHERE '+' AND '.join(where)
 records=query(sql+' ORDER BY a.id',args)
 for row in records:
  if row.get('district'):row['district']=row['district'].strip().title()
 return records

@login_required
def dashboard(request):
 district=request.GET.get('district_id','');projects=select_records('projects',request.GET);inst=select_records('institutions',{'district_id':district});enq=select_records('enquiries',{'district_id':district})
 counts=collections.Counter(status(p.get('status')) for p in projects);types=collections.Counter(tech(p.get('category')) for p in projects)
 bydistrict=collections.Counter(p.get('district') or 'Unassigned' for p in projects)
 bars=[{'name':k,'count':v,'width':v/max(bydistrict.values(),default=1)*100} for k,v in bydistrict.most_common()]
 instcounts=collections.Counter(status(i.get('status')) for i in inst);insttypes=collections.Counter(i.get('type') or 'Unclassified' for i in inst)
 pipeline=collections.Counter('Actual quotation dated' if e.get('actual_quote_date') else 'Budgetary quotation dated' if e.get('budgetary_quote_date') else 'Awaiting quotation date' for e in enq)
 return render(request,'dashboard.html',context(title='Portfolio overview',projects=len(projects),institutions=len(inst),enquiries=len(enq),active=counts['In progress'],complete=counts['Complete'],counts=dict(counts),types=dict(types),bars=bars,districts=district_rows(),selected=district,institution_statuses=dict(instcounts),institution_types=dict(insttypes.most_common(6)),enquiry_stages=dict(pipeline),recent=query('SELECT id,title,period_start,period_end,created_at FROM weekly_reports ORDER BY id DESC LIMIT 4'),can_edit=allowed(request.user)))

@login_required
def register(request,t):
 safe_table(t);rs=select_records(t,request.GET);page=Paginator(rs,30).get_page(request.GET.get('page'));cols=SHOW[t]
 options={}
 for c in ['status','category','type']:
  if c in [x['name'] for x in columns(t)]:options[c]=[x['v'] for x in query('SELECT DISTINCT ['+c+'] AS v FROM ['+t+'] WHERE ['+c+"] IS NOT NULL AND ["+c+"]<>'' ORDER BY ["+c+']')]
 cells=[{'id':x['id'],'values':[x.get(c) for c in cols]} for x in page]
 filters=request.GET.copy();filters.pop('page',None)
 return render(request,'register.html',context(title=LABELS[t],t=t,headers=[c.replace('_',' ').title() for c in cols],rows=cells,page=page,total=len(rs),districts=district_rows(),options=options,filters=filters.urlencode(),can_edit=allowed(request.user)))

def make_form(t,data=None,initial=None):
 fields={};initial=initial or {}
 for c in columns(t):
  n=c['name'];typ=c['type'].upper()
  if n=='id':continue
  kw={'required':n==NAME[t], 'label':n.replace('_',' ').title()}
  if n=='district_id':kw['label']='District name';f=forms.TypedChoiceField(choices=[('','Unassigned')]+[(d['id'],str(d['district_name'] or '(blank label)')) for d in query('SELECT * FROM districts ORDER BY district_name')],coerce=int,empty_value=None,**kw)
  elif n in ['project_id','institution_id']:
   parent='projects' if n=='project_id' else 'institutions';kw['label']='Project name' if n=='project_id' else 'Institution name';choices=query('SELECT a.*,d.district_name AS district FROM '+parent+' a LEFT JOIN districts d ON a.district_id=d.id ORDER BY a.['+NAME[parent]+']');f=forms.TypedChoiceField(choices=[('','None')]+[(x['id'],' · '.join(str(v) for v in [x[NAME[parent]],x.get('ace_number'),x.get('district')] if v)) for x in choices],coerce=int,empty_value=None,**kw)
  elif 'DATE' in typ or n.endswith('_date') and n!='vcc_date':f=forms.DateField(widget=forms.DateInput(attrs={'type':'date'}),**kw);initial[n]=str(initial[n])[:10] if initial.get(n) else None
  elif 'INT' in typ:f=forms.IntegerField(**kw)
  elif any(x in typ for x in ['REAL','DOUBLE']):f=forms.FloatField(**kw)
  elif n in ['condition']:f=forms.ChoiceField(choices=[('Runner','Runner'),('Non-Runner','Non-Runner')],**kw)
  else:
   f=forms.CharField(widget=forms.Textarea(attrs={'rows':3}) if any(x in n for x in ['progress','materials','defects','notes','map','membership']) else forms.TextInput(),**kw)
  if n in ['physical_completion_date','target_completion_date','vcc_date'] and t=='projects':f=forms.DateField(required=False,label=kw['label'],widget=forms.DateInput(attrs={'type':'date'}));initial[n]=str(initial[n])[:10] if initial.get(n) else None
  fields[n]=f
  if t=='institutions' and n=='project_name_reference':fields[n].label='Original project reference';fields[n].disabled=True;fields[n].help_text='Preserved from the imported database. Select the linked project using Project name.'
 fields['version']=forms.CharField(required=False,widget=forms.HiddenInput(),initial=record_hash(initial) if initial.get('id') else '')
 cls=type('RecordForm',(forms.Form,),fields)
 return cls(data,initial=initial)

@login_required
def edit(request,t,rid=None):
 safe_table(t)
 if not allowed(request.user):return HttpResponseForbidden('Editor access is required.')
 old=query('SELECT * FROM ['+t+'] WHERE id=%s',[rid]) if rid else [];row=old[0] if old else {}
 if rid and not old:raise Http404()
 version=record_hash(row) if row else ''
 form=make_form(t,request.POST if request.method=='POST' else None,dict(row))
 if request.method!='POST':form.fields['version'].initial=version
 if request.method=='POST' and form.is_valid():
  clean=dict(form.cleaned_data);sent=clean.pop('version','')
  if t in ['lines','transformers'] and bool(clean.get('project_id'))==bool(clean.get('institution_id')):form.add_error(None,'Choose exactly one project or institution.')
  elif t=='districts' and query('SELECT id FROM districts WHERE lower(trim(district_name))=lower(trim(%s)) AND id<>%s',[clean.get('district_name',''),rid or 0]):form.add_error('district_name','This district already exists.')
  elif rid and sent!=version:form.add_error(None,'Someone changed this record. Reload the page before saving.')
  else:
   for key,value in clean.items():
    if isinstance(value,datetime.date):clean[key]=value.isoformat()
   with transaction.atomic():
    if rid:
     fresh=query('SELECT * FROM ['+t+'] WHERE id=%s',[rid])[0]
     if record_hash(fresh)!=sent:form.add_error(None,'The record changed. Reload before saving.')
     else:run('UPDATE ['+t+'] SET '+','.join('['+k+']=%s' for k in clean)+' WHERE id=%s',list(clean.values())+[rid])
    else:rid=run('INSERT INTO ['+t+'] ('+','.join('['+k+']' for k in clean)+') VALUES ('+','.join('%s' for k in clean)+')',list(clean.values()))
    if not form.errors:
     run('INSERT INTO change_log (username,table_name,record_id,changed_at,before_json,after_json) VALUES (%s,%s,%s,%s,%s,%s)',[request.user.username,t,rid,datetime.datetime.now().isoformat(),json.dumps(row,default=str),json.dumps(clean,default=str)])
     messages.success(request,'Record saved.');return redirect('/records/'+t+'/')
 related={}
 if t in ['projects','institutions'] and rid:
  key='project_id' if t=='projects' else 'institution_id'
  for child in ['transformers','lines']:related[child]=query('SELECT * FROM '+child+' WHERE '+key+'=%s',[rid])
 linked_institutions=query('SELECT id,institution_name FROM institutions WHERE project_id=%s ORDER BY institution_name',[rid]) if t=='projects' and rid else []
 return render(request,'edit.html',context(title=('Edit ' if rid else 'Add ')+LABELS[t].lower(),form=form,t=t,rid=rid,related=related,linked_institutions=linked_institutions,can_edit=True))

def grid_section(title,headers,records):return {'title':title,'headers':headers,'rows':records}
def report_data(kind,params):
 district=params.get('district_id','');start=params.get('start') or today();end=params.get('end') or today()
 for d in [start,end]:datetime.date.fromisoformat(d)
 if start>end:raise ValueError('The start date must be before the end date.')
 base={'title':REPORTS[kind],'start':start,'end':end,'captured':localnow().isoformat(timespec='seconds'),'notes':'','sections':[],'source':'Current database snapshot. Period dates filter dated events; work-in-progress uses current recorded status, not reconstructed historical status. Missing completion dates and updates require staff review. Fleet data was initially captured on 13 November 2026; verify its last-reviewed dates.'}
 if kind in ['projects','institutions','enquiries','fleet']:
  rs=select_records(kind,params);cols=[c['name'] for c in columns(kind) if c['name']!='id' and not c['name'].endswith('_id')]+(['district'] if kind!='fleet' else [])+(['project_name'] if kind=='institutions' else [])
  base['sections']=[grid_section(REPORTS[kind],[x.replace('_',' ').title() for x in cols],[[r.get(c) for c in cols] for r in rs])];return base
 ps=select_records('projects',params);ins=select_records('institutions',{'district_id':district})
 if kind=='quality':
  issues=[]
  for p in ps:
   for field in ['district_id','category','status']:
    if not p.get(field):issues.append([p['id'],p['project_name'],field,'Missing value'])
   for field in ['estimated_cost','actual_cost']:
    if p.get(field) and money(p[field]) is None:issues.append([p['id'],p['project_name'],field,'Needs numeric/currency review: '+str(p[field])])
  codes=collections.Counter(p.get('ace_number') for p in ps if p.get('ace_number'))
  for p in ps:
   if codes.get(p.get('ace_number'),0)>1:issues.append([p['id'],p['project_name'],'ace_number','Code is repeated; confirm identity'])
  base['sections']=[grid_section('Records requiring review',['Project ID','Project','Field','Issue'],issues)];return base
 if kind=='costs':
  base['source']='Amounts are shown as recorded. Currency is unconfirmed; no portfolio financial total is calculated.'
  base['sections']=[grid_section('Cost comparison',['Project','District','Estimated (recorded)','Actual (recorded)','Variance, same-currency only'],[[p['project_name'],p.get('district'),p.get('estimated_cost'),p.get('actual_cost'),money(p['actual_cost'])-money(p['estimated_cost']) if p.get('cost_currency') and money(p.get('actual_cost')) is not None and money(p.get('estimated_cost')) is not None else 'Confirm currency'] for p in ps])];return base
 def inperiod(v):return bool(v) and start<=str(v)[:10]<=end
 ds=sorted(set([i.get('district') or 'Unassigned' for i in ins]+[p.get('district') or 'Unassigned' for p in ps]))
 metrics=[]
 for label,objects,predicate in [
  ('Institutions physically completed this period',ins,lambda x:inperiod(x.get('physical_completion_date'))),
  ('Institutions energised this period',ins,lambda x:inperiod(x.get('energized_date'))),
  ('Institutions with VCC this period',ins,lambda x:inperiod(x.get('vcc_date'))),
  ('Grid projects in progress',ps,lambda x:tech(x.get('category'))=='Grid' and status(x.get('status'))=='In progress'),
  ('Solar projects in progress',ps,lambda x:tech(x.get('category'))=='Solar' and status(x.get('status'))=='In progress'),
  ('Solar projects energised this period',ps,lambda x:tech(x.get('category'))=='Solar' and inperiod(x.get('energized_date'))),
  ('Biogas projects in progress',ps,lambda x:tech(x.get('category'))=='Biogas' and status(x.get('status'))=='In progress'),
  ('Biogas projects commissioned this period',ps,lambda x:tech(x.get('category'))=='Biogas' and inperiod(x.get('energized_date'))),
  ('Micro hydro projects in progress',ps,lambda x:tech(x.get('category'))=='Micro hydro' and status(x.get('status'))=='In progress')]:
  vals=[sum(1 for x in objects if (x.get('district') or 'Unassigned')==d and predicate(x)) for d in ds];metrics.append([label]+vals+[sum(vals)])
 base['sections'].append(grid_section('Summary by district',['Measure']+ds+['Total'],metrics))
 def detail(p):
  ls=query('SELECT * FROM lines WHERE project_id=%s',[p['id']]);tx=query('SELECT * FROM transformers WHERE project_id=%s',[p['id']])
  scope='; '.join(str(x['line_type'])+': '+str(x['value_recorded']) for x in ls if str(x['value_recorded']) not in ['0','0.0','None'])
  transformers='; '.join(str(x['quantity_recorded'])+' × '+str(x['capacity_kva'])+'kVA / '+str(x['voltage_kv'])+'kV' for x in tx if str(x['quantity_recorded']) not in ['0','0.0','None'])
  return [p['project_name'],p.get('ace_number'),p.get('households_access'),scope,transformers,p.get('estimated_cost'),p.get('actual_cost'),p.get('weekly_progress'),p.get('outstanding_materials'),p.get('target_completion_date')]
 hdr=['Project','ACE number','Households','Lines (recorded)','Transformers','Budget (recorded)','Actual (recorded)','Progress / work this week','Outstanding materials','Target date']
 base['sections'].append(grid_section('Physically completed projects this period',hdr,[detail(p) for p in ps if inperiod(p.get('physical_completion_date'))]))
 base['sections'].append(grid_section('Energised / commissioned projects this period',hdr,[detail(p) for p in ps if inperiod(p.get('energized_date'))]))
 for technology in ['Grid','Solar','Biogas','Micro hydro']:
  for d in ds:
   subset=[p for p in ps if tech(p.get('category'))==technology and (p.get('district') or 'Unassigned')==d and (status(p.get('status'))=='In progress' or status(p.get('status'))=='Complete' and not p.get('vcc_date'))]
   if subset:base['sections'].append(grid_section(technology+' works and pending VCC — '+d,hdr,[detail(p) for p in subset]))
 fleet=query('SELECT * FROM fleet ORDER BY id');by=collections.defaultdict(list)
 for f in fleet:by[f['vehicle_type']].append(f)
 base['sections'].append(grid_section('Vehicle performance',['Vehicle type','Fleet strength','In service','Out of service'],[[k,len(v),sum(x['condition']=='Runner' for x in v),sum(x['condition']!='Runner' for x in v)] for k,v in by.items()]))
 base['sections'].append(grid_section('Vehicle defects',['Vehicle','Registration','Licence','Condition','Defects'],[[f.get(k) for k in ['vehicle_type','registration','licence_status','condition','defects']] for f in fleet]))
 return base

class WeeklyForm(forms.Form):
 title=forms.CharField(initial='Manicaland provincial weekly report')
 start=forms.DateField(widget=forms.DateInput(attrs={'type':'date'}))
 end=forms.DateField(widget=forms.DateInput(attrs={'type':'date'}))
 district_id=forms.ChoiceField(required=False,label='District')
 notes=forms.CharField(required=False,label='Management comments / sign-off',widget=forms.Textarea(attrs={'rows':4}))
 def clean(self):
  c=super().clean()
  if c.get('start') and c.get('end') and c['start']>c['end']:raise forms.ValidationError('End date must be on or after start date.')
  return c

@login_required
def reports(request):
 current=localnow().date();form=WeeklyForm(request.POST if request.method=='POST' else None,initial={'start':current-datetime.timedelta(days=current.weekday()),'end':current})
 form.fields['district_id'].choices=[('','All districts')]+[(d['id'],d['district_name'] or '(blank)') for d in district_rows()]
 if request.method=='POST':
  if not allowed(request.user):return HttpResponseForbidden()
  if form.is_valid():
   c=form.cleaned_data;params={k:str(v) for k,v in c.items()};payload=report_data('weekly',params);payload['title']=c['title'];payload['notes']=c['notes']
   rid=run('INSERT INTO weekly_reports (title,period_start,period_end,created_at,created_by,payload,source_kind) VALUES (%s,%s,%s,%s,%s,%s,%s)',[c['title'],str(c['start']),str(c['end']),payload['captured'],request.user.username,json.dumps(payload),'generated']);return redirect('/reports/'+str(rid)+'/')
 return render(request,'reports.html',context(title='Reports & exports',kinds=REPORTS,form=form,saved=query('SELECT id,title,period_start,period_end,created_at,source_kind FROM weekly_reports ORDER BY id DESC'),can_edit=allowed(request.user)))

@login_required
def report_view(request,rid):
 rs=query('SELECT * FROM weekly_reports WHERE id=%s',[rid])
 if not rs:raise Http404()
 p=json.loads(rs[0]['payload']);return render(request,'report.html',context(title=p['title'],report=p,rid=rid,can_edit=allowed(request.user)))

def xlsx_bytes(sections):
 # Standard OOXML with literal strings: formula-looking source values cannot execute.
 b=io.BytesIO();ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
 with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
  ct=['<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>','<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'];sheets=[];rels=['<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>']
  z.writestr('xl/styles.xml',f'<styleSheet xmlns="{ns}"><fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="11"/><name val="Calibri"/></font></fonts><fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill><fill><patternFill patternType="solid"><fgColor rgb="FF195C49"/><bgColor indexed="64"/></patternFill></fill></fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="2"><xf fontId="0" fillId="0" borderId="0" xfId="0" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf><xf fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1" applyAlignment="1"><alignment vertical="top" wrapText="1"/></xf></cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
  for i,s in enumerate(sections,1):
   ct.append(f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>');name=re.sub(r'[\\/*?:\[\]]',' ',s['title'])[:25]+' '+str(i)
   sheets.append(f'<sheet name="{escape(name,chr(34) and {chr(34):"&quot;"})}" sheetId="{i}" r:id="rId{i}"/>');rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>')
   xml=[]
   for ri,row in enumerate([s['headers']]+s['rows'],1):
    cs=[]
    for ci,v in enumerate(row,1):
     n=ci;letter=''
     while n:n,a=divmod(n-1,26);letter=chr(65+a)+letter
     ref=f'{letter}{ri}';sty=' s="1"' if ri==1 else ''
     if isinstance(v,(int,float)):cs.append(f'<c r="{ref}"{sty}><v>{v}</v></c>')
     else:
      txt=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f]','',str(v if v is not None else ''))[:32767];cs.append(f'<c r="{ref}"{sty} t="inlineStr"><is><t xml:space="preserve">{escape(txt)}</t></is></c>')
    xml.append(f'<row r="{ri}">'+''.join(cs)+'</row>')
   z.writestr(f'xl/worksheets/sheet{i}.xml',f'<worksheet xmlns="{ns}"><sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews><cols><col min="1" max="{len(s["headers"])}" width="26" customWidth="1"/></cols><sheetData>'+''.join(xml)+'</sheetData></worksheet>')
  z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'+''.join(ct)+'</Types>')
  z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
  z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'+''.join(sheets)+'</sheets></workbook>');z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'+''.join(rels)+'</Relationships>')
 return b.getvalue()

def docx_bytes(p):
 from docx import Document
 from docx.shared import Inches,Pt
 from docx.enum.section import WD_ORIENT
 from docx.oxml import OxmlElement
 d=Document();sec=d.sections[0];sec.orientation=WD_ORIENT.LANDSCAPE;sec.page_width=Inches(11.7);sec.page_height=Inches(8.3);sec.left_margin=sec.right_margin=Inches(.55)
 d.styles['Normal'].font.name='Calibri';d.styles['Normal'].font.size=Pt(10)
 d.add_heading('MANICALAND PROVINCE',0);d.add_heading(p['title'],1);d.add_paragraph(p['start']+' to '+p['end']);d.add_paragraph(p.get('source',''))
 if p.get('notes'):d.add_heading('Management comments',2);d.add_paragraph(p['notes'])
 for s in p['sections']:
  d.add_heading(s['title'],2)
  if not s['rows']:d.add_paragraph('No records for this selection.');continue
  # Wide operational tables become readable project blocks; Excel retains tabular detail.
  if len(s['headers'])>7:
   for row in s['rows']:
    d.add_heading(str(row[0] or 'Unnamed record'),3)
    for h,v in zip(s['headers'][1:],row[1:]):
     if v not in [None,'']:d.add_paragraph(str(h)+': '+str(v))
  else:
   t=d.add_table(rows=1,cols=len(s['headers']));t.style='Light Shading Accent 1'
   for cell,h in zip(t.rows[0].cells,s['headers']):cell.text=str(h)
   repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
   for row in s['rows']:
    for cell,v in zip(t.add_row().cells,row):cell.text=str(v if v is not None else '')
 b=io.BytesIO();d.save(b);return b.getvalue()

@login_required
def export(request,kind,fmt,rid=None):
 if fmt not in ['xlsx','docx']:raise Http404()
 if rid:
  rs=query('SELECT * FROM weekly_reports WHERE id=%s',[rid])
  if not rs:raise Http404()
  if rs[0]['source_kind']=='reference' and fmt=='docx':return FileResponse(open(settings.BASE_DIR/'data/weekly_reference.docx','rb'),as_attachment=True,filename='Weekly-report-13-November-2026.docx')
  p=json.loads(rs[0]['payload'])
 else:
  if kind not in REPORTS:raise Http404()
  try:p=report_data(kind,request.GET)
  except ValueError as e:return HttpResponse(str(e),status=400)
 payload=xlsx_bytes([grid_section('Report information',['Field','Value'],[['Report',p['title']],['Period start',p['start']],['Period end',p['end']],['Captured',p.get('captured','')],['Source',p.get('source','')],['Comments',p.get('notes','')]])]+p['sections']) if fmt=='xlsx' else docx_bytes(p)
 response=HttpResponse(payload,content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' if fmt=='xlsx' else 'application/vnd.openxmlformats-officedocument.wordprocessingml.document');response['Content-Disposition']='attachment; filename="EnergyDesk-'+kind+'.'+fmt+'"';return response

@login_required
def static_css(request):return FileResponse(open(settings.BASE_DIR/'static/app.css','rb'),content_type='text/css')

@login_required
@require_POST
def backup(request):
 if not request.user.is_superuser:return HttpResponseForbidden()
 b=io.BytesIO()
 import tempfile
 with tempfile.TemporaryDirectory() as tmp:
  path=Path(tmp)/'energy.sqlite3';src=sqlite3.connect(settings.DATABASES['default']['NAME']);dest=sqlite3.connect(path);src.backup(dest);dest.close();src.close()
  with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:z.write(path,'energy.sqlite3');z.write(settings.BASE_DIR/'data/weekly_reference.docx','weekly_reference.docx')
 response=HttpResponse(b.getvalue(),content_type='application/zip');response['Content-Disposition']='attachment; filename="EnergyDesk-backup.zip"';return response

urlpatterns=[path('',dashboard),path('login/',auth_views.LoginView.as_view(template_name='login.html')),path('logout/',auth_views.LogoutView.as_view()),path('admin/',admin.site.urls),path('static/admin/<path:path>',serve_static,{'document_root':Path(admin_module.__file__).parent/'static/admin'}),path('records/<str:t>/',register),path('records/<str:t>/new/',edit),path('records/<str:t>/<int:rid>/',edit),path('reports/',reports),path('reports/<int:rid>/',report_view),path('export/<str:kind>/<str:fmt>/',export),path('reports/<int:rid>/export/<str:fmt>/',export,{'kind':'weekly'}),path('assets/app.css',static_css),path('backup/',backup)]
