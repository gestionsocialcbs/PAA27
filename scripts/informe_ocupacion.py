# Informe especial (no publica datos): tiempos de uso PAA 2026 por instalación con el mismo método que avance_uso.json.
# Solo imprime agregados por instalación (sin nombres de instructores ni datos de personal), comprimidos en base64.
import os, sys, io, re, json, gzip, base64, datetime, collections, openpyxl
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
p = '/tmp/horarios_2026.xlsx'
with open(p, 'wb') as fh:
    d = MediaIoBaseDownload(fh, svc.files().get_media(fileId='1xmP-OYbbayL5HOwBYZ8ZaVYiUEYgOzHJ', supportsAllDrives=True))
    done = False
    while not done: _, done = d.next_chunk()
uo = {r['cve_uo']: r for r in json.load(open('datos/unidades_operativas.json'))}
inst = {r['cve_instalacion']: r for r in json.load(open('datos/instalaciones.json'))}
AREA = {'CULTURA FÍSICA Y DEPORTE': 'Cultura Física y Deporte', 'PROMOCIÓN DE LA SALUD': 'Promoción de la Salud',
        'CAPACITACION Y ADIESTRAMIENTO TECNICO': 'Capacitación y Adiestramiento Técnico', 'CAPACITACIÓN Y ADIESTRAMIENTO TÉCNICO': 'Capacitación y Adiestramiento Técnico',
        'DESARROLLO CULTURAL': 'Desarrollo Cultural', 'CECART': 'CECART', 'CASSAAM': 'CASSAAM'}
wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
ws = wb['PAA_2026']; ws.reset_dimensions(); it = ws.iter_rows(values_only=True)
hdr = list(next(it)); I = {c: i for i, c in enumerate(hdr) if c}
def num(v):
    try: return float(str(v).strip())
    except (TypeError, ValueError): return 0.0
def fecha_de(v):
    if isinstance(v, datetime.datetime): return v.date()
    if isinstance(v, datetime.date): return v
    s = str(v).strip()[:10]
    for f in ('%Y-%m-%d', '%d/%m/%Y'):
        try: return datetime.datetime.strptime(s, f).date()
        except ValueError: pass
DIAS = {'lun': 0, 'mar': 1, 'mie': 2, 'mié': 2, 'jue': 3, 'vie': 4, 'sab': 5, 'sáb': 5, 'dom': 6}
def dias_de(v): return {DIAS[x.strip().lower()[:3]] for x in str(v or '').split(',') if x.strip().lower()[:3] in DIAS}
def minutos(v):
    try: hh, mm = str(v).strip()[:5].split(':'); return int(hh) * 60 + int(mm)
    except ValueError: return None
USO = collections.defaultdict(list); NOM = {}; AG = collections.defaultdict(lambda: [0, 0.0, 0.0]); AGA = collections.defaultdict(lambda: [0, 0.0])
ctl = collections.Counter(); filtro = collections.Counter(); anios = collections.Counter()
for r in it:
    if not r or r[I['CVE_OOAD']] in (None, ''): continue
    r = list(r) + [None] * (len(hdr) - len(r)); ctl['filas'] += 1
    filtro[str(r[I['FILTRO']])[:30] if 'FILTRO' in I else '-'] += 1
    try: o, u = int(r[I['CVE_OOAD']]), int(r[I['CVE_UOPSI']])
    except (TypeError, ValueError): ctl['sin_clave'] += 1; continue
    if o * 1000 + u not in uo: ctl['fuera'] += 1; continue
    unidad = f'{o}-{u}'; area = AREA.get(str(r[I['DES_AREA']]).strip().upper(), str(r[I['DES_AREA']]).strip())
    ck = r[I['CVE_INSTALACION']]
    try: ck = int(ck)
    except (TypeError, ValueError): pass
    cec = str(r[I['CVE_CEC']]).strip() not in ('0', '', 'None')
    nm = re.sub(r'\s+', ' ', str(r[I['DES_INSTALACION']] or '')).strip()
    key = 'CEC' if cec else str(ck)
    AGA[(unidad, area, 'CEC' if cec else 'UO')][0] += 1; AGA[(unidad, area, 'CEC' if cec else 'UO')][1] += num(r[I['CAN_CUPO']])
    if cec or not nm or nm.upper() == 'SIN INSTALACION': ctl['cec_o_sin'] += 1; continue
    NOM[(unidad, key)] = (nm, inst[ck]['tipo_instalacion'] if ck in inst else re.sub(r'\s+\d+$', '', nm).strip().capitalize())
    a = AG[(unidad, key)]; a[0] += 1; a[1] += num(r[I['CAN_CUPO']]); a[2] += num(r[I['CAN_ASISTENCIAS']])
    ini, fin = fecha_de(r[I['FEC_FECHA_INICIO']]), fecha_de(r[I['FEC_FECHA_TERMINO']])
    if ini: anios[ini.year] += 1
    hi, hf, ds = minutos(r[I['REF_HORA_INICIO']]), minutos(r[I['REF_HORA_TERMINO']]), dias_de(r[I['DES_DIAS_SEMANA_NOM']])
    if ini and fin and hi is not None and hf is not None and hf > hi and ds: USO[(unidad, key)].append((ini, max(fin, ini), ds, hi, hf))
    else: ctl['sin_horario'] += 1
