"""Connexion exigée par défaut sur toutes les adresses."""

from django.contrib.auth.middleware import LoginRequiredMiddleware
from django.http import JsonResponse


class ConnexionObligatoire(LoginRequiredMiddleware):
    """Django redirige le visiteur vers la connexion ; un programme qui appelle /api/ attend plutôt un 401."""

    def handle_no_permission(self, request, view_func):
        if request.path.startswith("/api/"):
            return JsonResponse({"erreur": "Connexion requise."}, status=401)
        return super().handle_no_permission(request, view_func)
