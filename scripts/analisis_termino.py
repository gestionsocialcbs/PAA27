# Análisis puntual (no publica datos): periodos de término de los grupos del REPORTE PAA CURSOS más reciente.
import os, sys, io, json, datetime, collections, tempfile, openpyxl
sys.path.insert(0, os.path.dirname(__file__))
from actualizar_desde_drive import listar, descargar, fecha_de_nombre, iso, CARPETAS
from google.oauth2 import service_account
from googleapiclient.discovery import build
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
dias = [(fecha_de_nombre(c['name']) or iso(c['createdTime']).date(), c) for c in listar(svc, CARPETAS['PAA'], carpetas=True)]
_, dia = max(dias, key=lambda x: (x[0], x[1]['createdTime']))
f = max([x for x in listar(svc, dia['id']) if x['name'].upper().startswith('REPORTE_PAA_CURSOS')], key=lambda x: x['modifiedTime'])
p = os.path.join(tempfile.mkdtemp(), f['name']); descargar(svc, f, p)
wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
hdr = None
for ws in wb.worksheets:
    ws.reset_dimensions(); it = ws.iter_rows(values_only=True)
    for r in it:
        if r and 'CAN_CUPO' in r and 'CVE_OOAD' in r: hdr = list(r); break
    if hdr: break
I = {c: hdr.index(c) for c in ['CVE_OOAD', 'DES_AREA', 'CVE_ACTIVIDAD', 'DES_ACTIVIDAD', 'DES_TIPO_CURSO', 'FEC_FECHA_INICIO', 'FEC_FECHA_TERMINO', 'CAN_CUPO', 'CAN_ASISTENCIAS', 'CVE_CEC']}
def fd(v):
    if isinstance(v, datetime.datetime): return v.date()
    if isinstance(v, datetime.date): return v
    s = str(v).strip()[:10]
    for fm in ('%Y-%m-%d', '%d/%m/%Y'):
        try: return datetime.datetime.strptime(s, fm).date()
        except ValueError: pass
def nm(v):
    try: return float(v)
    except Exception: return 0.0
z = lambda: [0, 0.0]
mes = collections.defaultdict(z); sem = collections.defaultdict(z); area_mes = collections.defaultdict(z); ooad_mes = collections.defaultdict(z)
ini_mes = collections.defaultdict(z); activos = collections.defaultdict(z); dur = []; tipo_mes = collections.defaultdict(z)
cvr = dict(ini=collections.defaultdict(z), fin=collections.defaultdict(z), fin_mes=collections.defaultdict(z), nombres=collections.Counter(), area=collections.Counter(), dur=[], ooad=collections.Counter())
sinf = 0; n = 0
lmes = collections.defaultdict(z); lsem = collections.defaultdict(z); lcvr = collections.defaultdict(z); lact = collections.defaultdict(z); ldur = {}
for ws in wb.worksheets:
    ws.reset_dimensions(); it = ws.iter_rows(values_only=True); vis = False
    for r in it:
        if not vis:
            if r and list(r) == hdr: vis = True
            continue
        if not r or r[I['CVE_OOAD']] in (None, ''): continue
        n += 1
        a, b, c = fd(r[I['FEC_FECHA_INICIO']]), fd(r[I['FEC_FECHA_TERMINO']]), nm(r[I['CAN_CUPO']])
        area = str(r[I['DES_AREA']] or '').strip(); act = str(r[I['DES_ACTIVIDAD']] or '').strip()
        if not b: sinf += 1; continue
        lug = 'CEC' if str(r[I['CVE_CEC']]).strip() not in ('0', '', 'None') else 'UO'
        lmes[lug + '|' + b.strftime('%Y-%m')][0] += 1; lmes[lug + '|' + b.strftime('%Y-%m')][1] += c
        lsem[lug + '|' + (b - datetime.timedelta(days=b.weekday())).isoformat()][0] += 1; lsem[lug + '|' + (b - datetime.timedelta(days=b.weekday())).isoformat()][1] += c
        if a: ldur.setdefault(lug, []).append((b - a).days + 1)
        if 'VACACIONAL' in act.upper() or 'VERANO' in act.upper(): lcvr[lug + '|' + act + '|' + b.isoformat()][0] += 1; lcvr[lug + '|' + act + '|' + b.isoformat()][1] += c
        if a:
            for m in range(1, 13):
                m0 = datetime.date(2027, m, 1); m1 = datetime.date(2027 + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)
                if a <= m1 and b >= m0: lact[lug + '|2027-%02d' % m][0] += 1; lact[lug + '|2027-%02d' % m][1] += c
        k = b.strftime('%Y-%m'); mes[k][0] += 1; mes[k][1] += c
        w = (b - datetime.timedelta(days=b.weekday())).isoformat(); sem[w][0] += 1; sem[w][1] += c
        area_mes[area + '|' + k][0] += 1; area_mes[area + '|' + k][1] += c
        ooad_mes[str(r[I['CVE_OOAD']]) + '|' + k][0] += 1; ooad_mes[str(r[I['CVE_OOAD']]) + '|' + k][1] += c
        tipo_mes[str(r[I['DES_TIPO_CURSO']] or '') + '|' + k][0] += 1; tipo_mes[str(r[I['DES_TIPO_CURSO']] or '') + '|' + k][1] += c
        if a:
            ini_mes[a.strftime('%Y-%m')][0] += 1; ini_mes[a.strftime('%Y-%m')][1] += c
            dur.append((b - a).days + 1)
            for m in range(1, 13):
                m0 = datetime.date(2027, m, 1); m1 = datetime.date(2027 + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)
                if a <= m1 and b >= m0: activos['2027-%02d' % m][0] += 1; activos['2027-%02d' % m][1] += c
        if 'VACACIONAL' in act.upper() or 'VERANO' in act.upper():
            cvr['nombres'][act] += 1; cvr['area'][area] += 1; cvr['ooad'][str(r[I['CVE_OOAD']])] += 1
            cvr['fin'][b.isoformat()][0] += 1; cvr['fin'][b.isoformat()][1] += c; cvr['fin_mes'][k][0] += 1; cvr['fin_mes'][k][1] += c
            if a: cvr['ini'][a.isoformat()][0] += 1; cvr['ini'][a.isoformat()][1] += c; cvr['dur'].append((b - a).days + 1)
q = lambda v, p: sorted(v)[int(p * (len(v) - 1))] if v else None
out = dict(lugar_mes=lmes, lugar_semana=lsem, lugar_cvr=lcvr, lugar_activos=lact, lugar_dur={k: dict(p25=q(v, .25), mediana=q(v, .5), p75=q(v, .75)) for k, v in ldur.items()}, archivo=f['name'], filas=n, sin_fecha_termino=sinf, mes_termino=mes, semana_termino=sem, mes_inicio=ini_mes, activos_por_mes=activos, area_mes=area_mes, ooad_mes=ooad_mes, tipo_mes=tipo_mes,
           duracion_dias=dict(p10=q(dur, .1), p25=q(dur, .25), mediana=q(dur, .5), p75=q(dur, .75), p90=q(dur, .9)),
           cvr=dict(nombres=cvr['nombres'], area=cvr['area'], ooad=cvr['ooad'], ini=cvr['ini'], fin=cvr['fin'], fin_mes=cvr['fin_mes'], duracion=dict(min=min(cvr['dur'] or [0]), mediana=q(cvr['dur'], .5), max=max(cvr['dur'] or [0]))))
import base64; print('<<<B64>>>' + base64.b64encode(json.dumps(out, default=lambda o: o).encode()).decode() + '<<<FIN>>>')
