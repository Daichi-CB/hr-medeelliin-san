// Онлайн үзүүлэн: app.py-г хөтөч дотор (Pyodide) ажиллуулж, HTTP хүсэлтийн оронд шууд дуудна.
// Өгөгдөл тухайн хөтчийн IndexedDB-д хадгалагдана, сервер рүү юу ч явахгүй.
{
const NOTE = '<p class="demo-note">Онлайн үзүүлэн: мэдээлэл зөвхөн таны хөтөчид хадгалагдана, бүх нэр зохиомол. ' +
  'Нэвтрэх: <b>admin</b> / <b>admin</b> · <a href="#" id="demo-reset">Анхны жишээ мэдээлэл рүү буцаах</a></p>';
const SHIM = `
import io, os, sys
os.environ['HR_DATA'] = '/data'
sys.path.insert(0, '/home/pyodide')
import app
app.init_db()

class Demo(app.App):
    def __init__(self, path, headers, body):
        self.path, self.headers, self.rfile = path, headers, io.BytesIO(body)
    def send(self, body, code=200, ctype='text/html; charset=utf-8', headers=()):
        self.out = (code, ctype, dict(headers), body.encode() if isinstance(body, str) else body)

def handle(method, path, body, ctype, cookie):
    b = bytes(body.to_bytes()) if body is not None else b''
    h = Demo(path, {'Cookie': cookie, 'Content-Type': ctype, 'Content-Length': str(len(b))}, b)
    h.route(method)
    code, ct, hd, data = h.out
    return [code, ct, hd.get('Location', ''), hd.get('Set-Cookie', ''), hd.get('Content-Disposition', ''), memoryview(data)]
`;
let py, handle, cookie = '', cur = '/';
const sync = load => new Promise((ok, no) => py.FS.syncfs(load, e => e ? no(e) : ok()));

const step = s => { const b = document.getElementById('boot'); if (b) b.firstChild.textContent = s; };

async function start() {
  const slow = setTimeout(() => document.getElementById('boot')?.insertAdjacentHTML('beforeend',
    '<br><small>Удаан байна: ~16 МБ татаж байгаа тул интернэт удаан бол 1–2 минут болно.</small>'), 30000);
  navigator.storage?.persist?.();  // хөтөч зай гаргахдаа энэ сайтын мэдээллийг автоматаар бүү устга
  step('1/3 Python ачаалж байна (~16 МБ, анх удаа л татна)…');
  py = await loadPyodide({ indexURL: new URL('pyodide/', location.href).href });
  step('2/3 Нэмэлт сан ачаалж байна…');
  await py.loadPackage(['sqlite3', 'hashlib']);  // hashlib: pbkdf2_hmac (нууц үг) OpenSSL-тэй тусдаа багц
  step('3/3 Мэдээлэл нээж байна…');
  py.FS.mkdirTree('/data');
  py.FS.mount(py.FS.filesystems.IDBFS, {}, '/data');
  await sync(true);
  clearTimeout(slow);
  if (!py.FS.analyzePath('/data/hr.db').exists)
    py.FS.writeFile('/data/hr.db', new Uint8Array(await (await fetch('demo.db')).arrayBuffer()));
  for (const f of ['app.py', 'icons.py'])
    py.FS.writeFile('/home/pyodide/' + f, await (await fetch(f)).text());
  py.runPython(SHIM);
  handle = py.globals.get('handle');
  await sync(false);
  addEventListener('hashchange', route);
  document.addEventListener('click', onClick, true);
  document.addEventListener('submit', onSubmit, true);
  route();
}

function route() { go('GET', location.hash.slice(1) || '/'); }

function navigate(p) {
  if (location.hash.slice(1) === p) route(); else location.hash = p;
}

async function go(method, path, body = null, ctype = '') {
  const r = handle(method, path, body, ctype, cookie);
  const [code, ct, loc, setc, disp, data] = r.toJs();
  r.destroy();
  if (setc) cookie = setc.startsWith('sid=;') ? '' : setc.split(';')[0];
  if (method === 'POST') await sync(false);
  if (loc) return navigate(loc);
  if (!ct.startsWith('text/html')) return download(data, ct, disp);
  cur = path;
  render(new TextDecoder().decode(data), path);
}

function render(html, path) {
  const d = new DOMParser().parseFromString(html, 'text/html');
  document.title = d.title;
  document.getElementById('app-style').textContent = d.querySelector('style').textContent;
  for (const a of d.body.attributes) document.body.setAttribute(a.name, a.value);
  document.body.innerHTML = d.body.innerHTML + NOTE;
  const frag = path.split('#')[1];
  const el = frag && document.getElementById(frag);
  if (el) el.scrollIntoView(); else scrollTo(0, 0);
}

function download(data, ct, disp) {
  const m = disp.match(/filename\*=UTF-8''([^;]+)/) || disp.match(/filename="([^"]+)"/);
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([data], { type: ct }));
  a.download = m ? decodeURIComponent(m[1]) : 'file';
  a.click();
}

function onClick(e) {
  if (e.target.id === 'demo-reset') { e.preventDefault(); return reset(); }
  const a = e.target.closest('a[href^="/"]');
  if (!a) return;
  e.preventDefault();
  const p = a.getAttribute('href');
  if (/^\/(csv\/|file\/|backup)/.test(p)) go('GET', p); else navigate(p);
}

async function onSubmit(e) {
  const f = e.target;
  e.preventDefault();
  e.stopPropagation();  // маягтын өөрийн onsubmit="confirm(...)"-г доор орлуулна
  if (/confirm/.test(f.getAttribute('onsubmit') || '') && !confirm('Устгахдаа итгэлтэй байна уу?')) return;
  const action = f.getAttribute('action') || cur;
  const fd = new FormData(f, e.submitter);  // дарсан товчны нэр (жишээ: add_slot) хамт явна
  if ((f.getAttribute('method') || 'get').toLowerCase() !== 'post')
    return navigate(action.split('?')[0] + '?' + new URLSearchParams(fd));
  if (f.enctype === 'multipart/form-data') {
    const req = new Request(location.href, { method: 'POST', body: fd });
    return go('POST', action, new Uint8Array(await req.arrayBuffer()), req.headers.get('content-type'));
  }
  go('POST', action, new TextEncoder().encode(new URLSearchParams(fd).toString()), 'application/x-www-form-urlencoded');
}

async function reset() {
  if (!confirm('Таны оруулсан бүх өөрчлөлт устаж, жишээ мэдээлэл рүү буцна. Үргэлжлүүлэх үү?')) return;
  py.FS.unlink('/data/hr.db');
  for (const n of py.FS.readdir('/data/uploads')) if (n[0] !== '.') py.FS.unlink('/data/uploads/' + n);
  await sync(false);
  location.hash = '';
  location.reload();
}

start().catch(err => {
  document.getElementById('boot').textContent = 'Программ ачаалж чадсангүй. Хуудсыг дахин ачаална уу. (' + err + ')';
  console.error(err);
});
}
