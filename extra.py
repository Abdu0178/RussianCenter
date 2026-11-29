import upgrades
import json, secrets, datetime, base64, os, io
from urllib.parse import parse_qs,urlparse
LEVELS=['A1','A2','B1','B2','C1','C2']
# Demonstration material; commission must approve before real exams.
SEEDS=[('A1','Знакомство','Анна живёт в Москве. Она изучает русский язык.','Где живёт Анна?',['В Москве','В Казани','В Омске'],0,'Представьтесь: имя, город, интересы.'),('A2','Путешествие','Иван едет в Казань на поезде. Билет он купил вчера.','На чём едет Иван?',['На автобусе','На поезде','На самолёте'],1,'Опишите поездку.'),('B1','Работа','Мария работает удалённо, поэтому экономит время на дороге.','Почему Мария экономит время?',['Работает дома','Ездит быстрее','Не работает'],0,'Объясните плюсы удалённой работы.'),('B2','Образование','Новые методы обучения развивают самостоятельность, однако требуют подготовки преподавателей.','Какое условие названо?',['Отмена занятий','Подготовка преподавателей','Сокращение курса'],1,'Аргументируйте пользу самостоятельного обучения.'),('C1','Городская среда','Развитие общественного транспорта способно снизить нагрузку на дороги при условии его доступности.','Какое условие существенно?',['Доступность транспорта','Рост цен','Уменьшение маршрутов'],0,'Предложите меры улучшения городской среды.'),('C2','Язык и культура','Языковые нормы меняются вследствие общественных процессов, но сохраняют преемственность культурной традиции.','Как соотносятся изменения и традиция?',['Полностью исключают друг друга','Сосуществуют','Не связаны'],1,'Проанализируйте взаимосвязь языка и культуры.')]
def init(c):
 c.executescript('''CREATE TABLE IF NOT EXISTS groups_rc(id INTEGER PRIMARY KEY,title TEXT,teacher_id INTEGER REFERENCES users(id)); CREATE TABLE IF NOT EXISTS members_rc(group_id INTEGER REFERENCES groups_rc(id),user_id INTEGER REFERENCES users(id),PRIMARY KEY(group_id,user_id)); CREATE TABLE IF NOT EXISTS content_rc(id INTEGER PRIMARY KEY,kind TEXT,title TEXT,body TEXT,level TEXT,group_id INTEGER,author INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS homework_rc(id INTEGER PRIMARY KEY,content_id INTEGER REFERENCES content_rc(id),user_id INTEGER REFERENCES users(id),body TEXT,score INTEGER,feedback TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS exam_rc(id INTEGER PRIMARY KEY,level TEXT,title TEXT,reading TEXT,listening TEXT,writing TEXT,speaking TEXT,questions TEXT,pass_score INTEGER,min_score INTEGER,author INTEGER); CREATE TABLE IF NOT EXISTS results_rc(id INTEGER PRIMARY KEY,exam_id INTEGER REFERENCES exam_rc(id),user_id INTEGER REFERENCES users(id),reading INTEGER,listening INTEGER,writing INTEGER,speaking INTEGER,written TEXT,audio TEXT,status TEXT,feedback TEXT,expert INTEGER,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS cert_rc(id INTEGER PRIMARY KEY,number TEXT UNIQUE,result_id INTEGER UNIQUE REFERENCES results_rc(id),user_id INTEGER REFERENCES users(id),level TEXT,status TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS appeal_rc(id INTEGER PRIMARY KEY,result_id INTEGER REFERENCES results_rc(id),user_id INTEGER REFERENCES users(id),body TEXT,status TEXT,decision TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS audit_rc(id INTEGER PRIMARY KEY,actor INTEGER,action TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP); CREATE TABLE IF NOT EXISTS profile_rc(user_id INTEGER PRIMARY KEY REFERENCES users(id),country TEXT,level TEXT);''')
 c.executescript('CREATE TABLE IF NOT EXISTS group_codes_rc(group_id INTEGER PRIMARY KEY REFERENCES groups_rc(id),code TEXT UNIQUE NOT NULL);')
 for g in c.execute('SELECT id FROM groups_rc').fetchall():
  if not c.execute('SELECT 1 FROM group_codes_rc WHERE group_id=?',(g['id'],)).fetchone():
   c.execute('INSERT INTO group_codes_rc(group_id,code) VALUES(?,?)',(g['id'],secrets.token_hex(5).upper()))
 if not c.execute('SELECT 1 FROM exam_rc').fetchone():
  for l,t,txt,q,opts,a,p in SEEDS:
   qs=json.dumps([[q,opts,a],['Какое утверждение верно?',[txt,'В тексте говорится о другой теме'],0]],ensure_ascii=False)
   c.execute('INSERT INTO exam_rc(level,title,reading,listening,writing,speaking,questions,pass_score,min_score,author) VALUES(?,?,?,?,?,?,?,?,?,?)',(l,t,txt,txt,p,p,qs,70,50,0))
   c.execute('INSERT INTO content_rc(kind,title,body,level,group_id,author) VALUES(?,?,?,?,?,?)',('lesson',t,txt+'\n'+p,l,0,0))
