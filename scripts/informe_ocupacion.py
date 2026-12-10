# Informe especial (no publica datos): descarga el análisis de horarios PAA 2026 y describe sus hojas.
import os, sys, json, base64, openpyxl
sys.path.insert(0, os.path.dirname(__file__))
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload
info = json.loads(os.environ['GDRIVE_SA_JSON'])
svc = build('drive', 'v3', credentials=service_account.Credentials.from_service_account_info(info, scopes=['https://www.googleapis.com/auth/drive.readonly']), cache_discovery=False)
os.makedirs('salida', exist_ok=True)
p = 'salida/horarios_2026.xlsx'
with open(p, 'wb') as fh:
    d = MediaIoBaseDownload(fh, svc.files().get_media(fileId='1xmP-OYbbayL5HOwBYZ8ZaVYiUEYgOzHJ', supportsAllDrives=True))
    done = False
    while not done: _, done = d.next_chunk()
wb = openpyxl.load_workbook(p, read_only=True, data_only=True)
out = {}
for ws in wb.worksheets:
    ws.reset_dimensions(); rows = []
    for i, r in enumerate(ws.iter_rows(values_only=True)):
        if i >= 12: break
        rows.append([str(x)[:40] if x is not None else None for x in r[:60]])
    out[ws.title] = rows
print('B64:' + base64.b64encode(json.dumps(out, ensure_ascii=False).encode()).decode())
