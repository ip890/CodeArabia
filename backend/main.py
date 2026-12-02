from pathlib import Path
import json, sqlite3, hashlib, secrets, io, zipfile, html, os, re, statistics
from datetime import datetime, timezone
from html.parser import HTMLParser
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
ROOT=Path(__file__).resolve().parents[1]; FRONT=ROOT/'frontend'; DATA=FRONT/'data'; PDF=ROOT/'pdfs'; DB=ROOT/'backend'/'codearabia.db'
app=FastAPI(title='CodeArabia Omega Pro',version='7.0.0',description='Adaptive Arabic-first frontend learning platform')
app.add_middleware(CORSMiddleware,allow_origins=['*'],allow_methods=['*'],allow_headers=['*'])
app.mount('/assets',StaticFiles(directory=FRONT/'assets'),name='assets'); app.mount('/data',StaticFiles(directory=DATA),name='data'); app.mount('/pdfs',StaticFiles(directory=PDF),name='pdfs')

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; return c

def init():
    c=db(); c.executescript('''CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,password TEXT,name TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id INTEGER,created TEXT);
    CREATE TABLE IF NOT EXISTS progress(user_id INTEGER,lesson_id TEXT,xp INTEGER DEFAULT 0,completed INTEGER DEFAULT 0,completed_at TEXT,PRIMARY KEY(user_id,lesson_id));
    CREATE TABLE IF NOT EXISTS certificates(id TEXT PRIMARY KEY,user_id INTEGER,track TEXT,level TEXT,issued TEXT);
    CREATE TABLE IF NOT EXISTS mastery(user_id INTEGER,skill TEXT,attempts INTEGER DEFAULT 0,correct INTEGER DEFAULT 0,confidence INTEGER DEFAULT 0,last_seen TEXT,PRIMARY KEY(user_id,skill));
    CREATE TABLE IF NOT EXISTS exam_attempts(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,score INTEGER,total INTEGER,passed INTEGER,created TEXT);
    CREATE TABLE IF NOT EXISTS submissions(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id INTEGER,project_id TEXT,score INTEGER,feedback TEXT,created TEXT);
    '''); c.commit(); c.close()
init()
# Lightweight SQLite migrations for upgrades from earlier Omega Pro builds.
def migrate():
    c=db()
    cols={r['name'] for r in c.execute('PRAGMA table_info(progress)').fetchall()}
    if 'completed_at' not in cols:
        c.execute('ALTER TABLE progress ADD COLUMN completed_at TEXT')
    c.commit(); c.close()
migrate()

def j(name): return json.loads((DATA/name).read_text(encoding='utf-8'))
def hp(s): return hashlib.sha256(s.encode()).hexdigest()
class Auth(BaseModel): email:str; password:str; name:str|None=None
class Progress(BaseModel): token:str|None=''; lesson_id:str; xp:int=0; completed:bool=True
class AI(BaseModel): prompt:str; context:dict|None=None
class CertificateRequest(BaseModel): token:str; track:str='Frontend Development'; level:str='Professional Certificate'
class Attempt(BaseModel): token:str; skill:str; correct:bool; confidence:int=50
class Exam(BaseModel): token:str; answers:list[int]
class Evaluation(BaseModel): token:str; project_id:str; html:str=''; css:str=''; js:str=''
@app.get('/',response_class=HTMLResponse)
def home(): return (FRONT/'index.html').read_text(encoding='utf-8')
@app.get('/manifest.webmanifest')
def manifest(): return FileResponse(FRONT/'manifest.webmanifest',media_type='application/manifest+json')
@app.get('/favicon.ico')
def fav(): return FileResponse(FRONT/'assets/favicon.ico',media_type='image/vnd.microsoft.icon')
@app.get('/favicon.svg')
def favsvg(): return FileResponse(FRONT/'assets/favicon.svg',media_type='image/svg+xml')
@app.get('/health')
def health(): return {'status':'ok','version':'7.0.0','engine':'adaptive-learning-v3','validator':'html-css-js-static'}
@app.get('/api/lessons')
def lessons(): return j('lessons.json')
@app.get('/api/tags')
def tags(): return j('tags.json')
@app.get('/api/chapters')
def chapters(): return j('chapters.json')
@app.get('/api/projects')
def projects(): return j('projects.json')
@app.get('/api/curriculum/stats')
def curriculum_stats():
    return {'lessons':len(j('lessons.json')),'chapters':len(j('chapters.json')),'tracks':3,'lessons_per_level':20,'projects':len(j('projects.json')),'books':len(j('chapters.json'))}
