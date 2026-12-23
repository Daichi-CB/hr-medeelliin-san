# -*- coding: utf-8 -*-
"""Хүний нөөцийн мэдээллийн сан: дотоод сүлжээний вэб программ. Зөвхөн Python-ы стандарт сан ашиглана."""
import csv, datetime, email.parser, email.policy, hashlib, html, io, os, re, secrets, socket, sqlite3
import sys, tempfile, threading, time, traceback, urllib.parse, webbrowser, zipfile
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from icons import IMG

BASE = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__))
DATA = os.environ.get('HR_DATA', BASE)
DB, UP = os.path.join(DATA, 'hr.db'), os.path.join(DATA, 'uploads')
PORT = int(os.environ.get('HR_PORT', 8000))
# zip дотроос шууд ажиллуулбал Windows түр хавтсанд задалж, дахин асахад мэдээлэл устна
IN_TEMP = os.path.normcase(os.path.abspath(DATA)).startswith(os.path.normcase(os.path.abspath(tempfile.gettempdir())))
MAX_BODY = 30 * 1024 * 1024
ALLOWED = {'.pdf', '.jpg', '.jpeg', '.png', '.doc', '.docx', '.xls', '.xlsx'}
TEMP_MSG = ('<p class="msg">АНХААР: Программ түр хавтаснаас ажиллаж байна. Компьютер унтарч асахад мэдээлэл '
            'УСТАНА. Программыг zip-ээс гаргаж D:\\HR хавтсанд хуулаад тэндээсээ ажиллуулна уу.</p>')
SESS = {}  # token -> (username, role, expires)
ROLES = {'admin': 'Админ', 'editor': 'Засварлагч', 'viewer': 'Зөвхөн харах'}


def F(name, label, kind='text', opts=None):
    return (name, label, kind, opts)


HUIS = ['Эрэгтэй', 'Эмэгтэй', 'Бусад/тодорхойлоогүй']
BOL = ['Бүрэн дунд', 'Тусгай дунд', 'Бакалавр', 'Магистр', 'Доктор', 'Бусад']
ANGILAL = ['Удирдах', 'Гүйцэтгэх', 'Туслах', 'Бусад']
TOLOV = ['Идэвхтэй', 'Түр чөлөөтэй', 'Чөлөөлөгдсөн', 'Тэтгэвэрт гарсан']
TSUS = ['O (I)', 'A (II)', 'B (III)', 'AB (IV)']
LEVEL = ['Анхан', 'Дунд', 'Ахисан дунд', 'Гүнзгий']
HEL = ['Орос', 'Англи', 'Хятад', 'Япон', 'Солонгос', 'Герман', 'Франц', 'Бусад']
DASGAL = ['Дүүжинд суниах', 'Дүүжинд өнцөг барих', 'Татаж давах', 'Суга савлуурт суниах', 'Суга савлуурт өнцөг барих',
          'Гар дээр суниах', 'Гэдэсний таталт', 'Сууж босох', 'Туухай өргөх', 'Цогцолбор дасгал',
          'Модон ямаан дээгүүр давтаж харайх', 'Сандал дээгүүр харайх', 'Бөхийж гараар газарт тулах',
          'Сууж урагш бөхийх', '60 метр гүйлт', '100 метр гүйлт', '10х10 метр гүйлт', '500 метр гүйлт',
          '1000 метр гүйлт', '2000 метр гүйлт', '3000 метр гүйлт', 'Байрнаас уртад харайх', 'Саадын зурвас',
          'Гранат тойрогт шидэх', 'Гранат холд шидэх']
DUTY = [('haruul', 'Харуул'), ('erguul', 'Эргүүл'), ('tsuvaa', 'Цувааны хамгаалалт'), ('chuhal', 'Чухал хүний хамгаалалт')]

# "Нэгдсэн бүртгэл" хуудас + гадаад паспорт, анкетын текстүүд
EMP = [F('salbar', 'Салбар'), F('alban_tushaal', 'Албан тушаал'), F('tsol', 'Цол'),
       F('urgiin_ovog', 'Ургийн овог'), F('etseg_ner', 'Эцэг/эхийн нэр'), F('ner', 'Өөрийн нэр'),
       F('register', 'Регистрийн дугаар'), F('passport', 'Гадаад паспортын дугаар (ID)'), F('utas', 'Утас'),
       F('huis', 'Хүйс', opts=HUIS), F('torson', 'Төрсөн огноо', 'date'), F('tsus', 'Цусны бүлэг', opts=TSUS),
       F('bolovsrol', 'Боловсролын түвшин', opts=BOL), F('mergejil', 'Мэргэжил'),
       F('undsen_angi', 'Үндсэн анги, байгууллага'), F('undsen_tsol', 'Үндсэн цол'),
       F('undsen_at', 'Үндсэн албан тушаал'), F('angilal', 'Албан тушаалын ангилал', opts=ANGILAL),
       F('alba_jil', 'Алба хаасан жил', 'num'), F('ajil_turshlaga', 'Ажлын туршлага'),
       F('ajillagaa_turshlaga', 'Ажиллагааны туршлага'), F('tolov', 'Төлөв', opts=TOLOV),
       F('tailbar', 'Тайлбар', 'area'), F('todorhoilolt', 'Ажил байдлын тодорхойлолт', 'area'),
       F('namtar', 'Гурван үеийн түүх намтар', 'area')]
GROUPS = [('Хувийн мэдээлэл', ['urgiin_ovog', 'etseg_ner', 'ner', 'register', 'passport', 'huis', 'torson', 'tsus', 'utas']),
          ('Алба', ['salbar', 'alban_tushaal', 'tsol', 'angilal', 'undsen_angi', 'undsen_at', 'undsen_tsol', 'alba_jil', 'tolov']),
          ('Боловсрол, туршлага', ['bolovsrol', 'mergejil', 'ajil_turshlaga', 'ajillagaa_turshlaga']),
          ('Тэмдэглэл', ['tailbar', 'todorhoilolt', 'namtar'])]
EMPF = {f[0]: f for f in EMP}
assert sorted(n for _, ns in GROUPS for n in ns) == sorted(EMPF), 'GROUPS бүх талбарыг агуулах ёстой'

# Lucide icon set (ISC license), 24x24 stroke
ICONS = {
    'users': '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    'briefcase': '<rect width="20" height="14" x="2" y="7" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    'swap': '<path d="M8 3 4 7l4 4"/><path d="M4 7h16"/><path d="m16 21 4-4-4-4"/><path d="M20 17H4"/>',
    'cap': '<path d="M22 10 12 5 2 10l10 5 10-5z"/><path d="M6 12v5c3 3 9 3 12 0v-5"/><path d="M22 10v6"/>',
    'lang': '<path d="m5 8 6 6"/><path d="m4 14 6-6 2-3"/><path d="M2 5h12"/><path d="M7 2h1"/><path d="m22 22-5-10-5 10"/><path d="M14 18h6"/>',
    'star': '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
    'award': '<circle cx="12" cy="8" r="6"/><path d="M15.48 12.89 17 22l-5-3-5 3 1.52-9.11"/>',
    'alert': '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    'smile': '<circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><path d="M9 9h.01"/><path d="M15 9h.01"/>',
    'activity': '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    'trend': '<polyline points="22 7 13.5 15.5 8.5 10.5 2 17"/><polyline points="16 7 22 7 22 13"/>',
    'shield': '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    'note': '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M16 13H8"/><path d="M16 17H8"/>',
    'search': '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
    'chev': '<path d="m9 18 6-6-6-6"/>',
    'plus': '<path d="M12 5v14"/><path d="M5 12h14"/>',
    'back': '<path d="m12 19-7-7 7-7"/><path d="M19 12H5"/>',
    'settings': '<path d="M20 7h-9"/><path d="M14 17H5"/><circle cx="17" cy="17" r="3"/><circle cx="7" cy="7" r="3"/>',
}
MOD_ICON = {'turshlaga': 'briefcase', 'tomilgoo': 'swap', 'surgalt': 'cap', 'hel': 'lang', 'tsol': 'star', 'shagnal': 'award',
            'sahilga': 'alert', 'zan': 'smile', 'biyiin': 'activity', 'hogjil': 'trend', 'uureg': 'shield', 'temdeglel': 'note'}


def icon(name, size=22, cls=''):
    return (f'<svg class="{cls}" width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS[name]}</svg>')


def num(v):
    try:
        return float(str(v).replace(',', '.'))
    except (TypeError, ValueError):
        return None


def fmt(n):
    return '' if n is None else f'{n:.1f}'.rstrip('0').rstrip('.')


def letter(v):  # "Өөрийгөө хөгжүүлсэн байдал" хуудасны A-F үнэлгээ
    n = num(v)
    if n is None:
        return ''
    return 'A' if n >= 91 else 'B' if n >= 81 else 'C' if n >= 70 else 'D' if n >= 60 else 'F'


