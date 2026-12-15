"""Presentation-only adapters for the two existing, separate demo workspaces."""
from pathlib import Path
from fastapi.responses import FileResponse
from apps.api.pcm_7a import create_pcm_app as pcm_base
from apps.api.pcm_5e4 import create_pcm_app as ai_base
ROOT=Path(__file__).resolve().parents[2]
STATIC={'pcm':ROOT/'apps/pcm_8a_pcm','ai':ROOT/'apps/pcm_8a_ai'}
BRAND=ROOT/'assets/brand'
def decorate(app,mode):
    static=STATIC[mode]
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return FileResponse(static/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(static/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(static/'pcm.css',media_type='text/css')
    # Fixed filenames, no arbitrary filesystem paths and no new write endpoints.
    @app.get('/brand/logo-dark.svg',include_in_schema=False)
    def logo():return FileResponse(BRAND/'logo-dark.svg',media_type='image/svg+xml')
    @app.get('/brand/icon-light.svg',include_in_schema=False)
    def favicon():return FileResponse(BRAND/'icon-light.svg',media_type='image/svg+xml')
    return app

def create_pcm_app(service,history=None):return decorate(pcm_base(service,history),'pcm')
def create_ai_app(service,embedder=None,llm=None):return decorate(ai_base(service,embedder,llm),'ai')