@app.post('/api/auth/register')
def register(a:Auth):
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',a.email): raise HTTPException(422,'البريد الإلكتروني غير صالح')
    if len(a.password)<8: raise HTTPException(422,'كلمة المرور يجب أن تكون 8 أحرف على الأقل')
    c=db()
    try:
        cur=c.execute('INSERT INTO users(email,password,name,created) VALUES(?,?,?,?)',(a.email.lower().strip(),hp(a.password),a.name or a.email.split('@')[0],datetime.now(timezone.utc).isoformat())); uid=cur.lastrowid
    except sqlite3.IntegrityError: c.close(); raise HTTPException(409,'البريد مسجل بالفعل')
    t=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES(?,?,?)',(t,uid,datetime.now(timezone.utc).isoformat())); c.commit(); c.close()
    return {'token':t,'user':{'id':uid,'email':a.email.lower().strip(),'name':a.name or a.email.split('@')[0]}}
@app.post('/api/auth/login')
def login(a:Auth):
    c=db(); u=c.execute('SELECT * FROM users WHERE email=? AND password=?',(a.email.lower().strip(),hp(a.password))).fetchone()
    if not u: c.close(); raise HTTPException(401,'بيانات الدخول غير صحيحة')
    t=secrets.token_urlsafe(32); c.execute('INSERT INTO sessions VALUES(?,?,?)',(t,u['id'],datetime.now(timezone.utc).isoformat())); c.commit(); c.close()
    return {'token':t,'user':{'id':u['id'],'email':u['email'],'name':u['name']}}
def user(token):
    if not token:return None
    c=db(); u=c.execute('SELECT u.* FROM users u JOIN sessions s ON s.user_id=u.id WHERE s.token=?',(token,)).fetchone(); c.close(); return u
@app.post('/api/progress')
def save_progress(p:Progress):
    u=user(p.token or '');
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); now=datetime.now(timezone.utc).isoformat(); c.execute('''INSERT INTO progress(user_id,lesson_id,xp,completed,completed_at) VALUES(?,?,?,?,?) ON CONFLICT(user_id,lesson_id) DO UPDATE SET xp=MAX(progress.xp,excluded.xp),completed=MAX(progress.completed,excluded.completed),completed_at=CASE WHEN excluded.completed=1 THEN excluded.completed_at ELSE progress.completed_at END''',(u['id'],p.lesson_id,p.xp,1 if p.completed else 0,now if p.completed else None)); c.commit(); c.close(); return {'ok':True}
@app.get('/api/progress')
def get_progress(token:str):
    u=user(token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); rows=c.execute('SELECT lesson_id,xp,completed,completed_at FROM progress WHERE user_id=?',(u['id'],)).fetchall(); c.close(); return [dict(r) for r in rows]
@app.get('/api/dashboard')
def dashboard(token:str):
    u=user(token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); p=c.execute('SELECT COUNT(*) n,COALESCE(SUM(xp),0) xp FROM progress WHERE user_id=? AND completed=1',(u['id'],)).fetchone(); m=c.execute('SELECT * FROM mastery WHERE user_id=?',(u['id'],)).fetchall(); s=c.execute('SELECT COUNT(*) n FROM submissions WHERE user_id=?',(u['id'],)).fetchone()['n']; c.close()
    mastery=round(statistics.mean([min(100,round((r['correct']/max(1,r['attempts']))*70+r['confidence']*.3)) for r in m])) if m else 0
    return {'name':u['name'],'completed':p['n'],'xp':p['xp'],'mastery':mastery,'skills':len(m),'submissions':s,'next':'Challenge' if mastery>=85 else 'Practice' if mastery>=65 else 'Foundation'}