def biyiin_fields(n, dasgal):  # n дасгал тус бүрт: нэр, үзүүлэлт, оноо (маягтын "+ Дасгал нэмэх" товчоор нэмэгдэнэ)
    return [F('ognoo', 'Шалгалтын огноо', 'date')] + [
        f for i in range(1, n + 1) for f in (F(f'd{i}', f'Дасгал {i}', 'combo', dasgal),
                                              F(f'd{i}_am', f'Дасгал {i}: үзүүлэлт (ам)'),
                                              F(f'd{i}_onoo', f'Дасгал {i}: оноо', 'num'))] + [
        F('biy', 'Биеийн зохистой харьцаа', opts=['Хангасан', 'Хангаагүй']), F('tailbar', 'Тайлбар')]


def calc_biyiin(r):  # Excel: AVERAGE(оноонууд) + (биеийн харьцаа хангаагүй бол -10)
    sc = [n for f in MODULES['biyiin']['fields'] if re.fullmatch(r'd\d+_onoo', f[0]) and (n := num(r[f[0]])) is not None]
    if not sc:
        return ['', '', '']
    t = sum(sc) / len(sc) + (-10 if r['biy'] == 'Хангаагүй' else 0)
    return [fmt(t), 'Онц' if t >= 90 else 'Сайн' if t >= 80 else 'Дунд' if t >= 60 else 'Муу',
            'Хангасан' if t >= 60 else 'Хангаагүй']


def calc_uureg(r):
    sc = [num(r[k + '_onoo']) for k, _ in DUTY]
    vals = [n for n in sc if n is not None]
    avg = sum(vals) / len(vals) if vals else None
    return [letter(n) for n in sc] + [fmt(avg), letter(avg)]


def M(title, fields, show=None, calc=None, cols=None):
    return dict(title=title, fields=fields, show=show, calc=calc, cols=cols)


MODULES = {
    'turshlaga': M('Ажлын туршлага', [
        F('baiguullaga', 'Байгууллагын нэр'), F('negj', 'Газар, нэгж, хэлтсийн нэр'),
        F('at_ner', 'Албан тушаалын нэр'), F('at_angilal', 'Ангилал', opts=['ТУТ', 'ТЗ', 'ТТ', 'ТҮ']),
        F('at_torol', 'Төрөл', opts=['У', 'Г', 'Т']), F('orson', 'Ажилд орсон огноо'),
        F('orson_sh', 'Орсон шийдвэрийн дугаар'), F('garsan', 'Ажлаас гарсан огноо'),
        F('garsan_sh', 'Гарсан шийдвэрийн дугаар'), F('undeslel', 'Үндэслэл')]),
    'tomilgoo': M('Томилгоо, шилжилт хөдөлгөөн', [
        F('sh_torol', 'Шийдвэрийн төрөл'), F('omnoh', 'Өмнөх салбар/албан тушаал'),
        F('shine', 'Томилогдсон салбар/албан тушаал'), F('sh_dugaar', 'Шийдвэрийн дугаар'),
        F('sh_ognoo', 'Шийдвэрийн огноо', 'date'), F('undeslel', 'Үндэслэл'), F('tailbar', 'Тайлбар')]),
    'surgalt': M('Боловсрол, сургалт', [
        F('surguuli', 'Төгссөн сургууль, дамжаа'), F('mergejil', 'Эзэмшсэн мэргэжил'),
        F('ehelsen', 'Эхэлсэн огноо', 'date'), F('togssen', 'Төгссөн огноо', 'date'), F('tailbar', 'Тайлбар')]),
    'hel': M('Гадаад хэлний мэдлэг', [
        F('hel', 'Хэл', opts=HEL), F('tuvshin', 'Түвшин', opts=LEVEL),
        F('bichih', 'Бичих чадвар', opts=LEVEL), F('yarih', 'Ярих чадвар', opts=LEVEL)]),
    'tsol': M('Цол зэрэг', [
        F('tsol_ner', 'Олгогдсон цолны нэр'), F('ognoo', 'Олгосон огноо', 'date'), F('dugaar', 'Шийдвэрийн дугаар')]),
    'shagnal': M('Шагнал, урамшуулал', [
        F('torol', 'Төрөл', opts=['Төрийн шагнал', 'Салбарын шагнал', 'Сайшаал, урамшуулал']),
        F('ner', 'Шагналын нэр'), F('undeslel', 'Үндэслэл'), F('olgoson', 'Олгосон албан тушаалтан'),
        F('dugaar', 'Шийдвэр, тушаалын дугаар'), F('ognoo', 'Огноо', 'date'), F('tailbar', 'Тайлбар')]),
    'sahilga': M('Сахилгын бүртгэл', [
        F('torol', 'Шийтгэлийн төрөл'), F('undeslel', 'Шийтгэлийн үндэслэл'),
        F('shiitgesen', 'Шийтгэсэн албан тушаалтан'), F('dugaar', 'Шийдвэрийн дугаар'),
        F('ognoo', 'Огноо', 'date'), F('tailbar', 'Тайлбар')]),
    'zan': M('Зан төлөв (темперамент)', [
        F('ognoo', 'Судалгааны огноо', 'date'),
        F('hev', 'Зан төлвийн хэв маяг', opts=['Сангвиник', 'Холерик', 'Флегматик', 'Меланхолик']),
        F('tailbar', 'Тайлбар')]),
    'biyiin': M('Бие бялдрын шалгалт', biyiin_fields(7, DASGAL),
        show=['ognoo', 'biy'], calc=(['Ерөнхий оноо', 'Дүн', 'Дүгнэлт'], calc_biyiin), cols=3),
    'hogjil': M('Өөрийгөө хөгжүүлсэн байдал', [
        F('surgalt', 'Хамрагдсан сургалт'), F('anh', 'Анхны үнэлгээ (тоон)', 'num'),
        F('ue', 'Үе шатын үнэлгээ (тоон)', 'num'), F('erunhii', 'Ерөнхий үнэлгээ (тоон)', 'num'),
        F('ahisan', 'Түвшин ахисан эсэх', opts=['Ахисан', 'Ахиагүй'])],
        calc=(['Анхны (үсгэн)', 'Үе шатын (үсгэн)', 'Ерөнхий (үсгэн)'],
              lambda r: [letter(r['anh']), letter(r['ue']), letter(r['erunhii'])])),
    'uureg': M('Үүрэг гүйцэтгэсэн байдал', [F('hugatsaa', 'Хугацаа (он, улирал)')] + [
        f for k, l in DUTY for f in (F(k + '_too', f'{l}: хэдэн удаа', 'num'), F(k + '_onoo', f'{l}: тоон үнэлгээ', 'num'))],
        calc=([l + ': үсгэн' for _, l in DUTY] + ['Ерөнхий үнэлгээ', 'Ерөнхий (үсгэн)'], calc_uureg), cols=2),
    'temdeglel': M('Тусгай тэмдэглэл', [F('ognoo', 'Огноо', 'date'), F('temdeglel', 'Тэмдэглэл', 'area')]),
}


BASE_EMP, BASE_GROUPS = EMP, GROUPS
BASE_FIELDS = {k: v['fields'] for k, v in MODULES.items()}
KINDS = {'text': 'Текст', 'num': 'Тоо', 'date': 'Огноо', 'area': 'Урт текст'}
SECTIONS = {'employees': 'Албан хаагчийн үндсэн мэдээлэл', **{k: v['title'] for k, v in MODULES.items()}}


def apply_settings(con):
    """Тохиргоо хуудсанд хийсэн өөрчлөлтийг (дасгал, нэмэлт талбар) талбаруудын жагсаалтад оруулна."""
    global EMP, EMPF, GROUPS
    st = dict(con.execute('SELECT key, value FROM settings').fetchall())
    extra = {}
    for r in con.execute('SELECT id, mod, label, kind, opts FROM custom_fields ORDER BY id'):
        opts = [o.strip() for o in (r[4] or '').split(',') if o.strip()]
        extra.setdefault(r[1], []).append(F(f'x{r[0]}', r[2], r[3], opts or None))
    for k, v in MODULES.items():
        base = biyiin_fields(int(st.get('dasgal_n', 7)), DASGAL) if k == 'biyiin' else BASE_FIELDS[k]
        v['fields'] = base + extra.get(k, [])
    ex = extra.get('employees', [])
    EMP = BASE_EMP + ex
    EMPF = {f[0]: f for f in EMP}
    GROUPS = BASE_GROUPS + ([('Нэмэлт мэдээлэл', [f[0] for f in ex])] if ex else [])
    for t, fields in {'employees': EMP, **{k: v['fields'] for k, v in MODULES.items()}}.items():
        have = {r[1] for r in con.execute(f'PRAGMA table_info({t})')}
        for f in fields:  # шинэ талбар нэмэгдвэл хуучин өгөгдлийг хадгалаад багана нэмнэ
            if f[0] not in have:
                con.execute(f'ALTER TABLE {t} ADD COLUMN {f[0]} TEXT')
    con.commit()


