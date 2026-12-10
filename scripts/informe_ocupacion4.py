# Informe especial (no publica datos): grupos e inscripciones por instalación y actividad, PAA 2026 (hoja PAA_2026) y registro 2027
# (REPORTE_PAA_CURSOS y REPORTE_PAA_ACOMPLEMENTARIA). Sin Centros de Extensión ni grupos sin instalación; solo unidades del catálogo.
# Solo imprime agregados por instalación y actividad (sin datos de instructores ni de personal).
import os, sys, re, json, gzip, base64, unicodedata, collections, openpyxl
sys.path.insert(0, os.path.dirname(__file__))
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from actualizar_desde_drive import listar, descargar, fecha_de_nombre, iso, CARPETAS
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
uo = {int(u['cve_uo']) for u in json.load(open('datos/unidades_operativas.json'))}
def llave(n):
    s = unicodedata.normalize('NFD', str(n or '')).encode('ascii', 'ignore').decode().lower()
    s = re.sub(r'[^a-z0-9 ()]', ' ', s); s = re.sub(r'\s+', ' ', s).strip()
    return re.sub(r' 1$', '', s)
def num(v):
    try: return float(str(v).strip())
    except (TypeError, ValueError): return 0.0
A = collections.defaultdict(lambda: [0, 0.0]); NOM = {}
def procesar(path, anio, hoja=None, tipo_fijo=None):
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    hojas = [wb[hoja]] if hoja else wb.worksheets
    for ws in hojas:
        ws.reset_dimensions(); it = ws.iter_rows(values_only=True); hdr = None
        for r in it:
            if r and 'CVE_OOAD' in r and 'CVE_ACTIVIDAD' in r: hdr = list(r); break
        if not hdr: continue
        I = {c: i for i, c in enumerate(hdr) if c}
        tcol = next((c for c in ('DES_TIPO_ACTIVIDAD', 'DES_TIPO DE ACTIVIDAD') if c in I), None)
        for r in it:
            if not r or r[I['CVE_OOAD']] in (None, ''): continue
            try: o, u = int(r[I['CVE_OOAD']]), int(r[I['CVE_UOPSI']])
            except (TypeError, ValueError): continue
            if o * 1000 + u not in uo or str(r[I['CVE_CEC']]).strip() not in ('0', '', 'None'): continue
            nm = re.sub(r'\s+', ' ', str(r[I['DES_INSTALACION']] or '')).strip()
            if not nm or nm.upper().startswith('SIN INSTALACI'): continue
            cl = str(r[I['CVE_ACTIVIDAD']]).strip()
            k = (anio, f'{o}-{u}', llave(nm), cl)
            NOM[k] = (str(r[I['DES_ACTIVIDAD']] or '').strip(), tipo_fijo or (str(r[I[tcol]] or '').strip() if tcol else ''))
            A[k][0] += 1; A[k][1] += num(r[I['CAN_CUPO']])
        break
p = '/tmp/h.xlsx'
with open(p, 'wb') as fh:
    d = MediaIoBaseDownload(fh, svc.files().get_media(fileId='1xmP-OYbbayL5HOwBYZ8ZaVYiUEYgOzHJ', supportsAllDrives=True)); done = False
    while not done: _, done = d.next_chunk()
procesar(p, '2026', hoja='PAA_2026')
dias = [(fecha_de_nombre(c['name']) or iso(c['createdTime']).date(), c) for c in listar(svc, CARPETAS['PAA'], carpetas=True)]
_, dia = max(dias, key=lambda x: (x[0], x[1]['createdTime']))
for pref, tf in (('REPORTE_PAA_CURSOS', None), ('REPORTE_PAA_ACOMPLEMENTARIA', None)):
    f = max([x for x in listar(svc, dia['id']) if x['name'].upper().startswith(pref)], key=lambda x: x['modifiedTime'])
    q = '/tmp/' + f['name']; descargar(svc, f, q); procesar(q, '2027', tipo_fijo=tf)
rows = [dict(anio=k[0], unidad=k[1], inst=k[2], clave=k[3], actividad=NOM[k][0], tipo=NOM[k][1], grupos=v[0], inscripciones=round(v[1])) for k, v in A.items()]
b = base64.b64encode(gzip.compress(json.dumps(rows, ensure_ascii=False).encode())).decode()
for i in range(0, len(b), 60000): print(f'B64{i // 60000:03d}:' + b[i:i + 60000])
print('FIN', len(b), len(rows))