def rows(c,s,a=()):return [dict(x) for x in c.execute(s,a)]
def log(c,u,s):c.execute('INSERT INTO audit_rc(actor,action) VALUES(?,?)',(u['id'],s))
def staff(u):return u['role'] in ('teacher','admin')
def get(h,c,u,path):
 p=path.split('/')[-1]
 if p=='verify':
  n=parse_qs(urlparse(h.path).query).get('number',[''])[0]; r=c.execute('SELECT number,level,status,created FROM cert_rc WHERE number=?',(n,)).fetchone();return h.reply(dict(r) if r else {'status':'not_found'})
 if not u:return h.reply({'error':'Войдите в аккаунт'},401)
 uid=u['id']; st=staff(u)
 if p=='content':
  if u['role']=='admin':return h.reply(rows(c,'SELECT * FROM content_rc ORDER BY id DESC'))
  scope='SELECT id FROM groups_rc WHERE teacher_id=?' if st else 'SELECT group_id FROM members_rc WHERE user_id=?'
  return h.reply(rows(c,'SELECT * FROM content_rc WHERE group_id=0 OR author=? OR group_id IN ('+scope+') ORDER BY id DESC',(uid,uid)))
 if p=='groups':
  base='SELECT g.id,g.title,g.teacher_id,u.name AS teacher_name'
  if st:
   return h.reply(rows(c,base+',gc.code FROM groups_rc g JOIN users u ON u.id=g.teacher_id JOIN group_codes_rc gc ON gc.group_id=g.id'+('' if u['role']=='admin' else ' WHERE g.teacher_id=?')+' ORDER BY g.id',() if u['role']=='admin' else (uid,)))
  return h.reply(rows(c,base+' FROM groups_rc g JOIN users u ON u.id=g.teacher_id JOIN members_rc m ON m.group_id=g.id WHERE m.user_id=? ORDER BY g.id',(uid,)))
 if p=='members' and st:
  return h.reply(rows(c,'SELECT m.*,u.name,g.title FROM members_rc m JOIN users u ON u.id=m.user_id JOIN groups_rc g ON g.id=m.group_id'+('' if u['role']=='admin' else ' WHERE g.teacher_id=?'),() if u['role']=='admin' else (uid,)))
 if p=='homework':
  sql='SELECT homework_rc.*,users.name,content_rc.title FROM homework_rc JOIN users ON users.id=user_id JOIN content_rc ON content_rc.id=content_id'; args=()
  if u['role']=='student':sql+=' WHERE user_id=?';args=(uid,)
  elif u['role']=='teacher':sql+=' WHERE user_id IN ('+upgrades.students_sql()+') AND (content_rc.group_id=0 OR content_rc.group_id IN (SELECT id FROM groups_rc WHERE teacher_id=?))';args=(uid,uid)
  return h.reply(rows(c,sql,args))
 if p=='exams':
  r=rows(c,'SELECT * FROM exam_rc');r=[x for x in r if x['author']!=0 or len(json.loads(x['questions']))>=6];
  for x in r:x['questions']=[q[:2] for q in json.loads(x['questions'])]
  return h.reply(r)
 if p=='results':
  sql='SELECT results_rc.*,users.name,exam_rc.level,exam_rc.title FROM results_rc JOIN users ON users.id=user_id JOIN exam_rc ON exam_rc.id=exam_id';args=()
  if u['role']=='student':sql+=' WHERE user_id=?';args=(uid,)
  elif u['role']=='teacher':sql+=' WHERE (user_id IN ('+upgrades.students_sql()+') OR results_rc.id IN (SELECT result_id FROM exam_assignments WHERE teacher_id=?))';args=(uid,uid)
  return h.reply(rows(c,sql+' ORDER BY results_rc.id DESC',args))
 if p=='certs':
  sql='SELECT cert_rc.*,users.name FROM cert_rc JOIN users ON users.id=user_id';args=()
  if u['role']=='student':sql+=' WHERE user_id=?';args=(uid,)
  elif u['role']=='teacher':sql+=' WHERE user_id IN ('+upgrades.students_sql()+')';args=(uid,)
  return h.reply(rows(c,sql,args))
 if p=='appeals':
  sql='SELECT * FROM appeal_rc';args=()
  if u['role']=='student':sql+=' WHERE user_id=?';args=(uid,)
  elif u['role']=='teacher':sql+=' WHERE user_id IN ('+upgrades.students_sql()+')';args=(uid,)
  return h.reply(rows(c,sql,args))
 if p=='audit' and u['role']=='admin':return h.reply(rows(c,'SELECT audit_rc.*,users.name FROM audit_rc LEFT JOIN users ON users.id=actor ORDER BY audit_rc.id DESC'))
 if p=='users' and u['role']=='admin':return h.reply(rows(c,'SELECT id,name,email,role FROM users'))
 if p=='profile':
  r=c.execute('SELECT country,level FROM profile_rc WHERE user_id=?',(uid,)).fetchone();return h.reply(dict(r) if r else {'country':'','level':'A1'})
 return h.reply({'error':'Нет доступа'},403)
