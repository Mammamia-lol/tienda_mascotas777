from functools import wraps
from django.shortcuts import redirect
from django.utils import timezone
from .models import SesionUsuario


def sesion_requerida(view_func):
    @wraps(view_func)
    def _wrapped_view(request, *args, **kwargs):
        sesion_id = request.session.get("sesion_usuario_id")
        if not request.user.is_authenticated or not sesion_id:
            return redirect("inicio")
        try:
            sesion = SesionUsuario.objects.get(id=sesion_id, usuario=request.user)
        except SesionUsuario.DoesNotExist:
            request.session.flush()
            return redirect("inicio")
        if not sesion.esta_vigente or timezone.now() >= sesion.expira_en:
            sesion.revocar()
            request.session.flush()
            return redirect("inicio")
        request.sesion_activa = sesion
        return view_func(request, *args, **kwargs)
    return _wrapped_view