class HttpError(Exception):
    pass


def h(v):
    return html.escape('' if v is None else str(v))


def now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M')


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + '$' + hashlib.pbkdf2_hmac('sha256', pw.encode(), salt.encode(), 200_000).hex()


def check_pw(pw, stored):
    return secrets.compare_digest(hash_pw(pw, stored.split('$')[0]), stored)


def age(d):
    try:
        b = datetime.date.fromisoformat(d)
    except (TypeError, ValueError):
        return None
    t = datetime.date.today()
    return t.year - b.year - ((t.month, t.day) < (b.month, b.day))


def age_group(a):
    if a is None:
        return 'Тодорхойгүй'
    return '24 ба түүнээс доош' if a < 25 else '25-34' if a < 35 else '35-44' if a < 45 else '45-54' if a < 55 else '55+'


def full_name(etseg, ner):
    etseg, ner = (etseg or '').strip(), (ner or '').strip()
    return f'{etseg[:1]}.{ner}' if etseg else ner


def db():
    con = sqlite3.connect(DB, timeout=15)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    return con


def init_db():
    os.makedirs(UP, exist_ok=True)
    con = db()
    con.execute('CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw TEXT, role TEXT)')
    con.execute('CREATE TABLE IF NOT EXISTS employees(id INTEGER PRIMARY KEY, updated TEXT)')
    con.execute('CREATE TABLE IF NOT EXISTS files(id INTEGER PRIMARY KEY, emp_id INTEGER REFERENCES employees(id) '
                'ON DELETE CASCADE, name TEXT, stored TEXT, uploaded TEXT)')
    con.execute('CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)')
    con.execute('CREATE TABLE IF NOT EXISTS custom_fields(id INTEGER PRIMARY KEY, mod TEXT, label TEXT, kind TEXT, opts TEXT)')
    for t in MODULES:
        con.execute(f'CREATE TABLE IF NOT EXISTS {t}(id INTEGER PRIMARY KEY, emp_id INTEGER NOT NULL '
                    f'REFERENCES employees(id) ON DELETE CASCADE, updated TEXT)')
    apply_settings(con)
    if not con.execute('SELECT 1 FROM users').fetchone():
        con.execute('INSERT INTO users VALUES(?,?,?)', ('admin', hash_pw('admin'), 'admin'))
    con.commit()
    con.close()


def parse_multipart(ctype, body):
    msg = email.parser.BytesParser(policy=email.policy.HTTP).parsebytes(
        b'Content-Type: ' + ctype.encode() + b'\r\n\r\n' + body)
    out = {}
    for part in msg.iter_parts():
        name = part.get_param('name', header='content-disposition')
        fn = part.get_filename()
        data = part.get_payload(decode=True) or b''
        if fn is None:
            out[name] = data.decode('utf-8', 'replace')
        else:  # хөтөч кирилл нэрийг UTF-8 байтаар илгээдэг
            out[name] = (fn.encode('utf-8', 'surrogateescape').decode('utf-8', 'replace'), data)
    return out


CSS = ''':root{--blue:#1f4e8c;--blue-d:#163a69;--blue-l:#e8eff8;--bg:#f4f6fa;--line:#dde3ec;--text:#18212d;--muted:#5b6878;
--red:#b42318;--green:#147a4a}
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI",Arial,sans-serif;background:var(--bg);color:var(--text);font-size:14px}
a{color:var(--blue)}header{background:var(--blue-d)}
.top{max-width:1280px;margin:0 auto;padding:0 24px;min-height:60px;display:flex;align-items:center;gap:4px;flex-wrap:wrap}
.top .brand{font-weight:600;font-size:17px;margin-right:auto;color:#fff;text-decoration:none}
.top a,.top .who{color:#d6e2f2;text-decoration:none;padding:8px 12px;border-radius:8px}
.top nav a:hover,.top nav a.on{background:rgba(255,255,255,.12);color:#fff}.top .who{font-size:13px}
main{max-width:1280px;margin:28px auto 60px;padding:0 24px}
a.back{display:inline-flex;align-items:center;gap:6px;margin-bottom:14px;color:var(--blue);font-weight:600;text-decoration:none}a.back:hover{text-decoration:underline}
h1{font-size:24px;margin:0;font-weight:600}.sub{color:var(--muted);margin:4px 0 0}
.sec-t{font-size:13px;color:var(--muted);margin:30px 0 12px;font-weight:600}
.head{display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap;margin-bottom:18px}
.tiles{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:14px}
.tile{background:#fff;border:1px solid var(--line);border-radius:12px;padding:22px 16px;text-decoration:none;color:var(--text);
display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center;transition:border-color .15s,transform .15s}
.tile:hover{border-color:var(--blue);transform:translateY(-2px)}.tile b{font-size:14px;font-weight:600}
.tile small{color:var(--muted);font-size:12px}
.ico{width:48px;height:48px;border-radius:12px;background:var(--blue-l);color:var(--blue);display:grid;place-items:center;flex:none}
.ico.sm{width:32px;height:32px;border-radius:8px}
.tile .ico{width:72px;height:72px;border-radius:16px}.ico.img{background:none}.ico.img img{width:72px;height:72px}
.hero{background:#fff;border:1px solid var(--line);border-radius:14px;padding:26px;display:flex;flex-wrap:wrap;gap:20px;
align-items:center;justify-content:space-between}
.search{display:flex;gap:8px;flex:1;min-width:280px;max-width:540px}.search input{flex:1;padding:11px 14px;font-size:15px}
.stats{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:14px;margin-top:14px}
.stat{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.stat b{display:block;font-size:26px;font-weight:600}.stat span{color:var(--muted);font-size:12px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:20px;margin-bottom:14px}
.card h3{font-size:15px;margin:0 0 14px;font-weight:600}
.profile{display:flex;gap:18px;align-items:center;flex-wrap:wrap}.profile .meta{flex:1;min-width:220px}
.avatar{width:64px;height:64px;border-radius:50%;background:var(--blue);color:#fff;display:grid;place-items:center;
font-size:22px;font-weight:600;flex:none}
.avatar.sm{width:30px;height:30px;font-size:12px}.who-cell{display:flex;align-items:center;gap:10px;white-space:nowrap}
.badge{display:inline-block;padding:2px 10px;border-radius:999px;font-size:12px;background:#eef1f5;color:var(--muted);font-weight:500}
.badge.ok{background:#e3f4ea;color:var(--green)}.badge.warn{background:#fdecea;color:var(--red)}
dl.info{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:16px 22px;margin:0}
dl.info dt{font-size:12px;color:var(--muted)}dl.info dd{margin:3px 0 0;white-space:pre-wrap}.wide{grid-column:1/-1}
.cols2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:0 14px}
details.sec{background:#fff;border:1px solid var(--line);border-radius:12px;margin-bottom:10px}
details.sec summary{list-style:none;cursor:pointer;padding:12px 18px;display:flex;align-items:center;gap:12px;font-weight:600}
details.sec summary::-webkit-details-marker{display:none}
.chev{margin-left:auto;color:var(--muted);transition:transform .15s}details[open] .chev{transform:rotate(90deg)}
details.sec .body{padding:0 18px 18px}
.scroll{overflow-x:auto;border:1px solid var(--line);border-radius:10px;background:#fff}
table{border-collapse:collapse;width:100%;font-size:13px}
th,td{padding:9px 12px;text-align:left;vertical-align:top;border-bottom:1px solid var(--line)}
th{background:#f7f9fc;color:var(--muted);font-weight:600;font-size:12px}td{white-space:pre-wrap}
tbody tr:last-child td{border-bottom:0}tbody tr:hover td{background:#f9fbfd}td.empty{color:var(--muted);text-align:center;padding:22px}
form.f{background:#fff;border:1px solid var(--line);border-radius:12px;padding:4px 24px 24px}
fieldset{border:0;padding:0;margin:20px 0 0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px 18px}
fieldset+fieldset{border-top:1px solid var(--line);padding-top:18px}
legend{font-weight:600;font-size:15px;padding:0;float:left;width:100%;margin-bottom:4px;grid-column:1/-1}
fieldset.c2{grid-template-columns:repeat(2,1fr)}fieldset.c3{grid-template-columns:repeat(3,1fr)}
fieldset.c2>label:first-of-type,fieldset.c3>label:first-of-type{grid-column:1/-1}
label{display:flex;flex-direction:column;gap:5px;font-size:13px;color:#33475b;font-weight:500}
input,select,textarea{font:inherit;font-size:14px;font-weight:400;padding:9px 11px;border:1px solid #c8d1dd;border-radius:8px;
background:#fff;color:var(--text)}input:focus,select:focus,textarea:focus{outline:3px solid var(--blue-l);border-color:var(--blue)}
textarea{min-height:120px;resize:vertical}form.inline{display:inline}
.btn,button{display:inline-flex;align-items:center;gap:6px;background:var(--blue);color:#fff;border:1px solid var(--blue);
border-radius:8px;padding:9px 16px;font:inherit;font-size:14px;font-weight:500;cursor:pointer;text-decoration:none;white-space:nowrap}
.btn:hover,button:hover{background:var(--blue-d)}.btn:active,button:active{transform:scale(.96)}
.btn.light,button.light{background:#fff;color:var(--blue);border-color:#c8d1dd}.btn.light:hover,button.light:hover{background:var(--blue-l)}
button.danger{background:#fff;color:var(--red);border-color:#f0c4bf}button.danger:hover{background:#fdecea}
.small{padding:4px 10px!important;font-size:12px!important}
.bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px}.actions{display:flex;gap:10px;margin-top:24px}
.msg{background:#fff6e6;border:1px solid #f3d08a;padding:11px 14px;border-radius:8px;margin-bottom:16px}
.login{max-width:400px;margin:12vh auto}.stack{display:flex;flex-direction:column;gap:14px;margin-top:20px}
.rows{display:flex;flex-direction:column;gap:10px}.row{display:grid;grid-template-columns:1fr auto;gap:5px 10px;font-size:13px}
.track{grid-column:1/-1;height:6px;background:#eef1f5;border-radius:3px;overflow:hidden}
.track i{display:block;height:100%;background:var(--blue);border-radius:3px}
@media (max-width:700px){fieldset.c2,fieldset.c3{grid-template-columns:1fr}.cols2{grid-template-columns:1fr}}
@media print{header,.bar,.noprint,.actions{display:none!important}body{background:#fff}main{margin:0;max-width:none}
.card,details.sec{break-inside:avoid}}'''

