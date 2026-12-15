"""Focus presentation adapter: preserve every unified API and server handler."""
from fastapi.responses import FileResponse, HTMLResponse
from apps.api.pcm_8a2 import create_pcm_app as base, ROOT
from packages.extraction.local_llm import LocalLLM
STATIC=ROOT/'apps/pcm_8c'

def create_pcm_app(service,history=None,embedder=None,llm=None):
    app=base(service,history,embedder,llm)
    app.version='0.8.6';app.title='REKOA — Diagnostic intégré'
    mode='off' if llm is None else 'local' if type(llm) is LocalLLM else 'fixture'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return HTMLResponse((STATIC/'index.html').read_text(encoding='utf-8').replace('data-ai="off"',f'data-ai="{mode}"'))
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    return app
