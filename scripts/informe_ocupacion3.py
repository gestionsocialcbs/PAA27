# Informe especial (no publica datos): matriz semanal de ocupación 2027 con el método del reporte de horarios libres 2026.
# Une REPORTE_PAA_CURSOS y REPORTE_PAA_ACOMPLEMENTARIA más recientes; por instalación (unidad + CVE_INSTALACION, sin Centros de
# Extensión ni grupos sin instalación) marca los 112 bloques (7 días × 16 horas, 06:00 a 22:00) con alguna actividad, según
# REF_HORA_INICIO / REF_HORA_TERMINO y DES_DIAS_SEMANA_NOM, sin considerar fechas. Solo imprime la matriz por instalación.
import os, sys, re, json, gzip, base64, collections, openpyxl
sys.path.insert(0, os.path.dirname(__file__))
from google.oauth2 import service_account
from googleapiclient.discovery import build
from actualizar_desde_drive import listar, descargar, fecha_de_nombre, iso, CARPETAS
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
uo = {int(u['cve_uo']) for u in json.load(open('datos/unidades_operativas.json'))}
dias = [(fecha_de_nombre(c['name']) or iso(c['createdTime']).date(), c) for c in listar(svc, CARPETAS['PAA'], carpetas=True)]
_, dia = max(dias, key=lambda x: (x[0], x[1]['createdTime']))
DIAS = {'lun': 0, 'mar': 1, 'mie': 2, 'mié': 2, 'jue': 3, 'vie': 4, 'sab': 5, 'sáb': 5, 'dom': 6}
def dias_de(v): return {DIAS[x.strip().lower()[:3]] for x in str(v or '').split(',') if x.strip().lower()[:3] in DIAS}
def minutos(v):
    try: hh, mm = str(v).strip()[:5].split(':'); return int(hh) * 60 + int(mm)
    except ValueError: return None
M = collections.defaultdict(lambda: [0] * 112); NOM = {}; ctl = collections.Counter(); archivos = []
for pref in ('REPORTE_PAA_CURSOS', 'REPORTE_PAA_ACOMPLEMENTARIA'):
    f = max([x for x in listar(svc, dia['id']) if x['name'].upper().startswith(pref)], key=lambda x: x['modifiedTime'])
    archivos.append(f['name']); q = '/tmp/' + f['name']; descargar(svc, f, q)
    wb = openpyxl.load_workbook(q, read_only=True, data_only=True); hdr = None
    for ws in wb.worksheets:
        ws.reset_dimensions(); it = ws.iter_rows(values_only=True)
        for r in it:
            if r and 'CVE_OOAD' in r and 'REF_HORA_INICIO' in r: hdr = list(r); break
        if hdr: break
    I = {c: i for i, c in enumerate(hdr) if c}
    for r in it:
        if not r or r[I['CVE_OOAD']] in (None, ''): continue
        ctl[pref + '_filas'] += 1
        try: o, u = int(r[I['CVE_OOAD']]), int(r[I['CVE_UOPSI']])
        except (TypeError, ValueError): ctl[pref + '_sin_clave'] += 1; continue
        if o * 1000 + u not in uo: ctl[pref + '_fuera'] += 1; continue
        if str(r[I['CVE_CEC']]).strip() not in ('0', '', 'None'): ctl[pref + '_cec'] += 1; continue
        nm = re.sub(r'\s+', ' ', str(r[I['DES_INSTALACION']] or '')).strip()
        if not nm or nm.upper().startswith('SIN INSTALACI'): ctl[pref + '_sin_inst'] += 1; continue
        k = (f'{o}-{u}', str(r[I['CVE_INSTALACION']]).strip()); NOM.setdefault(k, nm)
        hi, hf, ds = minutos(r[I['REF_HORA_INICIO']]), minutos(r[I['REF_HORA_TERMINO']]), dias_de(r[I['DES_DIAS_SEMANA_NOM']])
        b = M[k]
        if hi is None or hf is None or hf <= hi or not ds: ctl[pref + '_sin_horario'] += 1; continue
        for d in ds:
            for h in range(16):
                if hi < (6 + h + 1) * 60 and hf > (6 + h) * 60: b[d * 16 + h] = 1
rows = [dict(unidad=k[0], cve_instalacion=k[1], instalacion=NOM[k], b=''.join(map(str, v))) for k, v in M.items()]
res = dict(archivos=archivos, control=dict(ctl), matriz=rows, promedio=sum(sum(x) for x in M.values()) / 112 / max(1, len(M)))
b = base64.b64encode(gzip.compress(json.dumps(res, ensure_ascii=False).encode())).decode()
for i in range(0, len(b), 60000): print(f'B64{i // 60000:03d}:' + b[i:i + 60000])
print('FIN', len(b))
