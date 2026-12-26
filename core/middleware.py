import logging, uuid
logger = logging.getLogger("request")


class RequestIdMiddleware:
    """Beri setiap permintaan ID pendek agar error di layar bisa dilacak di log."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.request_id = uuid.uuid4().hex[:8]
        response = self.get_response(request)
        response["X-Request-ID"] = request.request_id
        logger.info("%s %s %s user=%s rid=%s", request.method, request.path,
                    response.status_code, request.user, request.request_id)
        return response
