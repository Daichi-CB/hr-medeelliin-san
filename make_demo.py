# Загварын үзүүлэн үүсгэх: зохиомол мэдээлэлтэй хуудсуудыг demo/ хавтсанд статик HTML болгон хадгална.
# Ажиллуулах: python make_demo.py
import math, os, re, shutil, sys, tempfile, threading, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
os.environ['HR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, HERE)
import app  # noqa: E402

app.init_db()
app.SESS['demo'] = ('admin', 'admin', math.inf)


class DemoCookie(dict):  # бүх хүсэлтийг админаар нэвтэрсэн гэж үзнэ
    def __init__(self, *a):
        super().__init__(sid=type('V', (), {'value': 'demo'})())


app.cookies.SimpleCookie = DemoCookie

EMPS = [  # ургийн овог, эцэг, нэр, хүйс, төрсөн, салбар, албан тушаал, цол, боловсрол, төлөв
    ('Боржигон', 'Дорж', 'Батболд', 'Эрэгтэй', '1982-03-14', 'Штаб', 'Штабын дарга', 'Хурандаа', 'Магистр', 'Идэвхтэй'),
    ('Хиад', 'Сүхбат', 'Оюунчимэг', 'Эмэгтэй', '1990-07-02', 'Хүний нөөцийн хэлтэс', 'Мэргэжилтэн', 'Ахмад', 'Бакалавр', 'Идэвхтэй'),
    ('Тайчууд', 'Ганбаатар', 'Тэмүүлэн', 'Эрэгтэй', '1998-11-20', '1-р салбар', 'Салааны захирагч', 'Ахлах дэслэгч', 'Бакалавр', 'Идэвхтэй'),
    ('Олхонуд', 'Бат-Эрдэнэ', 'Энхжин', 'Эмэгтэй', '1995-01-09', 'Санхүүгийн хэлтэс', 'Нягтлан бодогч', 'Дэслэгч', 'Бакалавр', 'Түр чөлөөтэй'),
    ('Зарчууд', 'Нямдорж', 'Ганзориг', 'Эрэгтэй', '1976-05-30', 'Ар тал', 'Албаны дарга', 'Дэд хурандаа', 'Магистр', 'Идэвхтэй'),
    ('Хонгирад', 'Пүрэвсүрэн', 'Мөнх-Эрдэнэ', 'Эрэгтэй', '2003-08-17', '2-р салбар', 'Байлдагч', 'Ахлах түрүүч', 'Бүрэн дунд', 'Идэвхтэй'),
    ('Урианхай', 'Цэрэндорж', 'Сарантуяа', 'Эмэгтэй', '1987-12-03', 'Эмнэлгийн алба', 'Их эмч', 'Хошууч', 'Доктор', 'Идэвхтэй'),
    ('Баяд', 'Лхагвасүрэн', 'Билгүүн', 'Эрэгтэй', '1969-04-22', 'Штаб', 'Зөвлөх', 'Хурандаа', 'Магистр', 'Тэтгэвэрт гарсан'),
]
con = app.db()
for i, e in enumerate(EMPS, 1):
    con.execute('INSERT INTO employees(urgiin_ovog,etseg_ner,ner,huis,torson,salbar,alban_tushaal,tsol,bolovsrol,tolov,'
                'register,passport,tsus,angilal,alba_jil) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                (*e, f'АА{e[4][2:4]}{e[4][5:7]}{e[4][8:10]}{i:02d}', f'E{7340150 + i * 7}', app.TSUS[i % 4],
                 app.ANGILAL[i % 3], str(2026 - int(e[4][:4]) - 20)))
con.execute("UPDATE employees SET utas='9911-2233', mergejil='Цэргийн удирдлага', undsen_angi='Штаб', "
            "todorhoilolt='Албан үүргээ хариуцлагатай биелүүлдэг, багаа удирдах чадвартай.', "
            "namtar='Аав нь малчин, ээж нь багш. 1982 онд төрсөн, 2000 онд дунд сургууль төгссөн.' WHERE id=1")
