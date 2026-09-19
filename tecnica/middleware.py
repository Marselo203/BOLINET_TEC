import logging

logger = logging.getLogger('tecnica.audit')

class TecnicaAuditMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/tecnica/') and request.method in ['POST', 'PUT', 'DELETE', 'GET']:
            user = request.user.username if request.user.is_authenticated else 'Anonymous'
            payload = dict(request.POST) if request.method in ['POST', 'PUT'] else dict(request.GET)
            if 'password' in payload:
                payload['password'] = '***'
            if 'csrfmiddlewaretoken' in payload:
                payload['csrfmiddlewaretoken'] = '***'
            logger.info(f"AUDIT - User: {user} | Method: {request.method} | Path: {request.path} | Payload: {payload}")
            
        response = self.get_response(request)
        return response
