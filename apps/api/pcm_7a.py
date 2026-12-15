"""G7a presentation-only adapter. All non-static routes and middleware are inherited."""
from pathlib import Path
from fastapi.responses import FileResponse
from apps.api.pcm_6b2f import create_pcm_app as candidate
STATIC=Path(__file__).resolve().parents[1]/'pcm_7a'

def create_pcm_app(service,history=None):
    app=candidate(service,history)
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    return app
