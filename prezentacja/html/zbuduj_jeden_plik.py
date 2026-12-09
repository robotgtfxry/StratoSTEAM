# Składa html/ w jeden plik (obrazki i skrypty w środku) — do przeniesienia na USB.
# Użycie (z katalogu prezentacja/):  python html/zbuduj_jeden_plik.py html StratoSTEAM_prezentacja.html
import base64, re, sys, os
D = sys.argv[1]; OUT = sys.argv[2]
s = open(os.path.join(D, 'index.html'), encoding='utf-8').read()
def js(m):
    code = open(os.path.join(D, m.group(1)), encoding='utf-8').read()
    assert '</script' not in code.lower(), m.group(1)
    return '<script>' + code + '</script>'
s = re.sub(r'<script src="([^"]+)"></script>', js, s)
def img(m):
    data = base64.b64encode(open(os.path.join(D, m.group(1)), 'rb').read()).decode()
    mime = 'jpeg' if m.group(1).endswith('.jpg') else 'png'
    return 'src="data:image/' + mime + ';base64,' + data + '"'
s = re.sub(r'src="(img/[^"]+\.(?:png|jpg))"', img, s)
assert 'src="img/' not in s and 'src="js/' not in s
open(OUT, 'w', encoding='utf-8').write(s)
print(OUT, round(os.path.getsize(OUT) / 1e6, 1), 'MB')
