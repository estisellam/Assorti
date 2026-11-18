"""Small CDP harness for installed Chrome; no browser downloads or real profiles."""
import asyncio
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
import websockets


class Page:
    def __init__(self, websocket):
        self.websocket = websocket
        self.counter = 0
        self.requests = []
        self.responses = []

    async def command(self, method, **params):
        self.counter += 1
        ident = self.counter
        await self.websocket.send(json.dumps({'id':ident,'method':method,'params':params}))
        while True:
            message = json.loads(await self.websocket.recv())
            if message.get('method') == 'Network.requestWillBeSent':
                self.requests.append(urlparse(message['params']['request']['url']).path)
            if message.get('method') == 'Network.responseReceived':
                response = message['params']['response']
                self.responses.append({'path':urlparse(response['url']).path,'status':response['status']})
            if message.get('id') == ident:
                assert 'error' not in message, message.get('error')
                return message.get('result',{})

    async def evaluate(self, expression):
        result = await self.command('Runtime.evaluate', expression=expression, awaitPromise=True, returnByValue=True)
        assert 'exceptionDetails' not in result, 'browser script execution failed: '+str(result.get('exceptionDetails',{}).get('exception',{}).get('description',''))[:180]
        return result.get('result',{}).get('value')

    async def wait(self, expression, timeout=12):
        deadline = time.monotonic()+timeout
        while time.monotonic()<deadline:
            if await self.evaluate(expression):
                return
            await asyncio.sleep(0.05)
        diagnostic = await self.evaluate('({body:document.body.innerText.slice(0,500),path:location.pathname})')
        Path('docs/qa/evidence/beta-e2e/browser-diagnostic.json').write_text(json.dumps(diagnostic))
        raise AssertionError('browser condition timed out: '+expression[:120])

    async def navigate(self, url):
        await self.command('Page.navigate', url=url)


async def journey(base, ui, root, payload):
    port = (root/'chrome'/'DevToolsActivePort').read_text().splitlines()[0]
    targets = httpx.get(f'http://127.0.0.1:{port}/json/list',trust_env=False).json()
    target = next(item for item in targets if item['type']=='page')
    async with websockets.connect(target['webSocketDebuggerUrl'], max_size=4_000_000) as websocket:
        page = Page(websocket)
        await page.command('Page.enable')
        await page.command('Runtime.enable')
        await page.command('Network.enable')
        await page.navigate(ui+'/login')
        await page.wait("!!document.querySelector('#email')")
        await page.evaluate("""(() => {
          const set=(id,value)=>{const input=document.getElementById(id);
            Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,value);
            input.dispatchEvent(new Event('input',{bubbles:true}));};
          set('email',%s);set('password',%s);return true;
        })()""" % (json.dumps(payload['email']),json.dumps(payload['password'])))
        await page.evaluate("document.querySelector('button[type=submit]').click()")
        await page.wait("location.pathname==='/' && document.body.textContent.includes('Synthetic browser')")
        await page.navigate(ui+'/wardrobe/new')
        await page.wait("(() => { const s=document.querySelector('[role=dialog] select');return s && [...s.options].some(o=>o.text==='Tops'); })()")
        await page.evaluate("""(() => {
          const dialog=document.querySelector('[role=dialog]');
          const input=dialog.querySelector('input[aria-invalid]');
          Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(input,'Synthetic browser garment');
          input.dispatchEvent(new Event('input',{bubbles:true}));
          const select=dialog.querySelector('select');select.value=[...select.options].find(o=>o.text==='Tops').value;
          select.dispatchEvent(new Event('change',{bubbles:true}));return true;
        })()""")
        obj = await page.command('Runtime.evaluate', expression="document.querySelector('input[type=file]')",returnByValue=False)
        await page.command('DOM.setFileInputFiles', files=[str(root/'synthetic-browser.jpg')], objectId=obj['result']['objectId'])
        await page.evaluate("document.querySelector('[role=dialog] button[type=submit]').click()")
        await page.wait("location.pathname==='/wardrobe' && document.body.textContent.includes('Synthetic browser garment')")
        await asyncio.sleep(0.3)
        image = await page.evaluate("""(() => { const i=[...document.images].find(i=>i.alt==='Synthetic browser garment');
          return i?{complete:i.complete,naturalWidth:i.naturalWidth}:null; })()""")
        review_control = await page.evaluate("[...document.querySelectorAll('button')].some(b=>/confirm|review/i.test(b.textContent))")
        await page.navigate(ui+'/stylist')
        await page.wait("!!document.querySelector('textarea')")
        await page.wait("document.body.innerText.includes('1'+String.fromCharCode(10)+'Items')")
        before = len([path for path in page.requests if '/conversations' in path])
        await page.evaluate("""(() => { const t=document.querySelector('textarea');
          Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype,'value').set.call(t,'Build a casual outfit');
          t.dispatchEvent(new Event('input',{bubbles:true}));return true; })()""")
        await page.evaluate("document.querySelector('button[aria-label=\"Send message\"]').click()")
        await page.wait("document.body.textContent.includes('I would begin with a restrained')")
        after = len([path for path in page.requests if '/conversations' in path])
        with RedirectServers() as redirects:
            redirect_results = await page.evaluate("""(async () => {
              const header={Authorization:'synthetic-redirect-credential'};
              const same=await (await fetch(%s+'/uploads/same',{headers:header})).json();
              const cross=await (await fetch(%s+'/uploads/cross',{headers:header})).json();
              const external=await (await fetch(%s+'/received')).json();
              return {same_origin_retains_header:same.authorization_present,
                cross_origin_receives_header:cross.authorization_present,
                external_direct_receives_header:external.authorization_present};
            })()""" % (json.dumps(redirects.trusted),json.dumps(redirects.trusted),json.dumps(redirects.other)))
        result = {'runtime':'real headless Chrome + Vite frontend + isolated HTTP backend','browser_fetch_redirects':redirect_results,
                  'ai':'mocked at server boundary', 'native_device':False,
                  'login':'passed','wardrobe_create_and_upload':'passed',
                  'owned_image':image,'review_confirmation_control_found':review_control,
                  'stylist_reply_visible':True,'stylist_backend_conversation_requests':after-before,
                  'http_errors':[row for row in page.responses if row['status']>=400]}
        return result