NAV = [('/', 'Нүүр'), ('/emp', 'Албан хаагчид'), ('/report', 'Тайлан')]


def page(title, body, u=None, cur='', back=None):
    nav = ''
    if u:
        links = ''.join(f'<a class="{"on" if (p == "/" and cur == "/") or (p != "/" and cur.startswith(p)) else ""}" '
                        f'href="{p}">{t}</a>' for p, t in NAV)
        nav = (f'<nav>{links}</nav><span class="who">{h(u[0])} · {h(ROLES.get(u[1], u[1]))}</span>'
               f'<a href="/password">Нууц үг</a><a href="/logout">Гарах</a>')
    back_link = f'<a class="back noprint" href="{h(back)}">{icon("back", 16)}Буцах</a>' if back else ''
    return (f'<!DOCTYPE html><html lang="mn"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{h(title)}</title><style>{CSS}</style></head>'
            f'<body onbeforeprint="document.querySelectorAll(\'details\').forEach(d=>d.open=true)">'
            f'<header><div class="top"><a class="brand" href="/">Хүний нөөцийн мэдээллийн сан</a>{nav}</div></header>'
            f'<main>{back_link}{body}</main></body></html>')


def initials(etseg, ner):
    return ((etseg or '').strip()[:1] + (ner or '').strip()[:1]).upper() or '?'


def badge(st):
    cls = 'ok' if st == 'Идэвхтэй' else 'warn' if st == 'Чөлөөлөгдсөн' else ''
    return f'<span class="badge {cls}">{h(st)}</span>' if st else ''


def who(emp_id, etseg, ner, anchor=''):
    return (f'<a class="who-cell" href="/emp/{emp_id}{anchor}"><span class="avatar sm">{h(initials(etseg, ner))}</span>'
            f'{h(full_name(etseg, ner))}</a>')


def head(title, sub='', actions=''):
    return f'<div class="head"><div><h1>{h(title)}</h1>{f"<p class=sub>{sub}</p>" if sub else ""}</div><div class="bar" style="margin:0">{actions}</div></div>'


def form_page(fieldsets, back, extra=''):
    # Enter дарахад маягтын эхний товч ажилладаг: "Дасгал нэмэх" биш "Хадгалах" ажиллахаар эхэнд нууж тавина
    return (f'<form class="f" method="post"><button tabindex="-1" aria-hidden="true" style="position:absolute;left:-9999px">'
            f'Хадгалах</button>{fieldsets}<div class="actions"><button>Хадгалах</button>'
            f'<a class="btn light" href="{back}">Болих</a></div></form>{extra}')


def field(f, val):
    name, label, kind, opts = f
    v = '' if val is None else str(val)
    if kind == 'area':
        return f'<label class="wide">{h(label)}<textarea name="{name}">{h(v)}</textarea></label>'
    if kind == 'combo':  # жагсаалтаас сонгох эсвэл шинэ утга бичих
        dl = ''.join(f'<option value="{h(x)}">' for x in opts)
        return (f'<label>{h(label)}<input name="{name}" value="{h(v)}" list="dl-{name}" placeholder="Сонгох эсвэл бичих">'
                f'<datalist id="dl-{name}">{dl}</datalist></label>')
    if opts:
        choices = [''] + opts + ([v] if v and v not in opts else [])
        inp = f'<select name="{name}">' + ''.join(
            f'<option{" selected" if x == v else ""}>{h(x)}</option>' for x in choices) + '</select>'
    else:
        t = {'date': 'type="date"', 'num': 'type="number" step="any"'}.get(kind, 'type="text"')
        inp = f'<input {t} name="{name}" value="{h(v)}">'
    return f'<label>{h(label)}{inp}</label>'


def add_slot(f):  # бие бялдрын сүүлийн дасгалын дараа "+ Дасгал нэмэх" товч
    last = [x[0] for x in MODULES['biyiin']['fields'] if re.fullmatch(r'd\d+_onoo', x[0])][-1:]
    if [f[0]] != last:
        return ''
    return (f'<div class="wide"><button class="light" name="add_slot" value="1" formnovalidate>'
            f'{icon("plus", 16)}Дасгал нэмэх</button></div>')


def table(headers, rows):
    th = ''.join(f'<th>{h(x)}</th>' for x in headers)
    trs = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    empty = f'<tr><td class="empty" colspan="{len(headers)}">Бүртгэл алга</td></tr>'
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{trs or empty}</tbody></table></div>'


def mod_cols(spec):
    show = [f for f in spec['fields'] if not spec['show'] or f[0] in spec['show']]
    return show, [f[1] for f in show] + (spec['calc'][0] if spec['calc'] else [])


def mod_cells(spec, show, r):
    return [h(r[f[0]]) for f in show] + ([h(x) for x in spec['calc'][1](r)] if spec['calc'] else [])


def del_btn(action, label='Устгах'):
    return (f'<form class="inline noprint" method="post" action="{action}" onsubmit="return confirm(\'Устгахдаа итгэлтэй байна уу?\')">'
            f'<button class="danger small">{label}</button></form>')


ROUTES = [
    ('GET', r'/', 'home'), ('GET', r'/logout', 'logout'),
    ('GET', r'/emp', 'emp_list'), ('GET', r'/emp/(\d+)', 'emp_view'),
    ('GET', r'/emp/(new|\d+)/edit', 'emp_form'), ('POST', r'/emp/(new|\d+)/edit', 'emp_save'),
    ('POST', r'/emp/(\d+)/delete', 'emp_delete'), ('POST', r'/emp/(\d+)/upload', 'upload'),
    ('GET', r'/file/(\d+)', 'file_get'), ('POST', r'/file/(\d+)/delete', 'file_delete'),
    ('GET', r'/m/(\w+)', 'mod_list'), ('GET', r'/m/(\w+)/(new|\d+)/edit', 'mod_form'),
    ('POST', r'/m/(\w+)/(new|\d+)/edit', 'mod_save'), ('POST', r'/m/(\w+)/(\d+)/delete', 'mod_delete'),
    ('GET', r'/report', 'report'), ('GET', r'/csv/(\w+)', 'csv_export'),
    ('GET', r'/users', 'users'), ('POST', r'/users', 'users_add'), ('POST', r'/users/(\w+)/delete', 'user_delete'),
    ('GET', r'/settings', 'settings'), ('POST', r'/settings', 'settings_save'),
    ('POST', r'/settings/field', 'field_add'), ('POST', r'/settings/field/(\d+)/delete', 'field_delete'),
    ('GET', r'/password', 'password_form'), ('POST', r'/password', 'password_save'), ('GET', r'/backup', 'backup'),
]


