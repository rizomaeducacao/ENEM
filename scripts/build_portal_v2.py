"""Build reproducível do portal estático, incluindo dependências de exportação."""
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'dist'
VENDOR = OUT / 'v2' / 'vendor'
if OUT.exists():
    shutil.rmtree(OUT)
shutil.copytree(ROOT / 'site', OUT, ignore=shutil.ignore_patterns('vendor', 'node_modules'))
VENDOR.mkdir(parents=True)
deps = ROOT / 'node_modules'
assets = {
    'docx.mjs': ['docx/dist/index.mjs'],
    'pdf-lib.min.js': ['pdf-lib/dist/pdf-lib.min.js'],
    'fontkit.umd.min.js': ['@pdf-lib/fontkit/dist/fontkit.umd.min.js', '@pdf-lib/fontkit/dist/fontkit.umd.js'],
    'jszip.min.js': ['jszip/dist/jszip.min.js'],
    'sql-wasm.js': ['sql.js/dist/sql-wasm.js'],
    'sql-wasm.wasm': ['sql.js/dist/sql-wasm.wasm'],
    'pdf.min.mjs': ['pdfjs-dist/build/pdf.min.mjs'],
    'pdf.worker.min.mjs': ['pdfjs-dist/build/pdf.worker.min.mjs'],
}
for name, candidates in assets.items():
    source = next((deps / path for path in candidates if (deps / path).is_file()), None)
    if not source:
        raise RuntimeError(f'Dependência ausente: {name}; execute npm install.')
    shutil.copyfile(source, VENDOR / name)
# Lazy neural model runtime. We do not bundle the 135 MB model itself;
# the worker retrieves the exact public, pinned revision only when activated.
neural=VENDOR/'neural';neural.mkdir()
td=deps/'@huggingface'/'transformers'/'dist'
module=next((td/name for name in ('transformers.web.min.js','transformers.web.js') if (td/name).is_file()),None)
if not module:raise RuntimeError('Transformers.js browser runtime ausente')
# Resolve the package's bare ONNX imports for module workers, which do not
# inherit document import maps. Leave only browser-compatible imports.
subprocess.run([str(deps/'.bin'/'esbuild'),str(module),'--bundle',
    '--platform=browser','--format=esm','--minify',
    '--outfile='+str(neural/'transformers.web.min.js')],check=True)
for runtime in (td,deps/'onnxruntime-web'/'dist'):
    if not runtime.is_dir():continue
    for src in runtime.glob('ort-wasm-simd-threaded*'):
        if src.is_file() and src.suffix in ('.wasm','.mjs') and src.stat().st_size < 25*1024*1024:
            shutil.copyfile(src,neural/src.name)
if not list(neural.glob('*.wasm')):raise RuntimeError('Runtime WASM neural ausente')
for dirname in ('cmaps', 'standard_fonts', 'wasm'):
    source = deps / 'pdfjs-dist' / dirname
    if source.is_dir():
        shutil.copytree(source, VENDOR / dirname)
for family, file in [('sans', 'DejaVuSans'), ('serif', 'DejaVuSerif')]:
    for variant, suffix in [('regular', ''), ('bold', '-Bold')]:
        name = file + suffix + '.ttf'
        paths = list(Path('/usr/share/fonts').rglob(name))
        if not paths:
            paths = list(Path('/usr/lib/python3/dist-packages/reportlab/fonts').glob(name))
        if not paths:
            raise RuntimeError('Instale fonts-dejavu-core: ' + name)
        shutil.copyfile(paths[0], VENDOR / f'{family}-{variant}.ttf')
licenses = VENDOR / 'licenses'
licenses.mkdir()
for package in ('docx', 'pdf-lib', '@pdf-lib/fontkit', 'jszip', 'sql.js', 'pdfjs-dist', '@huggingface/transformers','onnxruntime-web'):
    for p in (deps / package).iterdir():
        if p.is_file() and p.name.upper().startswith(('LICENSE', 'COPYING', 'NOTICE')):
            shutil.copyfile(p, licenses / (package.replace('/', '-') + '-' + p.name))
for path in (Path('/usr/share/doc/fonts-dejavu-core/copyright'), Path('/usr/share/doc/fonts-dejavu-core/LICENSE')):
    if path.is_file():
        shutil.copyfile(path, licenses / ('dejavu-' + path.name))
(OUT / '.nojekyll').touch()
if not (OUT / 'index.html').exists():
    (OUT / 'index.html').write_text('<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0;url=v2/"><a href="v2/">Banco ENEM</a>', encoding='utf-8')
print('Portal estático compilado:', OUT)