def post(h,c,u,path,d):
 p=path.split('/')[-1]; uid=u['id']; st=staff(u)
 def txt(k,n=10000):
  v=d[k].strip();assert 0<len(v)<=n;return v
 def num(k):return int(d[k])
 if p=='placement' and not st:
  answers=d['answers'];assert 0<len(answers)<=6;best=0
  for item in answers:
   r=c.execute('SELECT level,questions FROM exam_rc WHERE id=?',(int(item['id']),)).fetchone();assert r
   if item['answer']==json.loads(r['questions'])[0][2]:best=max(best,LEVELS.index(r['level']))
  return h.reply({'level':LEVELS[best]})
 if p=='profile':
  assert d['level'] in LEVELS;c.execute('DELETE FROM profile_rc WHERE user_id=?',(uid,));c.execute('INSERT INTO profile_rc VALUES(?,?,?)',(uid,txt('country',100),d['level']))
 elif p=='content' and st:
  if u['role']=='teacher' and num('group_id')!=0 and not c.execute('SELECT 1 FROM groups_rc WHERE id=? AND teacher_id=?',(num('group_id'),uid)).fetchone():return h.reply({'error':'Нет доступа к группе'},403)
  assert d['kind'] in ('lesson','homework','schedule','announcement','library','video') and d['level'] in LEVELS+['Все'];c.execute('INSERT INTO content_rc(kind,title,body,level,group_id,author) VALUES(?,?,?,?,?,?)',(d['kind'],txt('title',200),txt('body'),d['level'],num('group_id'),uid))
 elif p=='delete_content' and u['role']=='admin':c.execute('DELETE FROM content_rc WHERE id=? AND kind<>?',(num('id'),'homework'))
 elif p=='groups' and st:
  title=txt('title',200)
  g=c.execute('INSERT INTO groups_rc(title,teacher_id) VALUES(?,?) RETURNING id',(title,uid)).fetchone()
  invite=secrets.token_hex(5).upper()
  c.execute('INSERT INTO group_codes_rc(group_id,code) VALUES(?,?)',(g['id'],invite))
 elif p=='join_group' and not st:
  invite=txt('code',30).upper()
  g=c.execute('SELECT group_id FROM group_codes_rc WHERE code=?',(invite,)).fetchone()
  if not g:return h.reply({'error':'Группа не найдена. Проверьте код.'},404)
  c.execute('INSERT INTO members_rc VALUES(?,?) ON CONFLICT DO NOTHING',(g['group_id'],uid))
 elif p=='members' and st:
  g=c.execute('SELECT teacher_id FROM groups_rc WHERE id=?',(num('group'),)).fetchone()
  if not g or (u['role']!='admin' and g['teacher_id']!=uid):return h.reply({'error':'Нет доступа к группе'},403)
  student=c.execute("SELECT id FROM users WHERE role='student' AND email=?",(txt('email',254).lower(),)).fetchone()
  if not student:return h.reply({'error':'Ученик с такой почтой не зарегистрирован'},404)
  c.execute('INSERT INTO members_rc VALUES(?,?) ON CONFLICT DO NOTHING',(num('group'),student['id']))
 elif p=='remove_member' and st:
  g=c.execute('SELECT teacher_id FROM groups_rc WHERE id=?',(num('group'),)).fetchone()
  if not g or (u['role']!='admin' and g['teacher_id']!=uid):return h.reply({'error':'Нет доступа к группе'},403)
  c.execute('DELETE FROM members_rc WHERE group_id=? AND user_id=?',(num('group'),num('student')))
 elif p=='homework' and not st:
  assert c.execute("SELECT 1 FROM content_rc WHERE id=? AND kind='homework' AND (group_id=0 OR group_id IN (SELECT group_id FROM members_rc WHERE user_id=?))",(num('id'),uid)).fetchone();c.execute('INSERT INTO homework_rc(content_id,user_id,body) VALUES(?,?,?)',(num('id'),uid,txt('body')))
 elif p=='grade_homework' and st:
  r=c.execute('SELECT homework_rc.user_id,content_rc.group_id FROM homework_rc JOIN content_rc ON content_rc.id=content_id WHERE homework_rc.id=?',(num('id'),)).fetchone()
  if not r or not upgrades.student_allowed(c,u,r['user_id']) or (u['role']=='teacher' and r['group_id']!=0 and not c.execute('SELECT 1 FROM groups_rc WHERE id=? AND teacher_id=?',(r['group_id'],uid)).fetchone()):return h.reply({'error':'Нет доступа'},403)
  assert 0<=num('score')<=100;c.execute('UPDATE homework_rc SET score=?,feedback=? WHERE id=?',(num('score'),txt('feedback'),num('id')))
 elif p=='exams' and st:
  assert d['level'] in LEVELS and 0<=num('min_score')<=num('pass_score')<=100;qs=d['questions'];assert len(qs) in (2,6) and all(len(q)==3 and 2<=len(q[1])<=6 and 0<=q[2]<len(q[1]) for q in qs);c.execute('INSERT INTO exam_rc(level,title,reading,listening,writing,speaking,questions,pass_score,min_score,author) VALUES(?,?,?,?,?,?,?,?,?,?)',(d['level'],txt('title',200),txt('reading'),txt('listening'),txt('writing'),txt('speaking'),json.dumps(qs,ensure_ascii=False),num('pass_score'),num('min_score'),uid))
 elif p=='results' and not st:
  r=c.execute('SELECT * FROM exam_rc WHERE id=?',(num('id'),)).fetchone();assert r;qs=json.loads(r['questions']);a=d['answers'];assert len(a)==len(qs) and len(qs) in (2,6) and all(type(v)==int and 0<=v<len(q[1]) for v,q in zip(a,qs));audio=txt('audio',5500000);assert audio.startswith(('data:audio/webm','data:audio/ogg','data:audio/mp4','data:audio/wav'));base64.b64decode(audio.split(',')[1],validate=True);c.execute('INSERT INTO results_rc(exam_id,user_id,reading,listening,written,audio,status) VALUES(?,?,?,?,?,?,?)',(num('id'),uid,round(100*sum(a[i]==qs[i][2] for i in range(len(qs)//2))/(len(qs)//2)),round(100*sum(a[i]==qs[i][2] for i in range(len(qs)//2,len(qs)))/(len(qs)//2)),txt('written'),audio,'pending'))
 elif p=='grade_exam' and st:
  if not upgrades.result_allowed(c,u,num('id')):return h.reply({'error':'Нет доступа'},403)
  assert 0<=num('writing')<=100 and 0<=num('speaking')<=100; r=c.execute('SELECT results_rc.*,exam_rc.pass_score,exam_rc.min_score FROM results_rc JOIN exam_rc ON exam_rc.id=exam_id WHERE results_rc.id=?',(num('id'),)).fetchone();assert r and r['status']=='pending'; scores=[r['reading'],r['listening'],num('writing'),num('speaking')]; status='passed' if min(scores)>=r['min_score'] and sum(scores)/4>=r['pass_score'] else 'failed'; c.execute('UPDATE results_rc SET writing=?,speaking=?,status=?,feedback=?,expert=? WHERE id=?',(scores[2],scores[3],status,txt('feedback'),uid,num('id')))
  if status=='passed':
   level=c.execute('SELECT level FROM exam_rc WHERE id=?',(r['exam_id'],)).fetchone()['level'];c.execute('INSERT INTO cert_rc(number,result_id,user_id,level,status) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',('RBG-'+secrets.token_hex(12).upper(),r['id'],r['user_id'],level,'valid'))
 elif p=='issue' and st:
  if not upgrades.result_allowed(c,u,num('id')):return h.reply({'error':'Нет доступа'},403)
  r=c.execute("SELECT results_rc.*,exam_rc.level FROM results_rc JOIN exam_rc ON exam_rc.id=exam_id WHERE results_rc.id=? AND status='passed'",(num('id'),)).fetchone();assert r;c.execute('INSERT INTO cert_rc(number,result_id,user_id,level,status) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',('RBG-'+secrets.token_hex(12).upper(),r['id'],r['user_id'],r['level'],'valid'))
 elif p=='revoke' and u['role']=='admin':c.execute("UPDATE cert_rc SET status='revoked' WHERE id=?",(num('id'),))
 elif p=='appeals' and not st:
  assert c.execute("SELECT 1 FROM results_rc WHERE id=? AND user_id=? AND status<>'pending'",(num('id'),uid)).fetchone();c.execute('INSERT INTO appeal_rc(result_id,user_id,body,status) VALUES(?,?,?,?)',(num('id'),uid,txt('body'),'pending'))
 elif p=='appeal_decision' and st:
  r=c.execute('SELECT user_id FROM appeal_rc WHERE id=?',(num('id'),)).fetchone()
  if not r or not upgrades.student_allowed(c,u,r['user_id']):return h.reply({'error':'Нет доступа'},403)
  assert d['status'] in ('accepted','rejected');c.execute('UPDATE appeal_rc SET status=?,decision=? WHERE id=?',(d['status'],txt('decision'),num('id')))
 else:return h.reply({'error':'Нет доступа'},403)
 log(c,u,p);return h.reply({'ok':True})
def pdf(h,c,u,n):
 from reportlab.pdfgen import canvas
 from reportlab.lib.utils import ImageReader
 from reportlab.pdfbase import pdfmetrics
 from reportlab.pdfbase.ttfonts import TTFont
 import qrcode
 r=c.execute('SELECT cert_rc.*,users.name FROM cert_rc JOIN users ON users.id=user_id WHERE number=?',(n,)).fetchone()
 if not r or not u or (u['role']=='student' and r['user_id']!=u['id']) or (u['role']=='teacher' and not upgrades.student_allowed(c,u,r['user_id'])):return h.reply({'error':'Нет доступа'},403)
 if r['status']!='valid':return h.reply({'error':'Сертификат отозван'},400)
 font=next((p for p in [os.environ.get('CERT_FONT',''),'/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','C:/Windows/Fonts/arial.ttf','/System/Library/Fonts/Supplemental/Arial.ttf'] if os.path.isfile(p)),None);
 if not font: return h.reply({'error':'Установите шрифт с кириллицей или задайте CERT_FONT'},503)
 pdfmetrics.registerFont(TTFont('Russian',font));out=io.BytesIO();p=canvas.Canvas(out,pagesize=(842,595));p.setStrokeColorRGB(.12,.3,.65);p.setLineWidth(4);p.rect(24,24,794,547);p.setFont('Russian',26);p.drawCentredString(421,490,'РУССКИЙ БЕЗ ГРАНИЦ');p.setFont('Russian',36);p.drawCentredString(421,420,'СЕРТИФИКАТ');p.setFont('Russian',19);p.drawCentredString(421,365,r['name'][:65]);p.drawCentredString(421,325,'Русский язык · уровень '+r['level']);p.setFont('Russian',12);p.drawCentredString(421,285,'Сертификат учебного центра (демонстрационный)');p.drawCentredString(421,260,r['number']);p.drawCentredString(421,238,str(r['created'])[:10]);base=os.environ.get('RENDER_EXTERNAL_URL','http://localhost:'+os.environ.get('PORT','8000'));im=qrcode.make(base+'/?verify='+n).get_image();p.drawImage(ImageReader(im),360,75,122,122);p.save();data=out.getvalue();h.send_response(200);h.send_header('Content-Type','application/pdf');h.send_header('Content-Disposition','attachment; filename="certificate.pdf"');h.end_headers();h.wfile.write(data)