@app.post('/api/engine/attempt')
def attempt(a:Attempt):
    u=user(a.token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); now=datetime.now(timezone.utc).isoformat(); row=c.execute('SELECT * FROM mastery WHERE user_id=? AND skill=?',(u['id'],a.skill)).fetchone()
    if row: c.execute('UPDATE mastery SET attempts=attempts+1,correct=correct+?,confidence=MIN(100,ROUND((confidence*attempts+?)/(attempts+1))),last_seen=? WHERE user_id=? AND skill=?',(1 if a.correct else 0,max(0,min(100,a.confidence)),now,u['id'],a.skill))
    else: c.execute('INSERT INTO mastery VALUES(?,?,?,?,?,?)',(u['id'],a.skill,1,1 if a.correct else 0,max(0,min(100,a.confidence)),now))
    c.commit(); c.close(); return {'ok':True}
@app.get('/api/engine/mastery')
def mastery(token:str):
    u=user(token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); rows=c.execute('SELECT skill,attempts,correct,confidence,last_seen FROM mastery WHERE user_id=? ORDER BY last_seen DESC',(u['id'],)).fetchall(); c.close(); return [dict(r) for r in rows]
@app.get('/api/engine/next')
def next_action(token:str):
    u=user(token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); rows=c.execute('SELECT attempts,correct,confidence FROM mastery WHERE user_id=?',(u['id'],)).fetchall(); c.close()
    if not rows:return {'mode':'foundation','message':'ابدأ بتشخيص أول مهارة؛ سنبني Learning DNA من أدلتك.'}
    vals=[(r['correct']/max(1,r['attempts']))*70+r['confidence']*.3 for r in rows]; avg=sum(vals)/len(vals)
    return {'mode':'challenge' if avg>=85 else 'practice' if avg>=65 else 'foundation','mastery':round(avg),'message':'ارفع الصعوبة بتحدٍ جديد.' if avg>=85 else 'طبّق المهارة في سياق مختلف.' if avg>=65 else 'ارجع للأساس وأعد التجربة.'}
