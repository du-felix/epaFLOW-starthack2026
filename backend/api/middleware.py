import traceback


class ErrorLogMiddleware:
    """Auto-log unhandled backend exceptions to ErrorLog."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        try:
            from .models import ErrorLog
            ErrorLog.objects.create(
                source='backend',
                level='error',
                message=str(exception),
                detail={'traceback': traceback.format_exc()[:3000], 'type': type(exception).__name__},
                path=request.path,
            )
        except Exception:
            pass  # never raise from logging
        return None