class App(BaseHTTPRequestHandler):
    def send(self, body, code=200, ctype='text/html; charset=utf-8', headers=()):
        data = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def redirect(self, url, headers=()):
        self.send('', 303, headers=[('Location', url), *headers])

    def show(self, title, body, code=200, back=None):
        path = urllib.parse.urlsplit(self.path).path.rstrip('/') or '/'
        if back is None and self.u and path != '/':  # хүний хуудас → жагсаалт, бусад → нүүр
            back = path.rsplit('/', 1)[0] if re.fullmatch(r'/emp/\d+', path) else '/'
        self.send(page(title, body, self.u, path, back), code)

    def do_GET(self):
        self.route('GET')

    def do_POST(self):
        self.route('POST')

    def route(self, method):
        self.u, self.con = None, db()
        try:
            url = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(url.path).rstrip('/') or '/'
            self.q = {k: v[-1] for k, v in urllib.parse.parse_qs(url.query).items()}
            self.form = self.read_body() if method == 'POST' else {}
            c = cookies.SimpleCookie(self.headers.get('Cookie', ''))
            s = SESS.get(c['sid'].value) if 'sid' in c else None
            self.u = s if s and s[2] > time.time() else None
            if path == '/login':
                return self.login(method)
            if not self.u:
                return self.redirect('/login')
            if method == 'POST' and path != '/password' and not self.can_edit():
                raise HttpError(403, 'Танд мэдээлэл засах эрх байхгүй.')
            for m_, pat, name in ROUTES:
                mt = re.fullmatch(pat, path)
                if m_ == method and mt:
                    return getattr(self, name)(*mt.groups())
            raise HttpError(404, 'Хуудас олдсонгүй.')
        except HttpError as e:
            self.show('Алдаа', f'<p class="msg">{h(e.args[1])}</p><p><a href="/">Нүүр хуудас руу буцах</a></p>', e.args[0])
        except Exception:
            traceback.print_exc()
            self.show('Алдаа', '<p class="msg">Системийн алдаа гарлаа. Программын цонхонд алдааны мэдээлэл харагдана.</p>', 500)
        finally:
            self.con.close()

    def read_body(self):
        n = int(self.headers.get('Content-Length') or 0)
        if n > MAX_BODY:
            self.close_connection = True
            raise HttpError(413, 'Файл хэт том байна (30MB-аас ихгүй).')
        body, ct = self.rfile.read(n), self.headers.get('Content-Type', '')
        if ct.startswith('multipart/form-data'):
            return parse_multipart(ct, body)
        return {k: v[-1] for k, v in urllib.parse.parse_qs(body.decode('utf-8', 'replace'), keep_blank_values=True).items()}

    def can_edit(self):
        return self.u and self.u[1] in ('admin', 'editor')

    def need_admin(self):
        if self.u[1] != 'admin':
            raise HttpError(403, 'Зөвхөн админ хандана.')

    def one(self, sql, *args):
        r = self.con.execute(sql, args).fetchone()
        if not r:
            raise HttpError(404, 'Бүртгэл олдсонгүй.')
        return dict(r)

    def spec(self, mod):
        if mod not in MODULES:
            raise HttpError(404, 'Хуудас олдсонгүй.')
        return MODULES[mod]

    def save(self, table_, id_, vals):
        vals['updated'] = now()
        if id_ == 'new':
            return self.con.execute(f'INSERT INTO {table_}({",".join(vals)}) VALUES({",".join("?" * len(vals))})',
                                    list(vals.values())).lastrowid
        self.con.execute(f'UPDATE {table_} SET {",".join(k + "=?" for k in vals)} WHERE id=?', [*vals.values(), id_])
        return id_

    # ---------- нэвтрэх ----------
    def login(self, method):
        err = ''
        if method == 'POST':
            un, pw = self.form.get('username', '').strip(), self.form.get('password', '')
            r = self.con.execute('SELECT * FROM users WHERE username=?', (un,)).fetchone()
            if r and check_pw(pw, r['pw']):
                tok = secrets.token_urlsafe(32)
                SESS[tok] = (un, r['role'], time.time() + 12 * 3600)
                go = '/password?first=1' if pw == 'admin' else '/'
                return self.redirect(go, [('Set-Cookie', f'sid={tok}; HttpOnly; SameSite=Strict; Path=/')])
            time.sleep(1)  # нууц үг таах оролдлогыг удаашруулна
            err = '<p class="msg">Нэвтрэх нэр эсвэл нууц үг буруу байна.</p>'
        self.send(page('Нэвтрэх', f'''<div class="login"><div class="card" style="padding:32px">
<span class="ico">{icon("users")}</span><h1 style="margin-top:16px">Нэвтрэх</h1>
<p class="sub">Хүний нөөцийн мэдээллийн сан</p>{TEMP_MSG if IN_TEMP else ''}<form class="stack" method="post">{err}
<label>Нэвтрэх нэр<input name="username" required autofocus></label>
<label>Нууц үг<input type="password" name="password" required></label>
<button style="justify-content:center;padding:11px">Нэвтрэх</button></form></div></div>'''))

    def logout(self):
        c = cookies.SimpleCookie(self.headers.get('Cookie', ''))
        if 'sid' in c:
            SESS.pop(c['sid'].value, None)
        self.redirect('/login', [('Set-Cookie', 'sid=; Max-Age=0; Path=/')])

    # ---------- нүүр ----------
    def home(self):
        cnt = lambda t: self.con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]
        s = self.con.execute("SELECT COUNT(*), SUM(tolov='Идэвхтэй'), SUM(huis='Эрэгтэй'), SUM(huis='Эмэгтэй') "
                             "FROM employees").fetchone()
        stats = ''.join(f'<div class="stat"><b>{v or 0}</b><span>{t}</span></div>'
                        for v, t in zip(s, ['Нийт албан хаагч', 'Идэвхтэй', 'Эрэгтэй', 'Эмэгтэй']))
        tiles = lambda items: '<div class="tiles">' + ''.join(
            f'<a class="tile" href="{u}">'
            + (f'<span class="ico img"><img src="{IMG[i]}" alt=""></span>' if i in IMG else f'<span class="ico">{icon(i, 34)}</span>')
            + f'<b>{h(t)}</b><small>{h(d)}</small></a>'
            for u, i, t, d in items) + '</div>'
        main_ = [('/emp', 'emp', 'Албан хаагчид', 'Нэгдсэн бүртгэл')]
        if self.can_edit():
            main_.append(('/emp/new/edit', 'emp_new', 'Шинэ албан хаагч', 'Ерөнхий мэдээлэл, паспорт, анкет'))
        main_.append(('/report', 'report', 'Удирдлагын тайлан', 'Нас, хүйс, боловсролоор'))
        body = (f'<div class="hero"><div><h1>Хүний нөөцийн мэдээллийн сан</h1><p class="sub">Сайн байна уу, {h(self.u[0])}</p></div>'
                f'<form class="search" action="/emp"><input name="q" placeholder="Албан хаагч хайх: нэр, регистр, паспорт">'
                f'<button>{icon("search", 18)}Хайх</button></form></div><div class="stats">{stats}</div>'
                f'<div class="sec-t">Үндсэн</div>{tiles(main_)}<div class="sec-t">Бүртгэлүүд</div>'
                + tiles([(f'/m/{k}', k, v['title'], f'{cnt(k)} бүртгэл') for k, v in MODULES.items()]))
        if self.u[1] == 'admin':
            body += '<div class="sec-t">Тохиргоо</div>' + tiles([
                ('/users', 'users', 'Хэрэглэгчид', 'Нэвтрэх эрх олгох, хасах'),
                ('/settings', 'settings', 'Талбар, дасгал', 'Шинэ талбар, дасгал нэмэх'),
                ('/backup', 'backup', 'Нөөц хуулбар татах', 'Бүх өгөгдлийг хадгалах')])
        self.show('Нүүр', body)

    # ---------- албан хаагч ----------
    def emp_list(self):
        q = self.q.get('q', '').strip()
        sql, args = 'SELECT * FROM employees', []
        if q:
            cols = ['salbar', 'alban_tushaal', 'tsol', 'urgiin_ovog', 'etseg_ner', 'ner', 'register', 'passport']
            sql += ' WHERE ' + ' OR '.join(f'{c} LIKE ?' for c in cols)
            args = [f'%{q}%'] * len(cols)
        rows = self.con.execute(sql + ' ORDER BY salbar, ner', args).fetchall()
        data = [[str(i), who(r['id'], r['etseg_ner'], r['ner']), h(r['salbar']), h(r['alban_tushaal']), h(r['tsol']),
                 h(r['register']), h(r['huis']), h(age(r['torson']) or ''), h(r['bolovsrol']), badge(r['tolov'])]
                for i, r in enumerate(rows, 1)]
        add = f'<a class="btn" href="/emp/new/edit">{icon("plus", 16)}Шинэ албан хаагч</a>' if self.can_edit() else ''
        self.show('Албан хаагчид', head('Албан хаагчид', f'Нэгдсэн бүртгэл · {len(rows)} хүн',
                                         add + '<a class="btn light" href="/csv/emp">Excel-рүү татах</a>') +
                  f'<form class="search bar" style="max-width:none"><input name="q" value="{h(q)}" '
                  f'placeholder="Нэр, салбар, цол, регистр, паспортаар хайх"><button class="light">{icon("search", 18)}Хайх</button></form>' +
                  table(['№', 'Овог нэр', 'Салбар', 'Албан тушаал', 'Цол', 'Регистр', 'Хүйс', 'Нас', 'Боловсрол', 'Төлөв'], data))

    def emp_view(self, id_):
        r = self.one('SELECT * FROM employees WHERE id=?', id_)
        ed = self.can_edit()
        name = ' '.join(x for x in (r['urgiin_ovog'], r['etseg_ner'], r['ner']) if x)
        meta = ' · '.join(h(x) for x in (r['tsol'], r['alban_tushaal'], r['salbar']) if x)
        acts = ((f'<a class="btn" href="/emp/{id_}/edit">Засах</a>' if ed else '') +
                '<button class="light" onclick="print()">Хэвлэх</button>' +
                (del_btn(f'/emp/{id_}/delete', 'Устгах') if ed else ''))
        cards = []
        for title, names in GROUPS:
            items = []
            for n in names:
                f = EMPF[n]
                items.append(f'<div class="{"wide" if f[2] == "area" else ""}"><dt>{h(f[1])}</dt><dd>{h(r[n]) or "—"}</dd></div>')
                if n == 'torson':
                    a = age(r['torson'])
                    items.append(f'<div><dt>Нас / насны бүлэг</dt><dd>{h(a) if a is not None else "—"} · {h(age_group(a))}</dd></div>')
            cards.append(f'<div class="card"><h3>{h(title)}</h3><dl class="info">{"".join(items)}</dl></div>')
        files = self.con.execute('SELECT * FROM files WHERE emp_id=? ORDER BY id', (id_,)).fetchall()
        fl = table(['Файл', 'Огноо'] + ([''] if ed else []), [
            [f'<a href="/file/{f["id"]}">{h(f["name"])}</a>', h(f['uploaded'])] + ([del_btn('/file/%d/delete' % f['id'])] if ed else [])
            for f in files])
        up = (f'<form class="bar noprint" style="margin:14px 0 0" method="post" action="/emp/{id_}/upload" enctype="multipart/form-data">'
              f'<input type="file" name="file" required accept="{",".join(sorted(ALLOWED))}"><button class="light">Байршуулах</button></form>') if ed else ''
        out = [f'<div class="card profile"><div class="avatar">{h(initials(r["etseg_ner"], r["ner"]))}</div><div class="meta">'
               f'<h1>{h(name)}</h1><p class="sub">{meta} {badge(r["tolov"])}</p></div><div class="bar noprint" style="margin:0">{acts}</div></div>',
               f'<div class="cols2"><div>{cards[0]}{cards[2]}</div><div>{cards[1]}'
               f'<div class="card"><h3>Анкет, хавсралт файл</h3>{fl}{up}</div></div></div>{"".join(cards[3:])}',
               '<div class="sec-t">Бүртгэлүүд</div>']
        for k, spec in MODULES.items():
            show, labels = mod_cols(spec)
            rows = self.con.execute(f'SELECT * FROM {k} WHERE emp_id=? ORDER BY id', (id_,)).fetchall()
            data = [mod_cells(spec, show, x) + ([f'<a class="btn small light noprint" href="/m/{k}/{x["id"]}/edit">Засах</a>'] if ed else [])
                    for x in rows]
            add = f'<div class="bar noprint"><a class="btn small" href="/m/{k}/new/edit?emp={id_}">{icon("plus", 14)}Нэмэх</a></div>' if ed else ''
            out.append(f'<details class="sec" id="{k}"{" open" if rows else ""}><summary><span class="ico sm">{icon(MOD_ICON[k], 18)}</span>'
                       f'{h(spec["title"])}<span class="badge">{len(rows)}</span>{icon("chev", 18, "chev")}</summary>'
                       f'<div class="body">{add}{table(labels + ([""] if ed else []), data)}</div></details>')
        self.show(full_name(r['etseg_ner'], r['ner']), ''.join(out))

    def emp_form(self, id_, vals=None, err=''):
        r = vals or (self.one('SELECT * FROM employees WHERE id=?', id_) if id_ != 'new' else {})
        title = 'Шинэ албан хаагч' if id_ == 'new' else 'Мэдээлэл засах'
        back = '/emp' if id_ == 'new' else f'/emp/{id_}'
        fs = ''.join(f'<fieldset><legend>{h(t)}</legend>{"".join(field(EMPF[n], r.get(n)) for n in names)}</fieldset>'
                     for t, names in GROUPS)
        self.show(title, head(title, 'Зөвхөн "Өөрийн нэр" заавал. Бусдыг дараа нь нөхөж болно.') +
                  (f'<p class="msg">{h(err)}</p>' if err else '') + form_page(fs, back), back=back)

    def emp_save(self, id_):
        vals = {f[0]: self.form.get(f[0], '').strip() for f in EMP}
        if not vals['ner']:
            return self.emp_form(id_, vals, '"Өөрийн нэр" талбарыг заавал бөглөнө.')
        if id_ != 'new':
            self.one('SELECT id FROM employees WHERE id=?', id_)
        id_ = self.save('employees', id_, vals)
        self.con.commit()
        self.redirect(f'/emp/{id_}')

    def emp_delete(self, id_):
        for f in self.con.execute('SELECT stored FROM files WHERE emp_id=?', (id_,)).fetchall():
            try:
                os.remove(os.path.join(UP, f['stored']))
            except FileNotFoundError:
                pass
        self.con.execute('DELETE FROM employees WHERE id=?', (id_,))
        self.con.commit()
        self.redirect('/emp')

    # ---------- файл ----------
    def upload(self, id_):
        self.one('SELECT id FROM employees WHERE id=?', id_)
        f = self.form.get('file')
        if not isinstance(f, tuple) or not f[1]:
            raise HttpError(400, 'Файл сонгоогүй байна.')
        name, data = os.path.basename(f[0].replace('\\', '/')), f[1]
        ext = os.path.splitext(name)[1].lower()
        if ext not in ALLOWED:
            raise HttpError(400, 'Зөвхөн PDF, зураг, Word, Excel файл байршуулна.')
        stored = f'{id_}_{secrets.token_hex(8)}{ext}'
        with open(os.path.join(UP, stored), 'wb') as fh:
            fh.write(data)
        self.con.execute('INSERT INTO files(emp_id,name,stored,uploaded) VALUES(?,?,?,?)', (id_, name, stored, now()))
        self.con.commit()
        self.redirect(f'/emp/{id_}')

    def file_get(self, id_):
        f = self.one('SELECT * FROM files WHERE id=?', id_)
        with open(os.path.join(UP, f['stored']), 'rb') as fh:
            data = fh.read()
        self.send(data, ctype='application/octet-stream',
                  headers=[('Content-Disposition', "attachment; filename*=UTF-8''" + urllib.parse.quote(f['name']))])

    def file_delete(self, id_):
        f = self.one('SELECT * FROM files WHERE id=?', id_)
        try:
            os.remove(os.path.join(UP, f['stored']))
        except FileNotFoundError:
            pass
        self.con.execute('DELETE FROM files WHERE id=?', (id_,))
        self.con.commit()
        self.redirect(f'/emp/{f["emp_id"]}')

    # ---------- дэд бүртгэлүүд ----------
    def mod_list(self, mod):
        spec, q = self.spec(mod), self.q.get('q', '').strip()
        show, labels = mod_cols(spec)
        sql = (f'SELECT t.*, e.salbar AS e_salbar, e.tsol AS e_tsol, e.etseg_ner AS e_etseg, e.ner AS e_ner '
               f'FROM {mod} t JOIN employees e ON e.id=t.emp_id')
        args = []
        if q:
            sql += ' WHERE e.ner LIKE ? OR e.etseg_ner LIKE ? OR e.salbar LIKE ?'
            args = [f'%{q}%'] * 3
        rows = self.con.execute(sql + ' ORDER BY e.salbar, e.ner, t.id', args).fetchall()
        ed = self.can_edit()
        data = [[str(i), who(r['emp_id'], r['e_etseg'], r['e_ner'], '#' + mod), h(r['e_salbar']), h(r['e_tsol'])]
                + mod_cells(spec, show, r) + ([f'<a class="btn small light" href="/m/{mod}/{r["id"]}/edit">Засах</a>'] if ed else [])
                for i, r in enumerate(rows, 1)]
        add = f'<a class="btn" href="/m/{mod}/new/edit">{icon("plus", 16)}Нэмэх</a>' if ed else ''
        self.show(spec['title'], head(spec['title'], f'{len(rows)} бүртгэл',
                                      add + f'<a class="btn light" href="/csv/{mod}">Excel-рүү татах</a>') +
                  f'<form class="search bar" style="max-width:none"><input name="q" value="{h(q)}" placeholder="Нэр, салбараар хайх">'
                  f'<button class="light">{icon("search", 18)}Хайх</button></form>' +
                  table(['№', 'Овог нэр', 'Салбар', 'Цол'] + labels + ([''] if ed else []), data))

    def mod_form(self, mod, id_, vals=None, err=''):
        spec = self.spec(mod)
        r = vals or (self.one(f'SELECT * FROM {mod} WHERE id=?', id_) if id_ != 'new' else {'emp_id': self.q.get('emp')})
        emps = self.con.execute('SELECT id, salbar, etseg_ner, ner FROM employees ORDER BY salbar, ner').fetchall()
        opts = ''.join(f'<option value="{e["id"]}"{" selected" if str(e["id"]) == str(r.get("emp_id")) else ""}>'
                       f'{h(full_name(e["etseg_ner"], e["ner"]))} ({h(e["salbar"])})</option>' for e in emps)
        back = f'/emp/{r["emp_id"]}#{mod}' if r.get('emp_id') else f'/m/{mod}'
        dl = f'<div class="bar" style="margin-top:14px">{del_btn(f"/m/{mod}/{id_}/delete", "Энэ бүртгэлийг устгах")}</div>' if id_ != 'new' else ''
        cols = f' class="c{spec["cols"]}"' if spec['cols'] else ''
        fs = (f'<fieldset><legend>Албан хаагч</legend><label class="wide">Хэнд хамаарах вэ<select name="emp_id" required>'
              f'<option value=""></option>{opts}</select></label></fieldset>'
              f'<fieldset{cols}><legend>Мэдээлэл</legend>{"".join(field(f, r.get(f[0])) + add_slot(f) for f in spec["fields"])}</fieldset>')
        self.show(spec['title'], head(('Шинэ бүртгэл: ' if id_ == 'new' else 'Засах: ') + spec['title']) +
                  (f'<p class="msg">{h(err)}</p>' if err else '') + form_page(fs, back, dl), back=back)

    def mod_save(self, mod, id_):
        spec = self.spec(mod)
        vals = {f[0]: self.form.get(f[0], '').strip() for f in spec['fields']}
        emp = self.form.get('emp_id', '')
        if mod == 'biyiin' and self.form.get('add_slot'):  # бөглөсөн утгыг алдалгүй нэг дасгал нэмээд маягтыг буцаана
            n = sum(1 for f in spec['fields'] if re.fullmatch(r'd\d+', f[0]))
            if n >= 20:
                return self.mod_form(mod, id_, {**vals, 'emp_id': emp}, '20-оос олон дасгал нэмэх боломжгүй.')
            self.con.execute("INSERT OR REPLACE INTO settings VALUES('dasgal_n', ?)", (str(n + 1),))
            apply_settings(self.con)
            return self.mod_form(mod, id_, {**vals, 'emp_id': emp})
        if not emp.isdigit() or not self.con.execute('SELECT 1 FROM employees WHERE id=?', (emp,)).fetchone():
            return self.mod_form(mod, id_, {**vals, 'emp_id': emp}, 'Албан хаагчаа сонгоно уу.')
        if id_ != 'new':
            self.one(f'SELECT id FROM {mod} WHERE id=?', id_)
        self.save(mod, id_, {'emp_id': int(emp), **vals})
        self.con.commit()
        self.redirect(f'/emp/{emp}#{mod}')

    def mod_delete(self, mod, id_):
        self.spec(mod)
        r = self.one(f'SELECT emp_id FROM {mod} WHERE id=?', id_)
        self.con.execute(f'DELETE FROM {mod} WHERE id=?', (id_,))
        self.con.commit()
        self.redirect(f'/emp/{r["emp_id"]}#{mod}')

    # ---------- тайлан, экспорт ----------
    def report(self):
        rows = self.con.execute('SELECT * FROM employees').fetchall()
        def cnt(key, order=None):
            c = {}
            for r in rows:
                k = key(r) or 'Тодорхойгүй'
                c[k] = c.get(k, 0) + 1
            keys = [k for k in (order or []) if k in c] + sorted(k for k in c if k not in (order or []))
            mx = max(c.values(), default=1)
            return ''.join(f'<div class="row"><span>{h(k)}</span><b>{c[k]}</b><div class="track"><i style="width:'
                           f'{c[k] * 100 // mx}%"></i></div></div>' for k in keys) or '<span class="sub">Мэдээлэл алга</span>'
        stats = [('Нийт албан хаагч', len(rows)), ('Идэвхтэй', sum(r['tolov'] == 'Идэвхтэй' for r in rows)),
                 ('Эрэгтэй', sum(r['huis'] == 'Эрэгтэй' for r in rows)), ('Эмэгтэй', sum(r['huis'] == 'Эмэгтэй' for r in rows))]
        ages = ['24 ба түүнээс доош', '25-34', '35-44', '45-54', '55+']
        blocks = [('Насны бүлэг', cnt(lambda r: age_group(age(r['torson'])), ages)),
                  ('Боловсрол', cnt(lambda r: r['bolovsrol'], BOL)), ('Хүйс', cnt(lambda r: r['huis'], HUIS)),
                  ('Төлөв', cnt(lambda r: r['tolov'], TOLOV)), ('Салбар', cnt(lambda r: r['salbar'])),
                  ('Цол', cnt(lambda r: r['tsol'])), ('Албан тушаалын ангилал', cnt(lambda r: r['angilal'], ANGILAL))]
        self.show('Удирдлагын тайлан', head('Удирдлагын тайлан', f'Огноо: {now()[:10]}',
                                             '<button class="light" onclick="print()">Хэвлэх</button>') +
                  '<div class="stats" style="margin:0 0 14px">' +
                  ''.join(f'<div class="stat"><b>{v}</b><span>{t}</span></div>' for t, v in stats) + '</div>'
                  '<div class="tiles" style="grid-template-columns:repeat(auto-fill,minmax(300px,1fr));align-items:start">' +
                  ''.join(f'<div class="card" style="margin:0"><h3>{t}</h3><div class="rows">{d}</div></div>' for t, d in blocks) +
                  '</div>')

    def csv_export(self, name):
        buf = io.StringIO()
        w = csv.writer(buf)
        if name == 'emp':
            w.writerow([f[1] for f in EMP] + ['Нас'])
            for r in self.con.execute('SELECT * FROM employees ORDER BY salbar, ner'):
                w.writerow([r[f[0]] for f in EMP] + [age(r['torson'])])
        else:
            spec = self.spec(name)
            calc = spec['calc']
            w.writerow(['Салбар', 'Цол', 'Овог нэр'] + [f[1] for f in spec['fields']] + (calc[0] if calc else []))
            for r in self.con.execute(f'SELECT t.*, e.salbar AS e_salbar, e.tsol AS e_tsol, e.etseg_ner AS e_etseg, '
                                      f'e.ner AS e_ner FROM {name} t JOIN employees e ON e.id=t.emp_id ORDER BY e.salbar, e.ner'):
                w.writerow([r['e_salbar'], r['e_tsol'], full_name(r['e_etseg'], r['e_ner'])] +
                           [r[f[0]] for f in spec['fields']] + (calc[1](r) if calc else []))
        self.send(buf.getvalue().encode('utf-8-sig'), ctype='text/csv; charset=utf-8',  # BOM: Excel кириллийг зөв уншина
                  headers=[('Content-Disposition', f'attachment; filename="{name}_{now()[:10]}.csv"')])

    # ---------- хэрэглэгч ----------
    def users(self, err=''):
        self.need_admin()
        rows = self.con.execute('SELECT username, role FROM users ORDER BY username').fetchall()
        data = [[h(r['username']), h(ROLES.get(r['role'], r['role'])),
                 del_btn(f'/users/{urllib.parse.quote(r["username"])}/delete') if r['username'] != self.u[0] else '']
                for r in rows]
        roles = ''.join(f'<option value="{k}">{v}</option>' for k, v in ROLES.items())
        self.show('Хэрэглэгчид', head('Хэрэглэгчид', 'Программд нэвтрэх эрхтэй хүмүүс') +
                  (f'<p class="msg">{h(err)}</p>' if err else '') + table(['Нэвтрэх нэр', 'Эрх', ''], data) +
                  '<div style="height:18px"></div>' + f'''<form class="f" method="post"><fieldset><legend>Шинэ хэрэглэгч нэмэх</legend>
<label>Нэвтрэх нэр (үсэг, тоо)<input name="username" required pattern="\\w{{3,30}}"></label>
<label>Нууц үг (6+ тэмдэгт)<input type="password" name="password" required minlength="6"></label>
<label>Эрх<select name="role">{roles}</select></label></fieldset><div class="actions"><button>Нэмэх</button></div></form>''')

    def users_add(self):
        self.need_admin()
        un, pw, role = self.form.get('username', '').strip(), self.form.get('password', ''), self.form.get('role')
        if not re.fullmatch(r'\w{3,30}', un) or len(pw) < 6 or role not in ROLES:
            return self.users('Нэр 3-30 үсэг/тоо, нууц үг 6-аас дээш тэмдэгт байна.')
        if self.con.execute('SELECT 1 FROM users WHERE username=?', (un,)).fetchone():
            return self.users('Ийм нэртэй хэрэглэгч бүртгэлтэй байна.')
        self.con.execute('INSERT INTO users VALUES(?,?,?)', (un, hash_pw(pw), role))
        self.con.commit()
        self.redirect('/users')

    def user_delete(self, un):
        self.need_admin()
        if un != self.u[0]:
            self.con.execute('DELETE FROM users WHERE username=?', (un,))
            self.con.commit()
            for t, s in list(SESS.items()):
                if s[0] == un:
                    SESS.pop(t, None)
        self.redirect('/users')

    # ---------- тохиргоо: дасгал, нэмэлт талбар ----------
    def settings(self, err=''):
        self.need_admin()
        st = dict(self.con.execute('SELECT key, value FROM settings').fetchall())
        n = st.get('dasgal_n', '7')
        rows = self.con.execute('SELECT * FROM custom_fields ORDER BY mod, id').fetchall()
        data = [[h(SECTIONS.get(r['mod'], r['mod'])), h(r['label']), h(KINDS.get(r['kind'], r['kind'])), h(r['opts']),
                 del_btn(f'/settings/field/{r["id"]}/delete', 'Хасах')] for r in rows]
        secs = ''.join(f'<option value="{k}">{h(v)}</option>' for k, v in SECTIONS.items())
        kinds = ''.join(f'<option value="{k}">{v}</option>' for k, v in KINDS.items())
        self.show('Талбар, дасгал', head('Талбар, дасгал', 'Программист шаардлагагүйгээр шинэ дасгал, талбар нэмнэ') +
                  (f'<p class="msg">{h(err)}</p>' if err else '') + f'''<form class="f" method="post"><fieldset>
<legend>Бие бялдрын шалгалт</legend>
<label>Нэг шалгалтад хэдэн дасгал (1–20)<input type="number" name="dasgal_n" min="1" max="20" required value="{h(n)}"></label>
<p class="sub wide" style="margin:0">Дасгал нэмэхдээ бие бялдрын маягтын "+ Дасгал нэмэх" товчийг ашиглахад хангалттай. Энд зөвхөн тоог багасгана.</p>
</fieldset><div class="actions"><button>Хадгалах</button></div></form>
<div class="sec-t">Нэмэлт талбарууд</div>
<p class="sub">Хасвал маягтаас алга болно. Өмнө оруулсан мэдээлэл мэдээллийн санд хадгалагдаж үлдэнэ.</p>''' +
                  table(['Хэсэг', 'Талбарын нэр', 'Төрөл', 'Сонголтууд', ''], data) + f'''<div style="height:18px"></div>
<form class="f" method="post" action="/settings/field"><fieldset><legend>Шинэ талбар нэмэх</legend>
<label>Аль хэсэгт<select name="mod">{secs}</select></label>
<label>Талбарын нэр<input name="label" required maxlength="100"></label>
<label>Төрөл<select name="kind">{kinds}</select></label>
<label>Сонголтууд (таслалаар, хоосон бол чөлөөт бичнэ)<input name="opts" placeholder="Жишээ: Тийм, Үгүй"></label>
</fieldset><div class="actions"><button>Нэмэх</button></div></form>''')

    def settings_save(self):
        self.need_admin()
        n = self.form.get('dasgal_n', '')
        if not n.isdigit() or not 1 <= int(n) <= 20:
            return self.settings('Дасгалын тоо 1-ээс 20 хооронд байна.')
        self.con.executemany('INSERT OR REPLACE INTO settings VALUES(?,?)',
                             [('dasgal_n', n)])
        apply_settings(self.con)
        self.redirect('/settings')

    def field_add(self):
        self.need_admin()
        f = {k: self.form.get(k, '').strip() for k in ('mod', 'label', 'kind', 'opts')}
        if f['mod'] not in SECTIONS or f['kind'] not in KINDS or not 0 < len(f['label']) <= 100:
            return self.settings('Хэсэг, төрлийг сонгож, талбарын нэрийг бичнэ үү.')
        self.con.execute('INSERT INTO custom_fields(mod, label, kind, opts) VALUES(?,?,?,?)',
                         (f['mod'], f['label'], f['kind'], f['opts']))
        apply_settings(self.con)
        self.redirect('/settings')

    def field_delete(self, id_):
        self.need_admin()
        self.con.execute('DELETE FROM custom_fields WHERE id=?', (id_,))  # багана, мэдээлэл нь хэвээр үлдэнэ
        apply_settings(self.con)
        self.redirect('/settings')

    def password_form(self, err=''):
        first = '<p class="msg">Анхны нууц үгийг (admin) заавал сольж хадгална уу.</p>' if self.q.get('first') else ''
        msg = first + (f'<p class="msg">{h(err)}</p>' if err else '')
        self.show('Нууц үг солих', head('Нууц үг солих') + msg + '''<form class="f" method="post" style="max-width:520px">
<fieldset style="grid-template-columns:1fr"><label>Одоогийн нууц үг<input type="password" name="old" required></label>
<label>Шинэ нууц үг (6+ тэмдэгт)<input type="password" name="new" required minlength="6"></label>
<label>Шинэ нууц үг давтах<input type="password" name="new2" required minlength="6"></label></fieldset>
<div class="actions"><button>Хадгалах</button></div></form>''')

    def password_save(self):
        r = self.one('SELECT * FROM users WHERE username=?', self.u[0])
        old, new, new2 = self.form.get('old', ''), self.form.get('new', ''), self.form.get('new2', '')
        if not check_pw(old, r['pw']):
            return self.password_form('Одоогийн нууц үг буруу байна.')
        if len(new) < 6 or new != new2 or new == 'admin':
            return self.password_form('Шинэ нууц үг 6-аас дээш тэмдэгт, хоёр удаа ижил бичигдсэн байна.')
        self.con.execute('UPDATE users SET pw=? WHERE username=?', (hash_pw(new), self.u[0]))
        self.con.commit()
        self.show('Нууц үг солих', '<p class="msg">Нууц үг солигдлоо.</p><p><a href="/">Нүүр хуудас</a></p>')

    def backup(self):
        self.need_admin()
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
            z.writestr('hr.db', self.con.serialize())
            for fn in os.listdir(UP):
                z.write(os.path.join(UP, fn), 'uploads/' + fn)
        self.send(buf.getvalue(), ctype='application/zip',
                  headers=[('Content-Disposition', f'attachment; filename="hr_backup_{now()[:10]}.zip"')])