@app.post('/api/engine/final-exam')
def final_exam(e:Exam):
    u=user(e.token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    correct=[1,2,0,1,2]; total=5; score=sum(1 for i,x in enumerate(e.answers[:5]) if int(x)==correct[i]); passed=score>=4
    c=db(); c.execute('INSERT INTO exam_attempts(user_id,score,total,passed,created) VALUES(?,?,?,?,?)',(u['id'],score,total,1 if passed else 0,datetime.now(timezone.utc).isoformat())); c.commit(); c.close()
    return {'score':score,'total':total,'passed':passed,'message':'نجحت. أصبحت مؤهلًا لإصدار الشهادة.' if passed else 'لم تصل إلى 4/5. راجع نقاط الضعف وأعد الاختبار.'}

class HTMLAudit(HTMLParser):
    def __init__(self): super().__init__(); self.tags=[]; self.attrs={}; self.text=''; self.h1=0; self.images=0; self.alt_missing=0; self.buttons=0; self.links=0
    def handle_starttag(self,tag,attrs):
        self.tags.append(tag); d=dict(attrs); self.attrs[tag]=d; self.images+=tag=='img'; self.alt_missing += tag=='img' and not d.get('alt'); self.h1+=tag=='h1'; self.buttons+=tag=='button'; self.links+=tag=='a'
    def handle_data(self,data): self.text += data

def evaluate_code(html_code,css_code,js_code,project):
    score=100; issues=[]; h=HTMLAudit()
    try:h.feed(html_code)
    except Exception as e: issues.append(('error','HTML غير صالح',str(e))); score-=25
    checks=[]
    def add(ok,pts,title,detail,fix):
        nonlocal score
        checks.append({'ok':ok,'points':pts if ok else 0,'title':title,'detail':detail,'fix':fix})
        if not ok: score-=pts; issues.append(('warning',title,fix))
    add('<!doctype html>' in html_code.lower(),10,'DOCTYPE','وجود DOCTYPE يساعد المتصفح على العمل في وضع المعايير.','أضف <!doctype html> في أول الملف.')
    add(bool(re.search(r'<html[^>]+lang=',html_code,re.I)),8,'لغة الصفحة','تحديد lang يحسن الوصولية ومحركات البحث.','أضف lang إلى html.')
    add(h.h1==1,8,'عنوان H1','يفضل عنوان رئيسي واضح واحد.','اجعل الصفحة تحتوي H1 واحدًا واضحًا.')
    add(h.images==0 or h.alt_missing==0,10,'بدائل الصور','كل صورة محتوى تحتاج alt مناسبًا.','أضف alt وصفيًا للصور.')
    add(bool(re.search(r'<main\b',html_code,re.I)),8,'Main landmark','استخدام main يوضح المحتوى الأساسي.','استخدم <main> للمحتوى الأساسي.')
    add(bool(re.search(r'<meta[^>]+viewport',html_code,re.I)),6,'Viewport','الـviewport أساسي للتجاوب على الهاتف.','أضف meta viewport.')
    add(bool(re.search(r'@media|@container',css_code,re.I)),8,'Responsive CSS','وجود استراتيجية تجاوب.','أضف media/container query مناسبة.')
    add(bool(re.search(r'box-sizing\s*:\s*border-box',css_code,re.I)),5,'Box sizing','يوحد حساب الأبعاد ويقلل مفاجآت التخطيط.','استخدم box-sizing:border-box.')
    add(not bool(re.search(r'!important',css_code)),5,'Cascade discipline','تقليل !important يحافظ على قابلية الصيانة.','حل التعارض بالـcascade أو specificity المناسبة.')
    add(bool(js_code.strip()) or project not in ('task-flow','weather-atlas'),8,'JavaScript intent','وجود سلوك تفاعلي عند الحاجة.','أضف سلوكًا حقيقيًا أو اشرح لماذا لا تحتاج JS.')
    add(not bool(re.search(r'console\.log\s*\(',js_code)),4,'Production console','لا تترك console.log تشخيصية في التسليم النهائي.','احذف console.log أو اجعلها خلف debug flag.')
    add(not bool(re.search(r'innerHTML\s*=\s*[^;]+user|innerHTML\s*=\s*[^;]+input',js_code,re.I)),8,'DOM safety','تجنب حقن HTML من مدخلات المستخدم.','استخدم textContent أو sanitization مناسبًا.')
    score=max(0,min(100,score)); level='Excellent' if score>=90 else 'Strong' if score>=80 else 'Needs work' if score>=60 else 'Foundation'
    
    groups={'Accessibility':checks[:4],'HTML':checks[4:6],'CSS':checks[6:9],'JavaScript':checks[9:]}
    domains={k:round(sum(c['points'] for c in v)/max(1,sum((10 if k=='Accessibility' else 8) for _ in v))*100) if v else 0 for k,v in groups.items()}
    return {'score':score,'level':level,'checks':checks,'issues':issues,'domains':domains,'next':'أعد التسليم بعد إصلاح العناصر الأعلى أثرًا.' if score<90 else 'جاهز لمراجعة بشرية أو تحدٍ أصعب.'}
@app.post('/api/evaluate')
def evaluate(e:Evaluation):
    u=user(e.token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    p=next((x for x in j('projects.json') if x['id']==e.project_id),None)
    if not p: raise HTTPException(404,'المشروع غير موجود')
    result=evaluate_code(e.html,e.css,e.js,e.project_id)
    c=db(); c.execute('INSERT INTO submissions(user_id,project_id,score,feedback,created) VALUES(?,?,?,?,?)',(u['id'],e.project_id,result['score'],json.dumps(result,ensure_ascii=False),datetime.now(timezone.utc).isoformat())); c.commit(); c.close(); return result
@app.get('/api/submissions')
def submissions(token:str):
    u=user(token); 
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); rows=c.execute('SELECT id,project_id,score,created FROM submissions WHERE user_id=? ORDER BY id DESC LIMIT 20',(u['id'],)).fetchall(); c.close(); return [dict(r) for r in rows]
@app.post('/api/ai')
def ai(a:AI):
    # Optional OpenAI-compatible adapter. Never exposes the key to the browser.
    base=os.getenv('AI_BASE_URL','').strip(); key=os.getenv('AI_API_KEY','').strip(); model=os.getenv('AI_MODEL','').strip()
    if base and key and model:
        try:
            import urllib.request
            payload=json.dumps({'model':model,'messages':[{'role':'system','content':'أنت مدرس برمجة عربي. أجب بإرشاد واضح، لا تعط الحل مباشرة إلا عند الطلب.'},{'role':'user','content':a.prompt}], 'temperature':0.2}).encode()
            req=urllib.request.Request(base.rstrip('/')+'/chat/completions',data=payload,headers={'Content-Type':'application/json','Authorization':'Bearer '+key},method='POST')
            with urllib.request.urlopen(req,timeout=20) as r: data=json.loads(r.read().decode()); msg=data['choices'][0]['message']['content']
            return {'ok':True,'provider':'openai-compatible','response':{'message':msg,'answer':msg,'steps':[],'hint':'اختبر الفكرة بنفسك ثم أعد المحاولة.','example':''}}
        except Exception as ex:
            return {'ok':False,'provider':'fallback','response':{'message':'تعذر الاتصال بمزود الذكاء الاصطناعي، لذلك استخدمت وضع الشرح المحلي.','answer':f'السؤال: {a.prompt}','steps':['حدد المفهوم','اكتب أصغر مثال','اختبر حالة مختلفة','فسّر النتيجة'],'hint':'لا تبدأ بنسخ الحل؛ اشرح السبب أولًا.','example':(a.context or {}).get('example','')}}
    return {'ok':True,'provider':'local-guided','format':'codearabia-ai-v2','response':{'message':'ابدأ من السبب لا من الخطأ فقط.','answer':f'السؤال: {a.prompt}','steps':['حدد المفهوم الذي لم يتضح','اكتب مثالًا صغيرًا','غيّر حالة واحدة وراقب النتيجة','اختبر ثم فسّر ما حدث'],'hint':'حاول بنفسك قبل طلب الحل الكامل.','example':(a.context or {}).get('example','// اكتب المثال بنفسك')}}
@app.get('/api/project/{pid}/zip')
def pzip(pid:str):
    p=next((x for x in j('projects.json') if x['id']==pid),None)
    if not p: raise HTTPException(404,'Project not found')
    b=io.BytesIO(); z=zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED)
    for fn,txt in p['files'].items(): z.writestr(pid+'/'+fn,txt)
    z.writestr(pid+'/README.md',f'# {p["title"]}\n\n{p["description"]}\n')
    z.close(); b.seek(0); return StreamingResponse(b,media_type='application/zip',headers={'Content-Disposition':f'attachment; filename={pid}.zip'})
