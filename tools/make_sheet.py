"""Build script/Gunbuster_PCE_script.xlsx from the drafts (game text - never commit).
Sheets: V1 voice (movies), V2 voice (streams), V2 CD audio (draft English from script/v2_cdda_draft.py),
Screen text (script/screen_draft.py; staff credits not yet). Rebuild any time; the drafts in script/*.py are the source.
usage (Pillow-free, needs openpyxl): python -X utf8 tools/make_sheet.py"""
import sys, os, json, glob
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
sys.path.insert(0, 'script'); sys.path.insert(0, 'tools')
import v1_voice_draft, v2_voice_draft, v2_cdda_draft, screen_draft

WRAP = Alignment(wrap_text=True, vertical='top')
CHECK = PatternFill('solid', fgColor='FFF2CC')
import re
ILLEGAL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f]')

def sheet(wb, title, head, rows, widths):
    ws = wb.create_sheet(title); ws.append(head)
    for c in ws[1]: c.font = Font(bold=True)
    for r in rows:
        ws.append([ILLEGAL.sub('', x) if isinstance(x, str) else x for x in r])
        if any(isinstance(x, str) and 'CHECK' in x for x in r):
            for c in ws[ws.max_row]: c.fill = CHECK
    for i, w in enumerate(widths): ws.column_dimensions[chr(65 + i)].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row: c.alignment = WRAP
    ws.freeze_panes = 'A2'

def voice(rows_file, D, key):
    R = json.load(open(rows_file, encoding='utf8')); out = []
    for i, r in enumerate(R):
        v = D.get(i)
        ja, en, note = v[:3] if v else ('', '', 'dropped (no speech / hallucination)')     # 4th field = sub-timings
        out.append([i, f"{key}{r['mov' if key == 'mov' else 'file']:03d}", round(r['start'], 2),
                    round(r['end'], 2), r['ja'], ja, en, note, r['ps2_en'] if r['score'] else ''])
    return out

wb = Workbook(); wb.remove(wb.active)
H = ['#', 'clip', 'start s', 'end s', 'Whisper', 'Japanese (corrected)', 'English', 'note', 'PS2 match (reference)']
W = [5, 9, 7, 7, 40, 40, 50, 24, 40]
sheet(wb, 'V1 voice (movies)', H, voice('work/v1_voice_rows.json', v1_voice_draft.D, 'mov'), W)
import retime1                                                      # what is really shown (times fitted to the speech + script/v1_retime.py)
sheet(wb, 'V1 subtitles as built', ['movie', 'start s', 'end s', 'English'],
      [[m, round(a, 2), round(b, 2), t] for m, v in sorted(retime1.times().items()) for a, b, t in v], [7, 8, 8, 90])
import retime2                                                      # the same for Vol. 2 (+ script/v2_retime.py)
sheet(wb, 'V2 subtitles as built', ['voice / CD track', 'start s', 'end s', 'English'],
      [[k, round(a, 2), round(b, 2), t] for k, v in [(f'voice {f}', x) for f, x in sorted(retime2.times().items())]
       + [(f'track {t}', x) for t, x in sorted(retime2.cd_times().items())] for a, b, t in v], [16, 10, 10, 90])
sheet(wb, 'V2 voice (streams)', H, voice('work/v2_voice_rows.json', v2_voice_draft.D, 'voice'), W)
cd = []
for f in sorted(glob.glob('work/v2_cdda/track*.asr.json')):
    t = os.path.basename(f)[5:7]
    EN = v2_cdda_draft.T.get(int(t), [])
    for k, s in enumerate(json.load(open(f, encoding='utf8'))):
        en = EN[k] if k < len(EN) else ''
        note = 'CHECK' if en.startswith('?') else ('music' if int(t) in (3, 4, 40, 41) else '')
        cd.append([int(t), round(s['start'], 2), round(s['end'], 2), s['text'], en.lstrip('?'), note])
sheet(wb, 'V2 CD audio', ['track', 'start s', 'end s', 'Whisper', 'English', 'note'], cd, [6, 7, 7, 50, 50, 20])
X = json.load(open('work/screen_text.json', encoding='utf8')); F091 = json.load(open('work/f091_msgs_ja.json', encoding='utf8'))
rows = []
for x in X:
    d = screen_draft.S.get(x['file'], {}); en = d.get(x['ja'], '')
    if x['file'] == 'F091' and x['kind'] == 'msg' and x['ja'] in F091:
        en = ' // '.join(' / '.join(pg) for pg in screen_draft.F091_PAGES[F091.index(x['ja'])])
    if not en and x['ja'].startswith('ＣＵＴ'):
        import re as _r; m = _r.match(screen_draft.CUT_LABEL[0], x['ja']); rest = x['ja'][m.end():].lstrip('\\n') if m else ''
        en = screen_draft.CUT_LABEL[1].format(m.group(1)) + ('\\n' + d.get(rest, '') if rest else '') if m else ''
    if not en and x['file'] in ('F003', 'F006', 'R102', 'R114'): en = screen_draft.credit_en(x['ja'])
    note = '' if en else ('blank / binary' if len(x['ja']) <= 4 or not x['ja'].strip('\u3000 ') else 'CHECK no English')
    rows.append([f"Vol{x['vol']} {x['file']}", hex(x['addr']), x['kind'], len(x['refs']), x['ja'], en, note])
sheet(wb, 'Screen text', ['file', 'addr', 'kind', 'refs', 'Japanese', 'English', 'note'], rows, [10, 8, 5, 5, 50, 50, 18])
wb.save('script/Gunbuster_PCE_script.xlsx'); print('saved', [ws.title + f' ({ws.max_row - 1})' for ws in wb])
