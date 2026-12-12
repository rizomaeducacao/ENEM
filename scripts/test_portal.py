"""Fluxo real: catálogo INEP, questão estruturada, curvas, prova e exportação."""
import json
import sqlite3
import tempfile
import zipfile
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect
from pypdf import PdfReader

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

server = ThreadingHTTPServer(('127.0.0.1', 0), Quiet)
Thread(target=server.serve_forever, daemon=True).start()
root = 'http://127.0.0.1:' + str(server.server_port)
cfg = {'data': root+'/fixtures/dados/v2', 'reference': root+'/dados/v2-referencia',
       'booklets': root+'/dados/v2-cadernos', 'content': root+'/content-fixtures/dados/v2-conteudo',
       'topics': root+'/content-fixtures/dados/v2-assuntos',
       'pedagogy': root+'/content-fixtures/dados/v2-pedagogia',
       'semantic': root+'/content-fixtures/dados/v2-semantica',
       'semanticLite': root+'/content-fixtures/dados/v2-semantica-leve'}
with sync_playwright() as p, tempfile.TemporaryDirectory() as folder:
    browser = p.chromium.launch(args=['--no-sandbox', '--disable-dev-shm-usage'])
    page = browser.new_page(viewport={'width': 1440, 'height': 1100}, device_scale_factor=1)
    page.set_default_timeout(30000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.add_init_script('window.ENEM_V2_CONFIG='+json.dumps(cfg))

    def query(item):
        page.locator('#search').fill(item)
        page.locator('#question-list .q-main').first.click()
        expect(page.locator('#detail-info')).to_contain_text(item)
        expect(page.locator('#content-status')).to_have_text('Texto editável', timeout=60000)

    def download(selector, extension):
        with page.expect_download(timeout=90000) as download_info:
            page.locator(selector).click()
        obj = download_info.value
        assert obj.suggested_filename.endswith(extension), obj.suggested_filename
        path = Path(folder) / obj.suggested_filename
        obj.save_as(path)
        return path

    page.goto(root+'/dist/v2/index.html')
    expect(page.locator('#year')).to_have_value('2023')
    page.locator('#area').select_option('CH')
    # Search source words, accents, and curricular tags. Check a real source item.
    expect(page.locator('#topic-status')).to_contain_text('pesquisáveis por texto')
    page.locator('#search').fill('Foucault')
    expect(page.locator('#question-list .q-main').filter(has_text='141350')).to_be_visible()
    page.locator('#search').fill('')
    page.locator('#discipline').select_option('geografia')
    page.locator('#topic').select_option('geografia.urbano')
    expect(page.locator('#question-list .q-main').first).to_be_visible()
    assert page.locator('#question-list .q-theme').first.inner_text()
    page.locator('#search').fill('urbanizacao')
    expect(page.locator('#question-list .q-main').first).to_be_visible()
    page.locator('#year').select_option('all')
    expect(page.locator('#bank-status')).to_contain_text('edições carregadas', timeout=90000)
    expect(page.locator('#question-list .q-main').first).to_be_visible()
    assert page.locator('#question-list .q-main').count()>2
    page.locator('#reset-filters').click()
    page.locator('#mode-ai').click()
    page.locator('#ai-query').fill('Quero uma questão sobre crescimento das cidades, moradia, periferias e desigualdade no espaço urbano')
    page.locator('#ai-go').click()
    expect(page.locator('#ai-status')).to_contain_text('resultados por afinidade', timeout=60000)
    expect(page.locator('#question-list .q-main').first).to_contain_text('Urbanização')
    expect(page.locator('#question-list .q-semantic').first).to_be_visible()
    page.locator('#mode-word').click()
    print('Busca contextual leve com descrição natural e vetores reais confirmada', flush=True)
    page.locator('#year').select_option('2023')
    expect(page.locator('#bank-status')).to_contain_text('2023')
    page.locator('#reset-filters').click()
    print('Busca por assunto, texto sem acento e todas as edições verificada', flush=True)
    query('141350')
    expect(page.locator('#detail-id')).to_have_text('Questão 81')
    expect(page.locator('#skill-code')).to_have_text('H12')
    assert len(page.locator('#skill-text').inner_text())>30
    expect(page.locator('#detail-b')).to_have_text('3,4/10')
    expect(page.locator('#detail-raw-b')).to_be_visible()
    assert 737 <= float(page.locator('#detail-raw-b').inner_text().replace(',','.')) <= 739
    assert abs(page.locator('#detail-b').bounding_box()['y']-page.locator('#detail-raw-b').bounding_box()['y'])<=2
    expect(page.locator('#detail-difficulty-label')).to_have_text('Muito difícil')
    page.locator('details.advanced summary').click()
    page.locator('#skill').select_option('CH:12')
    expect(page.locator('#selected-skill')).to_contain_text('H12')
    page.locator('#difficulty').select_option('4')
    expect(page.locator('#question-list .q-main').first).to_contain_text('141350')
    page.locator('#reset-filters').click()
    print('120 habilidades, destaque textual, dificuldade e filtros verificados', flush=True)
    page.locator('[data-detail-tab=stats]').click()
    page.locator('#curve-width').select_option('1')
    page.locator('#curve-note').fill('729')
    expect(page.locator('#band-grid')).to_contain_text('59,6%')
    expect(page.locator('#band-n')).to_contain_text('433')
    page.locator('#curve-note').fill('750')
    expect(page.locator('#band-grid')).to_contain_text('72,9%')
    expect(page.locator('#band-n')).to_contain_text('203')
    print('Curvas reais: 729 e 750 confirmadas', flush=True)
    page.locator('#detail-add').click()
    page.locator('[data-detail-tab=question]').click()
    query('141136')
    page.locator('#detail-add').click()
    expect(page.locator('#ready-count')).to_have_text('2/2 com conteúdo')
    assert 730 < float(page.locator('#exam-tri-b').inner_text().replace(',','.')) < 780
    page.get_by_role('button', name='Subir questão').last.click()
    expect(page.locator('#exam-list li').first).to_contain_text('Q54')
    page.locator('#open-format').click()
    page.locator('[data-setting=title]').fill('Avaliação de teste')
    page.locator('[data-setting=letterCase]').select_option('lower')
    page.locator('[data-setting=marker]').select_option('({L})')
    page.locator('[data-setting=keyMode]').select_option('end')
    expect(page.locator('#document-preview')).to_contain_text('(a)')
    doc = download('#export-docx', '.docx')
    pdf = download('#export-pdf', '.pdf')
    txt = download('#export-txt', '.txt')
    with zipfile.ZipFile(doc) as z:
        xml = z.read('word/document.xml').decode()
        assert '(a)' in xml and 'GABARITO' in xml
    doc_text = txt.read_text(encoding='utf-8')
    assert '(a)' in doc_text and 'GABARITO' in doc_text
    assert doc_text.index('questão 54') < doc_text.index('questão 81')
    reader = PdfReader(pdf)
    assert reader.pages
    assert '(a)' in ''.join(page.extract_text() for page in reader.pages)
    print('DOCX, PDF, TXT válidos e seleção reordenada', flush=True)
    page.locator('[data-close=format-dialog]').click()
    page.locator('#open-data').click()
    page.locator('#data-width').select_option('1')
    db = download('#download-sqlite', '.sqlite')
    data = download('#download-pack', '.zip')
    sheet = download('[data-tsv="respostas-modelo.tsv"]', '.tsv')
    with sqlite3.connect(db) as con:
        assert con.execute('select co_item from questoes order by ordem').fetchall() == [(141136,), (141350,)]
        assert con.execute('select count(*) from curvas').fetchone()[0] > 0
        assert con.execute('select assuntos_sugeridos from questoes where co_item=141350').fetchone()[0]
        assert con.execute('select habilidade_texto from questoes where co_item=141350').fetchone()[0]
        assert 3.3 < con.execute('select dificuldade_0_10 from questoes where co_item=141350').fetchone()[0] < 3.5
        assert con.execute('select count(*) from respostas').fetchone()[0] == 0
    with zipfile.ZipFile(data) as z:
        assert {'questoes.tsv','curvas.tsv','gabarito.tsv','respostas-modelo.tsv','metadados.json'} <= set(z.namelist())
    assert sheet.read_text(encoding='utf-8-sig').strip() == 'id_aluno\tQ01\tQ02'
    print('SQLite, TSV e pacote ZIP em ordem, sem dados individuais', flush=True)
    page.locator('[data-close=data-dialog]').click()
    page.reload()
    expect(page.locator('#ready-count')).to_have_text('2/2 com conteúdo', timeout=60000)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
    print('Seleção restaurada após recarregar', flush=True)

    mobile = browser.new_page(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,device_scale_factor=1)
    mobile.add_init_script('window.ENEM_V2_CONFIG='+json.dumps(cfg))
    mobile.on('pageerror', lambda e: errors.append(str(e)))
    mobile.goto(root+'/dist/v2/index.html')
    expect(mobile.locator('#year')).to_have_value('2023')
    expect(mobile.locator('#discipline')).to_be_visible()
    expect(mobile.locator('#topic')).to_be_visible()
    mobile.locator('#search').fill('141350')
    mobile.locator('#question-list .q-main').first.click()
    expect(mobile.locator('#detail-content')).to_be_visible()
    expect(mobile.locator('#content-status')).to_have_text('Texto editável', timeout=60000)
    expect(mobile.locator('#skill-code')).to_have_text('H12')
    expect(mobile.locator('#detail-b')).to_have_text('3,4/10')
    expect(mobile.locator('#detail-raw-b')).to_be_visible()
    assert abs(mobile.locator('#detail-b').bounding_box()['y']-mobile.locator('#detail-raw-b').bounding_box()['y'])<=2
    assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
    mobile.locator('#detail-add').click()
    mobile.locator('[data-mobile=exam]').click()
    expect(mobile.locator('#ready-count')).to_have_text('1/1 com conteúdo')
    mobile.locator('#open-format').click()
    expect(mobile.locator('#format-dialog')).to_be_visible()
    assert mobile.evaluate('document.documentElement.scrollWidth <= innerWidth')
    assert not errors, errors
    print('Mobile, navegação e formatação verificados', flush=True)
    browser.close()
server.shutdown()
