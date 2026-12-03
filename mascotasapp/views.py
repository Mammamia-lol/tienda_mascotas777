from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .decorators import sesion_requerida
from .forms import MascotaForm
from .models import Mascota, SesionUsuario
from .serializers import MascotaSerializer


def _obtener_ip(request):
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def inicio(request):
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        password = request.POST.get("password", "")

        if not username or not password:
            messages.error(request, "Debes ingresar usuario y contraseña.")
            return render(request, "mascotasapp/login.html")

        user = authenticate(request, username=username, password=password)
        if user is None:
            messages.error(request, "Credenciales inválidas. Inténtalo nuevamente.")
            return render(request, "mascotasapp/login.html")

        if not user.is_active:
            messages.error(request, "La cuenta de usuario está inactiva.")
            return render(request, "mascotasapp/login.html")

        login(request, user)
        request.session.set_expiry(60 * 60 * 24 * 7)  # 7 días de persistencia

        refresh = RefreshToken.for_user(user)
        access = refresh.access_token

        expira_en = timezone.now() + timedelta(days=7)
        sesion_db = SesionUsuario.objects.create(
            usuario=user,
            session_key=request.session.session_key,
            refresh_jti=str(refresh["jti"]),
            access_jti=str(access["jti"]),
            user_agent=request.META.get("HTTP_USER_AGENT", "")[:255],
            ip_address=_obtener_ip(request),
            activa=True,
            revocada=False,
            expira_en=expira_en,
        )

        request.session["sesion_usuario_id"] = sesion_db.id
        request.session["jwt_access"] = str(access)
        request.session["jwt_refresh"] = str(refresh)

        return redirect("listar_mascotas")

    return render(request, "mascotasapp/login.html")


@sesion_requerida
def cerrar_sesion(request):
    sesion_id = request.session.get("sesion_usuario_id")
    refresh_token_str = request.session.get("jwt_refresh")

    if sesion_id:
        SesionUsuario.objects.filter(id=sesion_id, usuario=request.user).update(
            activa=False,
            revocada=True,
        )

    if refresh_token_str:
        try:
            token = RefreshToken(refresh_token_str)
            token.blacklist()
        except TokenError:
            pass

    logout(request)
    request.session.flush()
    messages.success(request, "Sesión cerrada y revocada correctamente.")
    return redirect("inicio")


@sesion_requerida
def listar_mascotas(request):
    mascotas = Mascota.objects.all()
    return render(request, "mascotasapp/inicio.html", {"mascotas": mascotas})


@sesion_requerida
def crear_mascota(request):
    if request.method == "POST":
        form = MascotaForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Mascota registrada correctamente.")
            return redirect("listar_mascotas")
        messages.error(request, "Revisa los datos ingresados en el formulario.")
    else:
        form = MascotaForm()
    return render(request, "mascotasapp/crear.html", {"form": form})


@sesion_requerida
def editar_mascota(request, id):
    mascota = get_object_or_404(Mascota, id=id)
    if request.method == "POST":
        form = MascotaForm(request.POST, instance=mascota)
        if form.is_valid():
            form.save()
            messages.success(request, "Mascota actualizada correctamente.")
            return redirect("listar_mascotas")
        messages.error(request, "Revisa los datos ingresados en el formulario.")
    else:
        form = MascotaForm(instance=mascota)
    return render(request, "mascotasapp/editar.html", {"form": form})


@sesion_requerida
def eliminar_mascota(request, id):
    mascota = get_object_or_404(Mascota, id=id)
    if request.method == "POST":
        mascota.delete()
        messages.success(request, "Mascota eliminada correctamente.")
        return redirect("listar_mascotas")
    return render(request, "mascotasapp/eliminar.html", {"mascota": mascota})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated])
def api_mascotas(request):
    if request.method == "GET":
        mascotas = Mascota.objects.all()
        serializer = MascotaSerializer(mascotas, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)

    if request.method == "POST":
        serializer = MascotaSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([IsAuthenticated])
def api_mascota_detalle(request, id):
    try:
        mascota = Mascota.objects.get(id=id)
    except Mascota.DoesNotExist:
        return Response({"detail": "Mascota no encontrada."}, status=status.HTTP_404_NOT_FOUND)

    if request.method == "GET":
        serializer = MascotaSerializer(mascota)
        return Response(serializer.data, status=status.HTTP_200_OK)

    if request.method == "PUT":
        serializer = MascotaSerializer(mascota, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    if request.method == "DELETE":
        mascota.delete()
        return Response({"detail": "Mascota eliminada correctamente."}, status=status.HTTP_204_NO_CONTENT)