R = {
    'turshlaga': [(1, ('baiguullaga', 'negj', 'at_ner', 'at_angilal', 'at_torol', 'orson', 'garsan'),
                   [('Хилийн 0123 дугаар анги', 'Штаб', 'Ахлагч', 'ТТ', 'Г', '2004', '2010'),
                    ('Батлан хамгаалахын их сургууль', 'Сургалтын алба', 'Багш', 'ТТ', 'Г', '2010', '2016')])],
    'tomilgoo': [(1, ('sh_torol', 'omnoh', 'shine', 'sh_dugaar', 'sh_ognoo'),
                  [('Томилгоо', 'Сургалтын алба / Багш', 'Штаб / Штабын дарга', 'А/112', '2016-09-01')])],
    'surgalt': [(1, ('surguuli', 'mergejil', 'ehelsen', 'togssen'),
                 [('Батлан хамгаалахын их сургууль', 'Цэргийн удирдлага', '2000-09-01', '2004-06-15'),
                  ('Штабын офицерын дамжаа', 'Штабын ажил', '2015-02-01', '2015-05-30')]),
                (2, ('surguuli', 'mergejil', 'ehelsen', 'togssen'), [('Хүний нөөцийн сургалт', 'Хүний нөөц', '2024-03-01', '2024-03-20')])],
    'hel': [(1, ('hel', 'tuvshin', 'bichih', 'yarih'), [('Англи', 'Ахисан дунд', 'Дунд', 'Ахисан дунд'), ('Орос', 'Дунд', 'Анхан', 'Дунд')]),
            (2, ('hel', 'tuvshin', 'bichih', 'yarih'), [('Англи', 'Гүнзгий', 'Гүнзгий', 'Гүнзгий')])],
    'tsol': [(1, ('tsol_ner', 'ognoo', 'dugaar'), [('Дэд хурандаа', '2018-03-18', 'Б/045'), ('Хурандаа', '2023-03-18', 'Б/152')])],
    'shagnal': [(1, ('torol', 'ner', 'olgoson', 'dugaar', 'ognoo'), [('Төрийн шагнал', 'Цэргийн хүндэт медаль', 'Ерөнхийлөгч', 'Б/152', '2023-07-11')]),
                (7, ('torol', 'ner', 'olgoson', 'dugaar', 'ognoo'), [('Сайшаал, урамшуулал', 'Талархал', 'Анги, байгууллагын дарга', 'А/031', '2025-12-20')])],
    'sahilga': [(6, ('torol', 'undeslel', 'shiitgesen', 'dugaar', 'ognoo'), [('Сануулах', 'Хоцролт', 'Салааны захирагч', 'А/008', '2025-04-02')])],
    'zan': [(1, ('ognoo', 'hev'), [('2026-02-10', 'Флегматик')]), (3, ('ognoo', 'hev'), [('2026-02-10', 'Холерик')])],
    'biyiin': [(1, ('ognoo', 'd1', 'd1_am', 'd1_onoo', 'd2', 'd2_am', 'd2_onoo', 'biy'),
                [('2026-11-15', 'Гэдэсний таталт', '40', '63', 'Гар дээр суниах', '47', '100', 'Хангасан')]),
               (3, ('ognoo', 'd1', 'd1_am', 'd1_onoo', 'd2', 'd2_am', 'd2_onoo', 'biy'),
                [('2026-11-15', 'Татаж давах', '15', '92', '3000 метр гүйлт', '11:40', '88', 'Хангасан')]),
               (6, ('ognoo', 'd1', 'd1_am', 'd1_onoo', 'biy'), [('2026-11-15', '100 метр гүйлт', '14.9', '58', 'Хангаагүй')])],
    'hogjil': [(1, ('surgalt', 'anh', 'ue', 'erunhii', 'ahisan'), [('Гадаад хэлний сургалт', '25', '60', '81', 'Ахисан')])],
    'uureg': [(1, ('hugatsaa', 'haruul_too', 'haruul_onoo', 'erguul_too', 'erguul_onoo'), [('2026 оны III улирал', '6', '95', '4', '85')])],
    'temdeglel': [(1, ('ognoo', 'temdeglel'), [('2026-10-05', 'Олон улсын сургуулилтад амжилттай оролцсон.')])],
}
for mod, groups in R.items():
    for emp, cols, rows in groups:
        for row in rows:
            con.execute(f'INSERT INTO {mod}(emp_id,{",".join(cols)}) VALUES(?{",?" * len(cols)})', (emp, *row))
