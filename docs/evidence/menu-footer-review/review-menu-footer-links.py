import json
from pathlib import Path
from html.parser import HTMLParser
from urllib.parse import urlsplit
from urllib.request import urlopen

root=Path('/home/jj/lab/cswg/datatracker')
domains=('ietf.org','irtf.org','iab.org','ietf-ipm.org','rfc-editor.org','iana.org')
class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.section=None
        self.anchor=None
        self.found=[]
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag in ('nav','footer'):
            self.section=tag
        if tag=='a':
            href=attrs.get('href','')
            hostname=urlsplit(href).hostname or ''
            inherited=any(hostname==d or hostname.endswith('.'+d) for d in domains)
            upstream='github.com/ietf-tools/datatracker' in href
            if inherited or upstream or href.startswith('mailto:tools-help@ietf.org'):
                self.anchor={'section':self.section or 'page','href':href,'label':''}
    def handle_data(self, text):
        if self.anchor is not None:
            self.anchor['label']+=text
    def handle_endtag(self,tag):
        if tag=='a' and self.anchor is not None:
            self.anchor['label']=' '.join(self.anchor['label'].split())
            self.found.append(self.anchor)
            self.anchor=None
        if tag in ('nav','footer'):
            self.section=None

pages=[]
for path in ('/','/doc/search/?name=mcp&type=slides',
             '/meeting/mcp-503-cswg-workshop-status/session/cswg','/release/about'):
    with urlopen('http://127.0.0.1:8000'+path, timeout=20) as response:
        assert urlsplit(response.url).hostname in ('127.0.0.1','localhost')
        html=response.read().decode('utf-8')
        parser=Links()
        parser.feed(html)
        pages.append({'path':path,'http_status':response.status,'inherited_links':parser.found})
result={'scope':'Anonymous local rendered-anchor review on four pages; links were inspected, not followed',
        'application_records_changed':False,'pages':pages,
        'unique_inherited_destinations':sorted({a['href'] for p in pages for a in p['inherited_links']})}
folder=root/'docs/evidence/menu-footer-review'
folder.mkdir(parents=True, exist_ok=True)
(folder/'rendered-links.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'pages':len(pages),'unique_inherited_destinations':len(result['unique_inherited_destinations']),
                  'destinations':result['unique_inherited_destinations']},indent=2))