rows = []
for (unidad, key), gs in USO.items():
    h0 = min(g[3] for g in gs) // 60 * 60; h1 = -(-max(g[4] for g in gs) // 60) * 60; nh = (h1 - h0) / 60
    dias = set().union(*[g[2] for g in gs]); d0, d1 = min(g[0] for g in gs), max(g[1] for g in gs)
    fechas = bloques = 0; f_dia = [0] * 7; hit = [[0] * 17 for _ in range(7)]; hora_tot = collections.Counter(); m_occ, m_disp = [0.0] * 12, [0.0] * 12
    d = d0
    while d <= d1:
        wd = d.weekday()
        if wd in dias:
            fechas += 1; f_dia[wd] += 1; occ = set()
            for (gi, gf, gd, a, b) in gs:
                if gi <= d <= gf and wd in gd: occ.update(range(a // 15, -(-b // 15)))
            bloques += len(occ)
            for h in {x // 4 for x in occ}:
                hora_tot[h] += 1
                if 6 <= h <= 22: hit[wd][h - 6] += 1
            m_occ[d.month - 1] += len(occ) / 4; m_disp[d.month - 1] += nh
        d += datetime.timedelta(days=1)
    hd, ho = fechas * nh, bloques / 4; sem = ((d1 - d0).days + 1) / 7
    hp, hpn = max(hora_tot.items(), key=lambda kv: (kv[1], -kv[0])) if hora_tot else (None, 0)
    g = AG[(unidad, key)]
    rows.append(dict(unidad=unidad, cve_instalacion=key, instalacion=NOM[(unidad, key)][0], tipo_instalacion=NOM[(unidad, key)][1],
        grupos=g[0], inscripciones=round(g[1]), asistencias=round(g[2]), horario=f'{h0 // 60:02d}:00 a {h1 // 60:02d}:00', horas_dia=round(nh, 2), dias_n=len(dias),
        fecha_inicio=d0.isoformat(), fecha_termino=d1.isoformat(), horas_disponibles=round(hd, 2), horas_ocupadas=round(ho, 2),
        ocupacion=round(ho / hd, 4) if hd else None, horas_semana=round(ho / sem, 1), horas_semana_disp=round(hd / sem, 1),
        hora_pico=f'{hp:02d}:00' if hp is not None else None,
        heat=','.join(str(round(hit[w][h] * 100 / f_dia[w])) if f_dia[w] else '0' for w in range(7) for h in range(17)),
        mes_ocupadas=','.join(str(round(v, 2)) for v in m_occ), mes_disponibles=','.join(str(round(v, 2)) for v in m_disp)))
res = dict(uso=rows, area=[dict(unidad=k[0], area=k[1], lugar=k[2], grupos=v[0], inscripciones=round(v[1])) for k, v in AGA.items()],
           control=dict(ctl), filtro=dict(filtro.most_common(10)), anios=dict(anios), columnas=hdr)
b = base64.b64encode(gzip.compress(json.dumps(res, ensure_ascii=False).encode())).decode()
for i in range(0, len(b), 60000): print(f'B64{i // 60000:03d}:' + b[i:i + 60000])
print('FIN', len(b))