@app.post('/api/certificates/issue')
def issue(req:CertificateRequest):
    u=user(req.token)
    if not u: raise HTTPException(401,'سجل الدخول أولاً')
    c=db(); count=c.execute('SELECT COUNT(*) n FROM progress WHERE user_id=? AND completed=1',(u['id'],)).fetchone()['n']; passed=c.execute('SELECT 1 FROM exam_attempts WHERE user_id=? AND passed=1 ORDER BY id DESC LIMIT 1',(u['id'],)).fetchone()
    if count<180 or not passed: c.close(); raise HTTPException(403,f'شروط الشهادة غير مكتملة: الدروس {count}/180، والاختبار النهائي يجب أن يكون ناجحًا.')
    cid=secrets.token_hex(8); now=datetime.now(timezone.utc).isoformat(); c.execute('INSERT INTO certificates VALUES(?,?,?,?,?)',(cid,u['id'],req.track,req.level,now)); c.commit(); c.close(); return {'id':cid,'name':u['name']}
@app.get('/api/certificates/{cid}/pdf')
def cert(cid:str):
    c=db(); r=c.execute('SELECT c.*,u.name FROM certificates c JOIN users u ON u.id=c.user_id WHERE c.id=?',(cid,)).fetchone(); c.close()
    if not r: raise HTTPException(404,'Certificate not found')
    from weasyprint import HTML
    base=os.getenv('PUBLIC_BASE_URL','http://127.0.0.1:8000').rstrip('/'); verify_url=f'{base}/certificate/{cid}'
    # Simple inline QR generated with qrcode; Arabic shaping is handled by browser/WeasyPrint.
    import qrcode,base64
    qr=qrcode.make(verify_url); qb=io.BytesIO(); qr.save(qb,format='PNG'); qr64=base64.b64encode(qb.getvalue()).decode()
    doc=f'''<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>@page{{size:A4 landscape;margin:0}}*{{box-sizing:border-box}}body{{margin:0;font-family:"Noto Sans Arabic",sans-serif;background:#071016;color:#edf7f4}}.sheet{{width:100vw;height:100vh;padding:38px;display:flex;align-items:center;justify-content:center}}.card{{width:92%;height:82%;border:3px solid #20d69a;border-radius:28px;background:linear-gradient(135deg,#0d171f,#071016);padding:44px;text-align:center;position:relative}}h1{{color:#20d69a;letter-spacing:2px;font-size:30px;margin:0}}.eyebrow{{color:#9fb1b8;letter-spacing:3px;font-size:13px;margin:12px}}.name{{font-size:32px;font-weight:800;margin:28px 0 8px}}.track{{font-size:17px;color:#b8c8cd}}.meta{{margin-top:18px;color:#82969f;font-size:11px}}.seal{{position:absolute;left:50px;bottom:40px;width:92px;height:92px;border:2px solid #20d69a;border-radius:50%;display:grid;place-items:center;color:#20d69a;font-weight:900;font-size:11px}}.qr{{position:absolute;right:50px;bottom:38px;width:95px;height:95px}}.sig{{position:absolute;bottom:58px;left:50%;transform:translateX(-50%);color:#dce9e7;font-size:11px}}.line{{width:190px;height:1px;background:#20d69a;margin:6px auto}}</style></head><body><div class="sheet"><div class="card"><h1>CODEARABIA OMEGA PRO</h1><div class="eyebrow">شهادة إتمام احترافية</div><div class="name">{html.escape(r['name'])}</div><div class="track">{html.escape(r['track'])} — {html.escape(r['level'])}</div><div class="meta">رقم الشهادة: {html.escape(r['id'])} · تاريخ الإصدار: {html.escape(r['issued'][:10])}</div><div class="sig">أكاديمية CodeArabia<div class="line"></div>التوقيع الرسمي</div><div class="seal">VERIFIED<br>ACADEMY</div><img class="qr" src="data:image/png;base64,{qr64}"></div></div></body></html>'''
    out=HTML(string=doc,base_url=str(ROOT)).write_pdf(); return StreamingResponse(io.BytesIO(out),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename=certificate-{cid}.pdf'})
@app.get('/certificate/{cid}',response_class=HTMLResponse)
def verify(cid:str):
    c=db(); r=c.execute('SELECT c.*,u.name FROM certificates c JOIN users u ON u.id=c.user_id WHERE c.id=?',(cid,)).fetchone(); c.close()
    if not r: raise HTTPException(404,'Certificate not found')
    return f'''<!doctype html><html lang="ar" dir="rtl"><meta name="viewport" content="width=device-width,initial-scale=1"><title>التحقق من الشهادة</title><body style="margin:0;min-height:100vh;background:#071016;color:#edf7f4;font-family:system-ui;display:grid;place-items:center"><main style="width:min(680px,90vw);padding:48px;border:2px solid #20d69a;border-radius:28px;background:#0d171f;text-align:center"><div style="font-size:52px;color:#20d69a">&lt;/&gt;</div><h1 style="color:#20d69a">CODEARABIA OMEGA PRO</h1><h2>شهادة موثقة ✓</h2><h3>{html.escape(r['name'])}</h3><p>{html.escape(r['track'])} — {html.escape(r['level'])}</p><p style="color:#9fb1b8">Certificate ID: {html.escape(r['id'])}</p><a style="color:#20d69a" href="/api/certificates/{html.escape(r['id'])}/pdf">تحميل الشهادة PDF</a></main></body></html>'''
