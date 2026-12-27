"""Inscription. La connexion et la déconnexion sont les vues de Django (voir urls.py)."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render

from comptes.forms import InscriptionForm


@login_not_required
def inscription(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)
    form = InscriptionForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        messages.success(request, "Votre compte est créé. Bienvenue !")
        return redirect(settings.LOGIN_REDIRECT_URL)
    return render(request, "comptes/inscription.html", {"form": form})
