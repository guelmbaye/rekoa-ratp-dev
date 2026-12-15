"""Boundary for a single trusted local nginx proxy; host isolation required."""
from ipaddress import ip_address
from starlette.responses import JSONResponse

class ProxyBoundary:
    def __init__(self, app, host, port):
        self.app=app;self.host=host.encode('ascii');self.admin_host=f'127.0.0.1:{port}'.encode('ascii')
    async def __call__(self,scope,receive,send):
        if scope['type']=='lifespan':return await self.app(scope,receive,send)
        if scope['type']!='http':
            if scope['type']=='websocket':await send({'type':'websocket.close','code':1008})
            return
        async def deny(status):
            await JSONResponse({'code':'PROXY_BOUNDARY_DENIED'},status_code=status,headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})(scope,receive,send)
        if (scope.get('client') or ('',0))[0]!='127.0.0.1':return await deny(403)
        headers=scope['headers']
        def values(key):return [v for k,v in headers if k.lower()==key]
        host=values(b'host');path=scope['path'];admin=path=='/admin' or path.startswith('/admin/')
        forwarded={b'forwarded',b'x-forwarded-for',b'x-forwarded-host',b'x-forwarded-proto',b'x-forwarded-port',b'x-real-ip'}
        if admin:
            if host!=[self.admin_host] or any(k.lower() in forwarded for k,_ in headers):return await deny(404)
            return await self.app(scope,receive,send)
        if host!=[self.host] or values(b'x-forwarded-proto')!=[b'https'] or len(values(b'x-real-ip'))!=1 or values(b'authorization'):return await deny(403)
        try:
            peer=ip_address(values(b'x-real-ip')[0].decode('ascii'))
            if peer.is_unspecified or peer.is_multicast or peer.is_loopback:return await deny(403)
        except (ValueError,UnicodeError):return await deny(403)
        child={**scope,'client':(str(peer),0),'scheme':'https','headers':[(k,v) for k,v in headers if k.lower() not in forwarded]}
        return await self.app(child,receive,send)