def run_browser(base, root, payload):
    chrome_binary = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    assert Path(chrome_binary).exists(), 'installed Chrome unavailable'
    port = int((root/'ui-port').read_text())
    env = dict(os.environ,VITE_API_BASE_URL=base+'/api/v1')
    with (root/'vite.log').open('w') as vite_log, (root/'chrome.log').open('w') as chrome_log:
        vite = subprocess.Popen(['node','node_modules/vite/bin/vite.js','--host','127.0.0.1','--port',str(port),'--strictPort'],
            cwd='frontend',env=env,stdout=vite_log,stderr=vite_log)
        chrome = subprocess.Popen([chrome_binary,'--headless=new','--disable-gpu','--no-first-run',
            '--no-default-browser-check','--remote-debugging-port=0','--remote-allow-origins=*',
            '--user-data-dir='+str(root/'chrome'),'about:blank'],stdout=chrome_log,stderr=chrome_log)
        try:
            ui=f'http://127.0.0.1:{port}'
            for _ in range(150):
                if (root/'chrome'/'DevToolsActivePort').exists():
                    try:
                        if httpx.get(ui,trust_env=False,timeout=.2).status_code==200:
                            break
                    except httpx.TransportError:
                        pass
                time.sleep(.05)
            else:
                raise AssertionError('isolated Chrome/Vite readiness timeout')
            return asyncio.run(journey(base,ui,root,payload))
        finally:
            for process in (chrome,vite):
                process.terminate()
                try:process.wait(timeout=5)
                except subprocess.TimeoutExpired:process.kill();process.wait()


class RedirectServers:
    """Two controlled origins; record credential presence only, never values."""
    def __enter__(self):
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        from threading import Thread
        servers = self
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*_):
                pass
            def cors(self):
                self.send_header('Access-Control-Allow-Origin','*')
                self.send_header('Access-Control-Allow-Headers','Authorization')
                self.send_header('Access-Control-Allow-Methods','GET,OPTIONS')
            def do_OPTIONS(self):
                self.send_response(204);self.cors();self.end_headers()
            def do_GET(self):
                if self.path == '/uploads/cross':
                    self.send_response(302);self.cors();self.send_header('Location',servers.other+'/received');self.end_headers();return
                if self.path == '/uploads/same':
                    self.send_response(302);self.cors();self.send_header('Location','/received');self.end_headers();return
                body=json.dumps({'authorization_present':bool(self.headers.get('Authorization'))}).encode()
                self.send_response(200);self.cors();self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        self.servers=[ThreadingHTTPServer(('127.0.0.1',0),Handler) for _ in range(2)]
        self.trusted,self.other=[f'http://127.0.0.1:{server.server_port}' for server in self.servers]
        for server in self.servers:
            Thread(target=server.serve_forever,daemon=True).start()
        return self
    def __exit__(self,*_):
        for server in self.servers:
            server.shutdown();server.server_close()
