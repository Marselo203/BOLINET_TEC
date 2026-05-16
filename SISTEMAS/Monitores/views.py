from django.http import JsonResponse
from django.utils import timezone
from Monitores.models import StreamStatus

def health_all(request):
    qs = StreamStatus.objects.all().order_by("name")
    streams = {}
    all_healthy = True

    for s in qs:
        streams[s.name] = {
            "status": "healthy" if s.is_healthy else "down",
            "message": s.last_message,
            "last_check": s.last_check.isoformat() if s.last_check else None,
            "consecutive_failures": s.consecutive_failures,
        }
        if s.is_healthy is not True:
            all_healthy = False

    return JsonResponse({
        "overall": "healthy" if all_healthy else "degraded",
        "streams": streams,
        "timestamp": timezone.now().isoformat()
    }, status=200 if all_healthy else 503)

def health_one(request, stream_name):
    try:
        s = StreamStatus.objects.get(name=stream_name)
    except StreamStatus.DoesNotExist:
        return JsonResponse({"error": "Stream not found"}, status=404)

    ok = (s.is_healthy is True)
    return JsonResponse({
        "stream": s.name,
        "status": "healthy" if ok else "down",
        "message": s.last_message,
        "last_check": s.last_check.isoformat() if s.last_check else None,
        "timestamp": timezone.now().isoformat()
    }, status=200 if ok else 503)

def status(request):
    qs = StreamStatus.objects.all()
    return JsonResponse({
        "count": qs.count(),
        "items": [
            {
                "name": s.name,
                "rtmp_url": s.rtmp_url,
                "is_healthy": s.is_healthy,
                "last_check": s.last_check.isoformat() if s.last_check else None,
                "last_notification": s.last_notification.isoformat() if s.last_notification else None,
                "total_checks": s.total_checks,
                "successful_checks": s.successful_checks,
                "consecutive_failures": s.consecutive_failures,
            } for s in qs
        ]
    })
