# Өөрийгөө шалгах тест: python test_app.py
import http.cookiejar, os, sys, tempfile, threading, urllib.error, urllib.parse, urllib.request

os.environ['HR_DATA'] = tempfile.mkdtemp()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app  # noqa: E402

app.init_db()
srv = app.ThreadingHTTPServer(('127.0.0.1', 0), app.App)
threading.Thread(target=srv.serve_forever, daemon=True).start()
B = f'http://127.0.0.1:{srv.server_port}'
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))


def get(p):
    return op.open(B + urllib.parse.quote(p, safe='/?=&')).read().decode('utf-8-sig')


def post(p, d):
    return op.open(B + p, urllib.parse.urlencode(d).encode()).read().decode()


assert 'Нэвтрэх' in get('/')                                      # нэвтрээгүй бол login руу
assert 'буруу' in post('/login', {'username': 'admin', 'password': 'x'})
assert 'Анхны нууц үгийг' in post('/login', {'username': 'admin', 'password': 'admin'})
assert 'солигдлоо' in post('/password', {'old': 'admin', 'new': 'secret1', 'new2': 'secret1'})
assert 'Удирдлагын тайлан' in get('/')
assert get('/').count('data:image/webp') == 17                     # цэсний 17 зурган icon

EMP1 = {'ner': 'Батболд', 'etseg_ner': 'Дорж', 'salbar': 'Штаб', 'tsol': 'Хошууч',
        'huis': 'Эрэгтэй', 'torson': '1980-05-01', 'tolov': 'Идэвхтэй', 'passport': 'E1234567',
        'bolovsrol': 'Магистр', 'namtar': '<script>x</script>'}
html = post('/emp/new/edit', EMP1)
assert 'E1234567' in html and '<script>x' not in html and '&lt;script&gt;' in html   # XSS хамгаалалт
assert 'заавал' in post('/emp/new/edit', {'ner': ''})

post('/m/biyiin/new/edit', {'emp_id': '1', 'ognoo': '2026-12-01', 'd1_onoo': '63', 'd2_onoo': '100', 'biy': 'Хангаагүй'})
assert '71.5' in get('/m/biyiin') and 'Дунд' in get('/m/biyiin')      # (63+100)/2 - 10 = 71.5

# маягт дээрх "+ Дасгал нэмэх": бөглөсөн утга алдагдахгүй, бүртгэл хадгалагдахгүй
f = post('/m/biyiin/new/edit?emp=1', {'emp_id': '1', 'd1': 'Шинэ нэртэй дасгал', 'd1_onoo': '55', 'add_slot': '1'})
assert 'name="d8_onoo"' in f and 'name="d9_onoo"' not in f and 'value="Шинэ нэртэй дасгал"' in f and 'value="55"' in f
assert 'list="dl-d1"' in f and 'Сууж босох' in f and f.count('name="add_slot"') == 1
assert app.db().execute('SELECT COUNT(*) FROM biyiin').fetchone()[0] == 1
post('/m/biyiin/new/edit', {'emp_id': '1', 'ognoo': '2026-12-02', 'd1_onoo': '70', 'd8': 'Усанд сэлэх', 'd8_onoo': '90'})
assert '80' in get('/m/biyiin')                                    # (70+90)/2 = 80: 8 дахь дасгал тооцоонд орно
assert 'name="d8_onoo"' in get('/m/biyiin/new/edit?emp=1')         # нэмсэн дасгал дараагийн маягтад үлдэнэ
assert '/settings' not in get('/')                                 # "Талбар, дасгал" цэс хасагдсан
post('/m/uureg/new/edit', {'emp_id': '1', 'haruul_onoo': '95', 'erguul_onoo': '85'})
assert '>90<' in get('/m/uureg')
post('/m/turshlaga/new/edit', {'emp_id': '1', 'baiguullaga': 'Хилийн 0123 дугаар анги', 'at_angilal': 'ТТ', 'orson': '2004'})
assert '0123 дугаар анги' in get('/emp/1')
# Буцах холбоос: логик эцэг хуудас руу
assert 'class="back noprint" href="/emp"' in get('/emp/1')
assert 'class="back noprint" href="/emp/1"' in get('/emp/1/edit')
assert 'class="back noprint" href="/"' in get('/report')
assert 'class="back noprint" href="/emp/1#turshlaga"' in get('/m/turshlaga/new/edit?emp=1')
assert 'class="back' not in get('/')
assert 'Албан хаагчаа сонгоно' in post('/m/hel/new/edit', {'emp_id': '999'})
assert 'Батболд' in get('/emp?q=Штаб') and 'Батболд' not in get('/emp?q=zzz')

r = get('/report')
assert '35-44' in r or '45-54' in r
assert 'Батболд' in get('/csv/emp') and '71.5' in get('/csv/biyiin')

# файл байршуулах (кирилл нэртэй)
bd = 'XyZ'
body = (f'--{bd}\r\nContent-Disposition: form-data; name="file"; filename="анкет.pdf"\r\n'
        f'Content-Type: application/pdf\r\n\r\n').encode() + b'%PDF-1.4 test' + f'\r\n--{bd}--\r\n'.encode()
req = urllib.request.Request(B + '/emp/1/upload', body, {'Content-Type': f'multipart/form-data; boundary={bd}'})
assert 'анкет.pdf' in op.open(req).read().decode()
assert op.open(B + '/file/1').read() == b'%PDF-1.4 test'

# профайл зураг: зөвхөн жинхэнэ зураг, солих, устгах
def photo(data):
    b = (f'--{bd}\r\nContent-Disposition: form-data; name="photo"; filename="p.jpg"\r\n\r\n').encode() + data + f'\r\n--{bd}--\r\n'.encode()
    try:
        return op.open(urllib.request.Request(B + '/emp/1/photo', b, {'Content-Type': f'multipart/form-data; boundary={bd}'})).read().decode()
    except urllib.error.HTTPError as e:
        return e.read().decode()
assert 'Зураг оруулах' in get('/emp/1')
assert 'Зөвхөн JPG, PNG' in photo(b'<script>alert(1)</script>')    # зураг биш файл орохгүй
assert 'data:image/png;base64,iVBORw0KG' in photo(b'\x89PNG\r\n\x1a\n' + b'x' * 50)
assert 'data:image/jpeg;base64,' in photo(b'\xff\xd8\xff' + b'y' * 50) and 'Зураг солих' in get('/emp/1')
assert 'Зураг оруулах' in post('/emp/1/photo/delete', {}) and 'data:image/jpeg' not in get('/emp/1')
photo(b'\xff\xd8\xff' + b'z' * 50)                                    # доор албан хаагчтай хамт устах ёстой

# зөвхөн харах эрхтэй хэрэглэгч засаж чадахгүй
post('/users', {'username': 'harah', 'password': 'harah1', 'role': 'viewer'})
assert op.open(B + '/backup').read()[:2] == b'PK'
op2 = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
op2.open(B + '/login', urllib.parse.urlencode({'username': 'harah', 'password': 'harah1'}).encode())
try:
    op2.open(B + '/emp/1/delete', b'')
    raise AssertionError('viewer устгаж чадлаа')
except urllib.error.HTTPError as e:
    assert e.code == 403
assert 'Батболд' in get('/emp')

post('/emp/1/delete', {})
assert 'Бүртгэл алга' in get('/m/biyiin')                         # дэд бүртгэл хамт устна
assert app.db().execute('SELECT COUNT(*) FROM photos').fetchone()[0] == 0   # зураг хамт устна
print('БҮХ ШАЛГАЛТ АМЖИЛТТАЙ')
