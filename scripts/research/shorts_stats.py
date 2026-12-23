import json,re,sys,urllib.request
UA={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/131 Safari/537.36','Accept-Language':'en-US,en;q=0.9','Cookie':'CONSENT=YES+1; SOCS=CAI'}
def get(u,data=None):
    r=urllib.request.Request(u,data=data,headers={**UA,**({'Content-Type':'application/json'} if data else {})})
    return urllib.request.urlopen(r,timeout=30).read().decode()
def walk(o,key):
    if isinstance(o,dict):
        for k,v in o.items():
            if k==key: yield v
            yield from walk(v,key)
    elif isinstance(o,list):
        for v in o: yield from walk(v,key)
MULT={'':1,'k':1e3,'thousand':1e3,'m':1e6,'million':1e6,'b':1e9,'billion':1e9}
def num(t):
    m=re.search(r'([\d.,]+)\s*(thousand|million|billion|K|M|B)?\b',t or '',re.I)
    if not m: return 0
    return int(float(m.group(1).replace(',',''))*MULT[(m.group(2) or '').lower()])
def lockups(d):
    out=[]
    for l in walk(d,'shortsLockupViewModel'):
        om=l.get('overlayMetadata',{})
        vid=next(walk(l,'videoId'),None)
        acc=l.get('accessibilityText','')
        m=re.search(r', ([\d.,]+(?: (?:thousand|million|billion))?) views? - play Short$',acc)
        out.append({'id':vid,'title':acc[:m.start()] if m else acc,'views':num(m.group(1)) if m else 0})
    return out
def run(cid):
    html=get(f'https://www.youtube.com/channel/{cid}/shorts')
    d=json.loads(re.search(r'var ytInitialData = (\{.*?\});</script>',html).group(1))
    key=re.search(r'"INNERTUBE_API_KEY":"([^"]+)"',html).group(1)
    ver=re.search(r'"INNERTUBE_CLIENT_VERSION":"([^"]+)"',html).group(1)
    hdr=json.dumps(next(walk(d,'pageHeaderViewModel'),{}))
    subs=re.search(r'"accessibilityLabel": "([\d.,]+(?: thousand| million)?) subscribers?',hdr)
    nvid=re.search(r'subscribers?, ([\d.,]+[KM]?) videos',hdr)
    name=next(walk(d,'pageTitle'),None) or ''
    handle=re.search(r'"content": "(@[^"]+)"',hdr)
    latest=lockups(d)
    pop=[]
    tok=None
    for chip in walk(d,'chipViewModel'):
        if chip.get('text')=='Popular':
            tok=next(walk(chip,'token'),None)
    if tok:
        body=json.dumps({'context':{'client':{'clientName':'WEB','clientVersion':ver,'hl':'en','gl':'US'}},'continuation':tok}).encode()
        pop=lockups(json.loads(get(f'https://www.youtube.com/youtubei/v1/browse?key={key}&prettyPrint=false',body)))
    return {'cid':cid,'name':name,'handle':handle.group(1) if handle else None,'subs':num(subs.group(1)) if subs else None,'videos':nvid.group(1) if nvid else None,'latest':latest,'popular':pop}
if __name__=='__main__':
    cid,out=sys.argv[1],sys.argv[2]
    try: json.dump(run(cid),open(out,'w'))
    except Exception as e: print(cid,'ERR',e,file=sys.stderr)