con.execute("INSERT INTO files(emp_id,name,stored,uploaded) VALUES(1,'Анкет_Батболд.pdf','x.pdf','2026-12-20 10:15')")
con.execute("INSERT INTO users VALUES('khn_mergejilten','x','editor'),('udirdlaga','x','viewer')")
con.commit()
with open(os.path.join(HERE, 'demo.db'), 'wb') as fh:  # онлайн үзүүлэнгийн (index.html) эхлэх өгөгдөл
    fh.write(con.serialize())

paths = ['/', '/login', '/emp', '/emp/new/edit', '/report', '/users', '/password']
paths += [p for i in range(1, len(EMPS) + 1) for p in (f'/emp/{i}', f'/emp/{i}/edit')]
for k in app.MODULES:
    paths += [f'/m/{k}', f'/m/{k}/new/edit'] + [f'/m/{k}/{r[0]}/edit' for r in con.execute(f'SELECT id FROM {k}')]

srv = app.ThreadingHTTPServer(('127.0.0.1', 0), app.App)
threading.Thread(target=srv.serve_forever, daemon=True).start()
base = f'http://127.0.0.1:{srv.server_port}'


def fname(p):
    return 'index.html' if p == '/' else p.strip('/').replace('/', '-') + '.html'


def link(m):
    url = m.group(2)
    p, _, frag = url.partition('#')
    p = p.split('?')[0].rstrip('/') or '/'
    target = 'login.html' if p == '/logout' else fname(p) if p in paths else '#'
    return f'{m.group(1)}="{target}{"#" + frag if frag and target != "#" else ""}"'


SEARCH = ('<meta name="claude:search" content="Хүний нөөцийн мэдээллийн сангийн вэб программын загварын үзүүлэн. '
          'Албан хаагчдын бүртгэл, хувийн хэрэг, удирдлагын тайлан, бүртгэлийн маягтуудыг зохиомол жишээ мэдээлэлтэй '
          'үзэж, хуудас хооронд шилжинэ. Хар хөх толгойтой, цагаан хавтан бүхий дотоод системийн удирдлагын самбар.">')
TAIL = ('<p style="max-width:1280px;margin:0 auto 28px;padding:0 24px;color:#5b6878;font-size:13px">'
        'Загварын үзүүлэн. Бүх нэр, мэдээлэл зохиомол бөгөөд юу ч хадгалагдахгүй.</p>'
        '<script>{document.addEventListener("submit",e=>{e.preventDefault();const f=e.target;'
        'if(f.querySelector(".demo-msg"))return;const n=document.createElement("p");n.className="msg demo-msg";'
        'n.textContent="Үзүүлэн хувилбар: энд мэдээлэл хадгалагдахгүй.";f.prepend(n)},true)}</script></body>')

out = os.path.join(HERE, 'demo')
shutil.rmtree(out, ignore_errors=True)
os.makedirs(out)
for p in paths:
    html = urllib.request.urlopen(base + urllib.parse.quote(p)).read().decode()
    html = re.sub(r'(href|action)="(/[^"]*)"', link, html)
    html = re.sub(r' onsubmit="[^"]*"', '', html)
    html = html.replace('</title>', '</title>' + SEARCH, 1).replace('</body>', TAIL, 1)
    with open(os.path.join(out, fname(p)), 'w', encoding='utf-8') as fh:
        fh.write(html)
print(len(paths), 'хуудас ->', out)
