from django.http import JsonResponse


def not_found(request, exception=None):
    return JsonResponse({"error": "Resource not found", "code": 404}, status=404)


def server_error(request):
    return JsonResponse({"error": "Internal server error", "code": 500}, status=500)