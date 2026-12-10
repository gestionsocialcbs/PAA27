# Informe especial (no publica datos): matriz de disponibilidad del reporte de horarios libres 2026 y columnas del reporte 2027 de
# actividades complementarias. Solo lee las hojas Notas, Matriz de Disponibilidad y Resumen por Instalación (sin datos de personal).
import os, sys, json, gzip, base64, collections, openpyxl
sys.path.insert(0, os.path.dirname(__file__))
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
from actualizar_desde_drive import listar, descargar, fecha_de_nombre, iso, CARPETAS
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
p = '/tmp/h.xlsx'
with open(p, 'wb') as fh:
    d = MediaIoBaseDownload(fh, svc.files().get_media(fileId='1xmP-OYbbayL5HOwBYZ8ZaVYiUEYgOzHJ', supportsAllDrives=True)); done = False
    while not done: _, done = d.next_chunk()
wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
res = {}
ws = wb['Notas']; ws.reset_dimensions(); res['notas'] = [str(r[0]) for r in ws.iter_rows(values_only=True) if r and r[0]]
ws = wb['Matriz de Disponibilidad']; ws.reset_dimensions(); rows = list(ws.iter_rows(values_only=True))
hi = next(i for i, r in enumerate(rows) if r and r[0] == 'CVE'); hdr = rows[hi]
res['matriz_hdr'] = [str(x) for x in hdr[:8]]; res['matriz_dias'] = [str(x) for x in rows[hi - 1] if x]
vals = collections.Counter(); mat = []
for r in rows[hi + 1:]:
    if not r or r[0] in (None, ''): continue
    cel = [str(x).strip() if x is not None else '' for x in r[7:7 + 112]]
    vals.update(cel)
    mat.append(dict(cve=str(r[0]), ooad=str(r[1]), uopsi=str(r[2]), cve_inst=str(r[3]), tipo=str(r[4]), subtipo=str(r[5]), inst=str(r[6]),
                    b=''.join('0' if c in ('', 'Sin programación') else ('C' if c == 'Curso' else 'T' if c == 'Taller' else 'A' if c == 'Actividad Complementaria' else 'M') for c in cel)))
res['valores'] = dict(vals.most_common(20)); res['matriz'] = mat
ws = wb['Resumen por Instalación']; ws.reset_dimensions(); rr = list(ws.iter_rows(values_only=True))
res['resumen_hdr'] = [str(x) for x in rr[0]]; res['resumen'] = [[str(x) for x in r] for r in rr[1:] if r and r[0]]
# Columnas del reporte 2027 de actividades complementarias (solo encabezados).
dias = [(fecha_de_nombre(c['name']) or iso(c['createdTime']).date(), c) for c in listar(svc, CARPETAS['PAA'], carpetas=True)]
_, dia = max(dias, key=lambda x: (x[0], x[1]['createdTime']))
f = max([x for x in listar(svc, dia['id']) if x['name'].upper().startswith('REPORTE_PAA_ACOMPLEMENTARIA')], key=lambda x: x['modifiedTime'])
q = '/tmp/' + f['name']; descargar(svc, f, q)
wb2 = openpyxl.load_workbook(q, read_only=True, data_only=True)
for w2 in wb2.worksheets:
    w2.reset_dimensions()
    for r in w2.iter_rows(values_only=True):
        if r and 'CVE_OOAD' in r: res['ac2027_hdr'] = [str(x) for x in r]; break
    if 'ac2027_hdr' in res: break
b = base64.b64encode(gzip.compress(json.dumps(res, ensure_ascii=False).encode())).decode()
for i in range(0, len(b), 60000): print(f'B64{i // 60000:03d}:' + b[i:i + 60000])
print('FIN', len(b))
