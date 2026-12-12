"""Smoke test actual E5 query inside browser, using the pinned model and public vectors."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect
import json

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
Thread(target=server.serve_forever,daemon=True).start()
root='http://127.0.0.1:'+str(server.server_port)
cfg={'data':root+'/fixtures/dados/v2','reference':root+'/dados/v2-referencia','booklets':root+'/dados/v2-cadernos',
     'content':root+'/content-fixtures/dados/v2-conteudo','topics':root+'/content-fixtures/dados/v2-assuntos',
     'pedagogy':root+'/content-fixtures/dados/v2-pedagogia','semantic':root+'/content-fixtures/dados/v2-semantica','semanticLite':root+'/content-fixtures/dados/v2-semantica-leve'}
with sync_playwright() as p:
    b=p.chromium.launch(args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1440,'height':1000})
    page.add_init_script('window.ENEM_V2_CONFIG='+json.dumps(cfg))
    page.on('pageerror',lambda e:print('PAGE ERROR:',str(e)[:400],flush=True))
    page.on('console',lambda m:print('CONSOLE',m.text[:300],flush=True) if m.type=='error' else None)
    page.goto(root+'/dist/v2/index.html')
    expect(page.locator('#year')).to_have_value('2023')
    page.locator('#mode-ai').click()
    page.locator('#ai-engine').select_option('neural')
    page.locator('#ai-query').fill('uma questão de geografia que trata do crescimento de cidades, periferias e falta de moradia')
    page.locator('#ai-go').click()
    try:
        page.wait_for_function("/resultados por afinidade|Busca não concluída/.test(document.getElementById('ai-status').textContent)",timeout=360000)
        expect(page.locator('#ai-status')).to_contain_text('resultados por afinidade')
    except Exception:
        print('AI STATUS:',page.locator('#ai-status').inner_text(),flush=True)
        raise
    expect(page.locator('.q-semantic').first).to_be_visible()
    print('Modelo E5 neural executado no navegador; vetores comparados.',flush=True)
    b.close()
server.shutdown()
