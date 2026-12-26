import json,http.server,urllib.parse as u
S={}
PAGE='''<!doctype html><meta charset=utf8><title>probe</title><style>body{font:16px sans-serif;margin:40px}textarea,[contenteditable]{width:600px;height:200px;border:1px solid #888;padding:8px;display:block}</style>
<h1>Chat page</h1><p>Text outside the box must never be taken.</p><div id=h></div><script>
const c=new URLSearchParams(location.search).get('c');const P="Hello there, could you please help me with this?\\n\\nI would really like you to write a short summary of the report please.\\nThank you so much in advance!";
const LONG=Array.from({length:200},(_,i)=>"Line "+i+": the server handled request "+i*7+" in "+i%13+" ms and all was well.").join("\\n")+"\\nTHE-END";let e;const h=document.getElementById('h');
if(c.startsWith('ta')||c.startsWith('long')||c.startsWith('empty')){e=document.createElement('textarea');e.placeholder='Message AI';e.value=c.startsWith('long')?LONG:c.startsWith('empty')?'':P}
else if(c=='pw'){e=document.createElement('input');e.type='password';e.value='secret words here'}
else if(c.startsWith('ph')){e=document.createElement('div');e.contentEditable=true;e.setAttribute('role','textbox');e.setAttribute('aria-multiline','true');e.innerHTML='<p data-placeholder="How can I help you today?" class=ph><br></p>';const st=document.createElement('style');st.textContent='.ph::before{content:attr(data-placeholder);float:left;height:0;color:#999;pointer-events:none}';document.head.append(st)}
else{e=document.createElement('div');e.contentEditable=true;if(c.includes('role')){e.setAttribute('role','textbox');e.setAttribute('aria-multiline','true')}e.innerHTML=(c.startsWith('celong')?LONG:P).split('\\n').map(x=>'<p>'+(x||'<br>')+'</p>').join('')}
h.append(e);
function go(){e.focus();if(e.setSelectionRange){if(c=='tasel')e.setSelectionRange(0,48);else e.setSelectionRange(5,5)}
else{const r=document.createRange(),p=c.startsWith('ph')?e.firstChild:e.firstChild.firstChild,o=c.startsWith('ph')?0:5;r.setStart(p,c.includes('sel')?0:o);r.setEnd(p,c.includes('sel')?48:o);const s=getSelection();s.removeAllRanges();s.addRange(r)}}
go();setTimeout(go,1500);
setInterval(()=>{const s=getSelection();fetch('/state',{method:'POST',body:JSON.stringify({c,full:(e.value??e.innerText).length,end:(e.value??e.innerText).trim().slice(-12),text:(e.value??e.innerText).slice(0,160),html:e.innerHTML.slice(0,400),sel:e.selectionStart!=null?[e.selectionStart,e.selectionEnd]:[s.anchorOffset,s.focusOffset,String(s).length],active:document.activeElement===e})})},200)
</script>'''
class H(http.server.BaseHTTPRequestHandler):
    def log_message(*a):pass
    def out(s,b,t='application/json'):
        s.send_response(200);s.send_header('Content-Type',t);s.send_header('Content-Length',str(len(b)));s.end_headers();s.wfile.write(b)
    def do_GET(s):
        if s.path.startswith('/state'): return s.out(json.dumps(S.get(s.path.split('=')[-1]),ensure_ascii=False).encode())
        s.out(PAGE.encode(),'text/html')
    def do_POST(s):
        b=s.rfile.read(int(s.headers['Content-Length'] or 0))
        if s.path=='/state': d=json.loads(b);S[d['c']]=d;return s.out(b'{}')
        if s.path=='/compress':
            t=json.loads(b)['text'];S['got']=t
            if len(t)<45: return s.out(json.dumps({'compressed':t,'tokens':{'gpt-4o':{'before':9,'after':9}}}).encode())
            seg=[]
            for i,w in enumerate(t.split(' ')):
                seg.append({'kind':'removed' if i%3==2 else 'kept','text':w+' '})
            seg[-1]['text']=seg[-1]['text'][:-1]
            return s.out(json.dumps({'segments':seg,'lost':[1,2],'compressed':f'SHORT {len(t)} chars, ends {t.strip()[-7:]}.\n\nSecond paragraph.','tokens':{'gpt-4o':{'before':len(t)//4,'after':7}},'run_id':'x'}).encode())
        s.out(b'{}')
http.server.ThreadingHTTPServer(('127.0.0.1',8765),H).serve_forever()
