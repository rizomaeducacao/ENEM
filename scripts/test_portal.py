"""Teste de navegação no portal com o dataset oficial de 2023."""
import json
import os
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass

server=ThreadingHTTPServer(('127.0.0.1',0),Quiet)
Thread(target=server.serve_forever,daemon=True).start()
root='http://127.0.0.1:'+str(server.server_port)
cfg={'data':root+'/fixtures/dados/v2','reference':root+'/dados/v2-referencia','booklets':root+'/dados/v2-cadernos'}
with sync_playwright() as p:
    browser=p.chromium.launch(args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page(viewport={'width':1440,'height':1240},device_scale_factor=1)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script('window.ENEM_V2_CONFIG='+json.dumps(cfg))
    page.goto(root+'/site/v2/index.html')
    page.wait_for_selector('#detail:not([hidden])')
    page.select_option('#ano','2023')
    page.wait_for_function("document.getElementById('question-label').textContent.includes('2023')")
    page.select_option('#area','CH')
    page.select_option('#item','141350')
    page.wait_for_function("document.getElementById('qid').textContent.includes('141350')")
    page.select_option('#faixa','1');page.fill('#nota','729')
    assert '59,6%' in page.locator('#band').inner_text()
    assert '433' in page.locator('#band-n').inner_text()
    page.fill('#nota','750')
    assert '72,9%' in page.locator('#band').inner_text()
    page.wait_for_function("document.getElementById('source-link').textContent.includes('Abrir questão')")
    print('Faixas 729/750, referência PDF e contagens verificadas')
    page.select_option('#ano','2025');page.wait_for_function("document.getElementById('question-label').textContent.includes('2025')")
    if not page.locator('#status').inner_text().startswith('BASE INTEGRAL VALIDADA'):
        assert 'REFERÊNCIA' in page.locator('#status').inner_text()
        assert '—' in page.locator('#band').inner_text()
    mobile=browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True)
    mobile.add_init_script('window.ENEM_V2_CONFIG='+json.dumps(cfg))
    mobile.goto(root+'/site/v2/index.html')
    mobile.wait_for_selector('#detail:not([hidden])')
    assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    print('Navegação, fontes e viewport mobile OK')
    browser.close()
server.shutdown()