def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(('10.255.255.255', 1))  # пакет илгээхгүй, зөвхөн сүлжээний картын хаягийг олно
        return s.getsockname()[0]
    except OSError:
        return socket.gethostbyname(socket.gethostname())
    finally:
        s.close()


def main():
    init_db()
    try:
        srv = ThreadingHTTPServer(('0.0.0.0', PORT), App)
    except OSError:
        print(f'Программ аль хэдийн ажиллаж байна (порт {PORT}). Хөтөч нээж байна...')
        webbrowser.open(f'http://localhost:{PORT}')
        input('Enter дарж хаана уу.')
        return
    print('=' * 60)
    print(' ХҮНИЙ НӨӨЦИЙН МЭДЭЭЛЛИЙН САН АЖИЛЛАЖ БАЙНА')
    print(f' Энэ компьютерээс:      http://localhost:{PORT}')
    print(f' Бусад компьютерээс:    http://{lan_ip()}:{PORT}')
    print(' Энэ цонхыг ХААЖ БОЛОХГҮЙ. Хаавал программ зогсоно.')
    print(f' Мэдээлэл хадгалагдах газар: {DATA}')
    if IN_TEMP:
        print('!' * 60 + '\n АНХААР: түр хавтаснаас ажиллаж байна, дахин асахад мэдээлэл УСТАНА.\n'
              ' Программыг zip-ээс гаргаж D:\\HR хавтсанд хуулаад тэндээсээ ажиллуулна уу.\n' + '!' * 60)
    print('=' * 60)
    threading.Timer(1, webbrowser.open, [f'http://localhost:{PORT}']).start()
    srv.serve_forever()


if __name__ == '__main__':
    main()
