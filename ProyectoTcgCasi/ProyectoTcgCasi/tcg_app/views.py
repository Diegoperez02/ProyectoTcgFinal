import re
import cv2
import numpy as np
import difflib
import random
import json
import requests
from PIL import Image
import os
import ssl
from django.db import models 
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.files.base import ContentFile
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from decimal import Decimal, ROUND_DOWN
from django.db.models import Q, Sum, F
from datetime import timedelta
from django.utils import timezone


from .models import Usuario, CartaUsuario, Friendship, Conversation, LocationAuditLog, Message

# 🔥 
import easyocr

reader = easyocr.Reader(['es'], gpu=False) 

# ==========================================
# PERFIL DEL USUARIO AUTENTICADO
# ==========================================
@login_required(login_url='tcg_app:login')
def profile_view(request):
    try:
        perfil = Usuario.objects.get(usuario=request.user)
    except Usuario.DoesNotExist:
        perfil = Usuario.objects.create(
            usuario=request.user,
            rut=getattr(request.user, 'username', 'No disponible'),
            fecha_nacimiento=None,
            verificado=False
        )
    
    if request.method == 'POST':
        if request.FILES.get('foto_perfil'):
            perfil.foto = request.FILES['foto_perfil']
            perfil.save()
            messages.success(request, "¡Tu foto de perfil ha sido actualizada!")
            return redirect('tcg_app:perfil')

    try:
        total_matches = Partida.objects.filter(organizador=request.user, estado_match='ACEPTADO').count()
    except NameError:
        total_matches = getattr(perfil, 'total_matches_cuenta', 0)

    reputacion = getattr(perfil, 'reputacion_comercial', 100.0)

    try:
        historial_matches = Partida.objects.filter(organizador=request.user).order_by('-fecha_creacion')[:5]
    except NameError:
        historial_matches = []

    context = {
        'perfil_data': {
            'nickname': getattr(perfil, 'nickname', request.user.username),
            'es_tienda': getattr(perfil, 'es_tienda', False),
            'verificado': perfil.verificado,
            'telefono': getattr(perfil, 'telefono', None),
            'rut': perfil.rut,
            'fecha_nacimiento': perfil.fecha_nacimiento,  
            'total_matches': total_matches,
            'reputacion': reputacion,
            'foto': perfil.foto if hasattr(perfil, 'foto') else None,
        },
        'historial_matches': historial_matches
    }
    return render(request, 'tcg_app/perfil.html', context)


# ==========================================
# CONTROL DE INVENTARIO Y CARTAS
# ==========================================

def validar_rut(rut_completo):
    rut_limpio = rut_completo.replace('.', '').replace('-', '').replace(' ', '').upper()
    if len(rut_limpio) < 8:
        return False
    
    cuerpo = rut_limpio[:-1]
    dv_ingresado = rut_limpio[-1]
    
    suma = 0
    multiplicador = 2
    for c in reversed(cuerpo):
        if not c.isdigit():
            return False
        suma += int(c) * multiplicador
        multiplicador = 2 if multiplicador == 7 else multiplicador + 1
    
    dv_esperado = 11 - (suma % 11)
    if dv_esperado == 11:
        dv_esperado = '0'
    elif dv_esperado == 10:
        dv_esperado = 'K'
    else:
        dv_esperado = str(dv_esperado)
        
    return dv_ingresado == dv_esperado

@login_required(login_url='tcg_app:login')
def inventario_view(request):

    es_tienda_user = getattr(request.user.Usuario, 'es_tienda', False)
    
    # 1. Traemos las cartas del usuario de forma limpia
    mis_cartas = CartaUsuario.objects.filter(usuario=request.user)
    

    cant_total = sum(c.cantidad for c in mis_cartas)
    cant_venta = sum(c.cantidad for c in mis_cartas.filter(estado='VENTA'))
    cant_vitrina = sum(c.cantidad for c in mis_cartas.filter(estado='EXHIBIR'))
    cant_wishlist = sum(c.cantidad for c in mis_cartas.filter(estado='DESEADO'))
    
    context = {
        'mis_cartas': mis_cartas,  
        'cant_total_inventario': cant_total,
        'cant_venta': cant_venta,
        'cant_vitrina': cant_vitrina,
        'cant_wishlist': cant_wishlist,
        'es_tienda': es_tienda_user,
    }

    if es_tienda_user:
        return render(request, 'tcg_app/tienda_stock.html', context)
    return render(request, 'tcg_app/inventario.html', context)





@login_required(login_url='tcg_app:login')
def index_view(request):
    perfil = None
    if request.user.is_authenticated:
        perfil = Usuario.objects.filter(usuario=request.user).first()
    return render(request, 'tcg_app/index.html', {'perfil_data': perfil})


# ==========================================
# SISTEMA DE AUTENTICACIÓN

def login_view(request):
    if request.method == 'POST':
        usuario_input = request.POST.get('username')
        clave_input = request.POST.get('password')
        tipo_cuenta = request.POST.get('tipo_cuenta', 'usuario')
        codigo_tienda = request.POST.get('codigo_tienda', '').strip()
        if usuario_input and clave_input:
            identificador_limpio = usuario_input.strip().lower()
            username_final = identificador_limpio
            if '@' not in identificador_limpio:
                perfil_encontrado = Usuario.objects.filter(nickname__iexact=identificador_limpio).first()
                if perfil_encontrado:
                    username_final = perfil_encontrado.usuario.username
            user = authenticate(request, username=username_final, password=clave_input)
            if user is not None:
                try:
                    perfil = user.Usuario
                    if tipo_cuenta == 'tienda' and not perfil.es_tienda:
                        messages.error(request, "Esta cuenta no está registrada como tienda comercial.")
                        return render(request, 'tcg_app/login.html')
                    elif tipo_cuenta == 'usuario' and perfil.es_tienda:
                        messages.error(request, "Las cuentas comerciales deben iniciar sesión en el panel de Tiendas.")
                        return render(request, 'tcg_app/login.html')
                    login(request, user)

                    if perfil.es_tienda:
                        return redirect('tcg_app:tienda')
                    else:
                        return redirect('tcg_app:index')           
                except Usuario.DoesNotExist:

                    login(request, user)
                    return redirect('tcg_app:index')
            else:
                messages.error(request, "El identificador o la contraseña ingresados son incorrectos.")
        else:
            messages.error(request, "Por favor, rellena todos los campos.")
            
    return render(request, 'tcg_app/login.html')




def register_view(request):
    if request.method == 'POST':
        tipo_usuario = request.POST.get('tipo_usuario', 'normal')
        if tipo_usuario == 'tienda':
            usuario_input = request.POST.get('email_corporativo', '')
            nickname_input = request.POST.get('username_comercial', '')
            nombre_input = request.POST.get('nombre_tienda', '')
            apellido_input = "Tienda/Empresa"  
            rut_input = request.POST.get('rut_empresa', '')
            fecha_nac_input = request.POST.get('fecha_fundacion', '')
        else:
            usuario_input = request.POST.get('username_normal', '')
            nickname_input = request.POST.get('nickname_normal', '')
            nombre_input = request.POST.get('first_name_normal', '')
            apellido_input = request.POST.get('last_name_normal', '')
            rut_input = request.POST.get('rut_normal', '')
            fecha_nac_input = request.POST.get('fecha_nacimiento_normal', '')
        clave_input = request.POST.get('password', '')
        context = {
            'username': usuario_input,
            'nickname': nickname_input,
            'first_name': nombre_input,
            'last_name': apellido_input,
            'rut': rut_input,
            'fecha_nacimiento': fecha_nac_input,
            'tipo_usuario': tipo_usuario,
        }
        campos_con_error = []

        if not usuario_input: campos_con_error.append('username')
        if not nickname_input: campos_con_error.append('nickname')
        if not rut_input: campos_con_error.append('rut')
        if not clave_input: campos_con_error.append('password')
        if not nombre_input: campos_con_error.append('first_name')
        
        if tipo_usuario != 'tienda':
            if not apellido_input: campos_con_error.append('last_name')
            if not fecha_nac_input: campos_con_error.append('fecha_nacimiento')

        if campos_con_error:
            messages.error(request, "Por favor, rellena todos los campos obligatorios.")
            context['error_campos'] = campos_con_error
            return render(request, 'tcg_app/register.html', context)

        if tipo_usuario == 'normal':
            if not validar_rut(rut_input):
                messages.error(request, "El RUT ingresado no es válido para un Coleccionista.")
                campos_con_error.append('rut')
                context['error_campos'] = campos_con_error
                return render(request, 'tcg_app/register.html', context)

        usuario_limpio = usuario_input.strip().lower()
        nickname_limpio = nickname_input.strip()
        rut_limpio = rut_input.strip().replace('.', '').replace('-', '').replace(' ', '').upper()

        msg_error = "Alguno de los datos ingresados ya se encuentra registrado en la plataforma."

        if User.objects.filter(username=usuario_limpio).exists():
            messages.error(request, msg_error)
            context['error_campos'] = ['username']
            return render(request, 'tcg_app/register.html', context)

        if Usuario.objects.filter(nickname__iexact=nickname_limpio).exists():
            messages.error(request, msg_error)
            context['error_campos'] = ['nickname']
            return render(request, 'tcg_app/register.html', context)

        if Usuario.objects.filter(rut=rut_limpio).exists():
            messages.error(request, msg_error)
            context['error_campos'] = ['rut']
            return render(request, 'tcg_app/register.html', context)


        if len(clave_input) < 8 or not any(l.isupper() for l in clave_input) or not any(l.islower() for l in clave_input) or not any(l.isdigit() for l in clave_input) or not any(l in "!@#$%^&*(),.?\":{}|<>" for l in clave_input):
            messages.error(request, "La contraseña no cumple con los requisitos mínimos de seguridad.")
            context['error_campos'] = ['password']
            return render(request, 'tcg_app/register.html', context)

        try:
            nuevo_user = User.objects.create_user(
                username=usuario_limpio, password=clave_input, email=usuario_limpio,
                first_name=nombre_input, last_name=apellido_input
            )
            
            fecha_nac_final = fecha_nac_input if fecha_nac_input else None
            
            Usuario.objects.create(
                usuario=nuevo_user, nickname=nickname_limpio, rut=rut_limpio,
                fecha_nacimiento=fecha_nac_final, verificado=False, es_tienda=(tipo_usuario == 'tienda')
            )
            messages.success(request, "Registro completado con éxito. Por favor, inicia sesión.")
            return redirect('tcg_app:login')
            
        except Exception as e:
            print(f"Error crítico en el guardado: {e}")
            messages.error(request, "Ocurrió un inconveniente al procesar el registro.")
            return render(request, 'tcg_app/register.html', context)
            
    return render(request, 'tcg_app/register.html')

def logout_view(request):
    logout(request)
    return redirect('tcg_app:login')


# ==========================================
# BÚSQUEDA CENTRAL DE CARTAS DE LA API
# ==========================================
@login_required(login_url='tcg_app:login')
def buscar_carta_view(request):
    resultados = []
    termino_busqueda = request.GET.get('q', '').strip()

    if termino_busqueda:
        url = "https://api.justtcg.com/v1/cards"
        params = {'q': termino_busqueda, 'limit': 15}
        headers = {'x-api-key': 'tcg_930f93c5dfee4463b38ac538ece4b042'}
        
        try:
            response = requests.get(url, params=params, headers=headers)
            if response.status_code == 200:
                datos = response.json()
                cartas_api = datos.get('data', [])
                
                for carta in cartas_api:
                    card_id = str(carta.get('id', ''))
                    if not card_id: continue

                    tcg_id_raw = carta.get('tcgplayerId')
                    tcg_id = str(tcg_id_raw).strip() if tcg_id_raw else None

                    juego_raw = str(carta.get('game', '')).strip().upper()
                    if 'POKEMON' in juego_raw:
                        juego_final = 'POKEMON'
                    elif 'MAGIC' in juego_raw:
                        juego_final = 'MAGIC'
                    elif 'YUGIOH' in juego_raw or 'YU-GI-OH' in juego_raw:
                        juego_final = 'YUGIOH'
                    elif 'ONE PIECE' in juego_raw or 'ONEPIECE' in juego_raw:
                        juego_final = 'ONEPIECE'
                    elif 'DRAGON BALL' in juego_raw or 'DRAGONBALL' in juego_raw:
                        juego_final = 'DRAGONBALL'
                    else:
                        juego_final = "".join(c for c in juego_raw if c.isalnum())

                    if tcg_id and tcg_id != 'None' and tcg_id.isdigit():
                        url_foto = f"https://tcgplayer-cdn.tcgplayer.com/product/{tcg_id}_200w.jpg"
                    else:
                        url_foto = carta.get('image_url') or carta.get('imageUrl') or "https://images.justtcg.com/assets/card-back.png"

                    nombre_final = carta.get('name') or card_id.replace('-', ' ').title()
                    expansion_final = carta.get('set_name') or carta.get('setName') or "Expansión Especial"

                    historico_clp = []
                    fechas_labels = []
                    variants = carta.get('variants', [])
                    
                    if isinstance(variants, list) and len(variants) > 0:
                        precio_usd = variants[0].get('price') or 0
                        historial_nativo = variants[0].get('priceHistory', [])
                        if isinstance(historial_nativo, list) and len(historial_nativo) > 0:
                            for punto in historial_nativo:
                                p_usd = punto.get('p', 0)
                                historico_clp.append(int(p_usd * 935))
                                fechas_labels.append(punto.get('t'))
                    
                    if not historico_clp:
                        precio_usd = carta.get('avgPrice') or 15
                        precio_actual_clp = int(precio_usd * 935)
                        historico_clp = [precio_actual_clp] * 6
                    else:
                        precio_usd = variants[0].get('price') or (historico_clp[-1] / 935)

                    precio_clp = int(precio_usd * 935)

                    resultados.append({
                        'id': card_id,                
                        'name': nombre_final,           
                        'imagen_url': url_foto,         
                        'expansion': expansion_final,   
                        'rareza': carta.get('rarity') or 'Común',
                        'precio_actual': precio_clp,
                        'historico': json.dumps(historico_clp), 
                        'juego': juego_final
                    })
        except Exception as e:
            print(f"Error crítico procesando respuesta de la API: {e}")

    return render(request, 'tcg_app/buscar_cartas.html', {'resultados': resultados, 'termino_busqueda': termino_busqueda})

@login_required
def accionar_carta_view(request):
    if request.method == "POST":
        carta_id = request.POST.get("carta_id")
        nombre = request.POST.get("nombre")
        imagen = request.POST.get("imagen")
        expansion = request.POST.get("expansion")
        accion = request.POST.get("accion")       # 'EXHIBIR', 'DESEADO' o 'VENTA'
        juego = request.POST.get("juego", "POKEMON").upper() 
        
        # 🔥 AQUÍ ESTÁ LA CLAVE: Captura el estado físico que el cliente eligió en el formulario
        est_fisico = request.POST.get("estado_fisico", "NM").upper()  # Por defecto 'NM' si falla
        
        precio_venta = None
        if accion == "VENTA":
            precio_venta = request.POST.get("precio_venta")
            try:
                precio_venta = int(precio_venta)
            except (TypeError, ValueError):
                precio_venta = 0

        # 🔥 CONTROL DE INTEGRIDAD RELACIONAL COMPUESTA
        # Buscamos si el usuario ya tiene esta misma carta, en el mismo estado operativo Y CON EL MISMO ESTADO FÍSICO
        carta_existente = CartaUsuario.objects.filter(
            usuario=request.user,
            carta_api_id=carta_id,
            estado=accion,
            estado_fisico=est_fisico  # 👈 Crucial para que no junte una gastada con una nueva
        ).first()

        if carta_existente:
            # Si coincide todo, sumamos al stock de esa condición específica
            carta_existente.cantidad += 1
            if accion == "VENTA" and precio_venta is not None:
                carta_existente.precio_venta = precio_venta  
            carta_existente.save()
            messages.success(request, f"¡Stock actualizado! Sumada 1 copia [{est_fisico}] de '{nombre}'.")
        else:
            # 🔥 SI NO EXISTE, SE CREA GUARDANDO LA VARIABLE SELECCIONADA
            CartaUsuario.objects.create(
                usuario=request.user,
                carta_api_id=carta_id,
                estado=accion,
                estado_fisico=est_fisico,  # 👈 Guarda la elección del cliente en la BD local
                nombre_carta=nombre,
                imagen_url=imagen,
                expansion=expansion,
                juego=juego,
                precio_venta=precio_venta,
                cantidad=1
            )
            messages.success(request, f"¡Éxito! '{nombre}' [{est_fisico}] añadida correctamente.")

        return redirect('tcg_app:buscar_cartas')


@login_required(login_url='tcg_app:login')
def gestionar_inventario_view(request, carta_id):

    try:
        carta = CartaUsuario.objects.get(id=carta_id, usuario=request.user)
    except CartaUsuario.DoesNotExist:
        messages.error(request, "Carta no encontrada o no tienes permisos.")
        return redirect('tcg_app:inventario')

    es_tienda_user = getattr(request.user.Usuario, 'es_tienda', False)
    destino_redireccion = 'tcg_app:inventario_tienda' if es_tienda_user else 'tcg_app:inventario'

    if request.method == 'POST':
        action = request.POST.get('action')
        
        if action == 'ELIMINAR':
            nombre = carta.nombre_carta
            carta.delete()
            messages.success(request, f"¡{nombre} eliminada con éxito!")
            return redirect(destino_redireccion)
            
        elif action == 'ACTUALIZAR':
            nuevo_estado = request.POST.get('estado')
            nuevo_precio = request.POST.get('precio_venta', None)
            nueva_cantidad = request.POST.get('cantidad', 1)
            
            carta.estado = nuevo_estado
            carta.precio_venta = int(nuevo_precio) if nuevo_precio and nuevo_estado == 'VENTA' else None
            carta.cantidad = int(nueva_cantidad) if nueva_cantidad else 1
            carta.save()
            
            messages.success(request, f"¡{carta.nombre_carta} actualizada con éxito!")
            return redirect(destino_redireccion)

    return redirect(destino_redireccion)


# ==========================================
# AUDITORÍA Y REGISTRO DE GEOLOCALIZACIÓN
# ==========================================
@login_required(login_url='tcg_app:login')
@csrf_exempt
def guardar_ubicacion(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            lat_raw = Decimal(str(data.get('lat')))
            lon_raw = Decimal(str(data.get('lon')))
            
            lat_trunc = lat_raw.quantize(Decimal('0.01'), rounding=ROUND_DOWN)
            lon_trunc = lon_raw.quantize(Decimal('0.01'), rounding=ROUND_DOWN)
            
            perfil = Usuario.objects.get(usuario=request.user)
            perfil.latitud = lat_trunc
            perfil.longitud = lon_trunc
            perfil.save()
            
            LocationAuditLog.objects.create(
                user=request.user, latitude=lat_raw, longitude=lon_raw,
                ip_address=request.META.get('REMOTE_ADDR')
            )
            return JsonResponse({'status': 'success', 'message': 'Ubicación actualizada'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)


# ==========================================
# SISTEMA DE VERIFICACIÓN PRESENCIAL OCR
# ==========================================
def validar_rut_chileno(rut):
    rut = rut.replace(".", "").replace("-", "").upper()
    if len(rut) < 2: return False
    cuerpo, dv = rut[:-1], rut[-1]
    try:
        suma = 0
        multiplicador = 2
        for c in reversed(cuerpo):
            suma += int(c) * multiplicador
            multiplicador = 2 if multiplicador == 7 else multiplicador + 1
        dv_esperado = 11 - (suma % 11)
        dv_esperado = '0' if dv_esperado == 11 else 'K' if dv_esperado == 10 else str(dv_esperado)
        return dv == dv_esperado
    except ValueError:
        return False


@login_required(login_url='tcg_app:login')
def verificar_carnet_view(request):
    print("Analizando carnet")
    if request.method == 'POST':
        try:
            perfil = Usuario.objects.get(usuario=request.user)
            if perfil.verificado:
                messages.info(request, "Tu cuenta ya se encuentra verificada.")
                return redirect('tcg_app:perfil')

            campo_foto = None
            if hasattr(perfil, 'imagen_carnet') and perfil.imagen_carnet:
                campo_foto = perfil.imagen_carnet
            elif hasattr(perfil, 'foto_cedula') and perfil.foto_cedula:
                campo_foto = perfil.foto_cedula
            
            imagen_original = None

            if campo_foto and hasattr(campo_foto, 'path') and os.path.exists(campo_foto.path):
                imagen_original = cv2.imread(campo_foto.path, cv2.IMREAD_COLOR)
            
            if imagen_original is None and len(request.FILES) > 0:
                archivo_llave = list(request.FILES.keys())[0]
                archivo = request.FILES[archivo_llave]
                archivo.seek(0)  
                filestr = archivo.read()
                npimg = np.frombuffer(filestr, np.uint8)
                imagen_original = cv2.imdecode(npimg, cv2.IMREAD_COLOR)

            if imagen_original is None:
                messages.error(request, "No se recibió ninguna imagen legible del carné. Inténtalo de nuevo.")
                return redirect('tcg_app:perfil')

            gris = cv2.cvtColor(imagen_original, cv2.COLOR_BGR2GRAY)
            resultados = reader.readtext(gris, detail=0, paragraph=True)

            patron_rut = r'(\d{1,2}(?:\s*[\.,]?\s*\d{3}){2}\s*[\-–]?\s*[\dkK])'
            rut_encontrado = None

            rut_bd_puro = perfil.rut.replace(".", "").replace("-", "").upper().strip() if perfil.rut else ""
            cuerpo_bd = rut_bd_puro[:-1] if rut_bd_puro else ""

            for bloque in resultados:
                texto_bloque = bloque.upper().replace(",", ".").replace(" ", "")
                if cuerpo_bd and cuerpo_bd in texto_bloque:
                    rut_limpio = re.sub(r'[^0-9K]', '', texto_bloque)
                    coincidencia = re.search(r'(\d{7,8}[0-9K])', rut_limpio)
                    if coincidencia:
                        rut_crudo = coincidencia.group(1)
                        rut_encontrado = f"{rut_crudo[:-1]}-{rut_crudo[-1]}"
                        break

                coincidencia = re.search(patron_rut, bloque.upper().replace(",", "."))
                if coincidencia:
                    rut_sucio = coincidencia.group(1)
                    rut_limpio = re.sub(r'[^0-9K]', '', rut_sucio.upper())
                    if len(rut_limpio) <= 9:
                        rut_encontrado = f"{rut_limpio[:-1]}-{rut_limpio[-1]}"
                        break

            if not rut_encontrado or (rut_encontrado.replace("-", "") != rut_bd_puro):
                imagen_rotada = cv2.rotate(imagen_original, cv2.ROTATE_90_COUNTERCLOCKWISE)
                gris_rotado = cv2.cvtColor(imagen_rotada, cv2.COLOR_BGR2GRAY)
                resultados_rotados = reader.readtext(gris_rotado, detail=0, paragraph=True)
                
                for bloque in resultados_rotados:
                    texto_bloque = bloque.upper().replace(" ", "")
                    if any(x in texto_bloque for x in ["RUN", "AUN", "LUN", "CUN"]) or (cuerpo_bd and cuerpo_bd in texto_bloque):
                        rut_limpio = re.sub(r'[^0-9K]', '', texto_bloque)
                        coincidencia = re.search(r'(\d{7,8}[0-9K])', rut_limpio)
                        if coincidencia:
                            rut_crudo = coincidencia.group(1)
                            rut_encontrado = f"{rut_crudo[:-1]}-{rut_crudo[-1]}"
                            break

            # ==========================================================
            # VALIDACIÓN DE SEGURIDAD ABSOLUTA CONTRA FALSOS POSITIVOS
            # ==========================================================
            if rut_encontrado:
                if validar_rut_chileno(rut_encontrado): 
                    rut_usuario_bd = perfil.rut.replace(".", "").replace("-", "").upper().strip()
                    rut_ocr_comparar = rut_encontrado.replace("-", "").upper().strip()
                    
                    if rut_usuario_bd == rut_ocr_comparar:
                        perfil.verificado = True
                        perfil.save()
                        messages.success(request, f"✅ ¡Identidad Verificada! El RUN {rut_encontrado} coincide.")
                    else:
                        perfil.verificado = False
                        perfil.save()
                        messages.error(request, f"❌ El carné ({rut_encontrado}) no corresponde a esta cuenta.")
                else:
                    perfil.verificado = False
                    perfil.save()
                    messages.error(request, "❌ El RUN detectado no pasó el Módulo 11.")
            else:
                perfil.verificado = False
                perfil.save()
                messages.error(request, "❌ No se pudo extraer un RUN legible.")

        except Exception as e:
            print(f"❌ [EXCEPCIÓN CRÍTICA]: {str(e)}")
            messages.error(request, "Ocurrió un error inesperado al procesar el carné.")

        return redirect('tcg_app:perfil')
    return redirect('tcg_app:perfil')


# ==========================================
#  ALGORITMO DE MATCHING Y PRIVACIDAD TOTAL

@login_required
def match_view(request):
    modo = request.GET.get('modo', 'OPONENTES')
    juego_query = request.GET.get('juego', '')
    radio_str = request.GET.get('radio', '0')

    # Convertimos de forma segura a Decimal para operar con las coordenadas de la BD
    try:
        radio_km = Decimal(radio_str)
    except (ValueError, TypeError):
        radio_km = Decimal('0.0')

    oponentes_match = []
    usuarios_objetivo = User.objects.exclude(id=request.user.id)

    # CORRECCIÓN 1: Apuntar a 'Usuario' (con mayúscula) como en el resto de tus vistas
    mi_perfil = getattr(request.user, 'Usuario', None)

    # Aplicar filtro de radio geográfico
    if radio_km > 0:
        if mi_perfil and mi_perfil.latitud is not None and mi_perfil.longitud is not None:
            # CORRECCIÓN 2: Convertir Kilómetros a Grados (1 grado ≈ 111 km)
            radio_grados = radio_km / Decimal('111.0')
            
            # CORRECCIÓN 3: Filtrar usando 'Usuario__' en lugar de 'perfil__'
            usuarios_objetivo = usuarios_objetivo.filter(
                Usuario__latitud__range=(mi_perfil.latitud - radio_grados, mi_perfil.latitud + radio_grados),
                Usuario__longitud__range=(mi_perfil.longitud - radio_grados, mi_perfil.longitud + radio_grados)
            )
        else:
            messages.warning(request, "Activa tu ubicación para filtrar por distancia.")

    # --- MODO: OPONENTES ---
    if modo == 'OPONENTES':
        for oponente in usuarios_objetivo:
            filtros = {'usuario': oponente, 'estado__in': ['EXHIBIR', 'VENTA']}
            if juego_query:
                filtros['juego'] = juego_query
                
            cartas_oponente = CartaUsuario.objects.filter(**filtros)
            
            if cartas_oponente.exists():
                relacion = Friendship.objects.filter(
                    (models.Q(user_a=request.user) & models.Q(user_b=oponente)) |
                    (models.Q(user_a=oponente) & models.Q(user_b=request.user))
                ).first()

                estado_relacion = None
                if relacion:
                    status_real = relacion.status.strip().upper()
                    if status_real == 'PENDIENTE':
                        estado_relacion = 'PENDIENTE'
                    elif status_real in ['ACEPTADA', 'ACEPTADO', 'AMIGO']:
                        estado_relacion = 'AMIGO'

                # CORRECCIÓN 4: Corregido también aquí para que los datos anónimos de las tarjetas no se vayan en blanco/falso
                perfil_op = getattr(oponente, 'Usuario', None)
                username_anonimo = perfil_op.nickname if perfil_op and perfil_op.nickname else oponente.username
                es_tienda = perfil_op.es_tienda if perfil_op else False
                verificado = perfil_op.verificado if perfil_op else False

                oponentes_match.append({
                    'usuario': oponente,
                    'username_anonimo': username_anonimo,
                    'es_tienda': es_tienda,
                    'verificado': verificado,
                    'cartas_oponente': cartas_oponente, 
                    'estado_relacion': estado_relacion
                })

    # --- MODO: INTERCAMBIO ---
    elif modo == 'INTERCAMBIO':
        mis_deseadas_ids = CartaUsuario.objects.filter(
            usuario=request.user, 
            estado='DESEADO'
        ).values_list('carta_api_id', flat=True)

        for oponente in usuarios_objetivo:
            cartas_filtradas = CartaUsuario.objects.filter(
                usuario=oponente,
                estado__in=['EXHIBIR', 'VENTA'],
                carta_api_id__in=mis_deseadas_ids
            )

            if cartas_filtradas.exists():
                relacion = Friendship.objects.filter(
                    (models.Q(user_a=request.user) & models.Q(user_b=oponente)) |
                    (models.Q(user_a=oponente) & models.Q(user_b=request.user))
                ).first()

                estado_relacion = None
                if relacion:
                    status_real = relacion.status.strip().upper()
                    if status_real == 'PENDIENTE':
                        estado_relacion = 'PENDIENTE'
                    elif status_real in ['ACEPTADA', 'ACEPTADO', 'AMIGO']:
                        estado_relacion = 'AMIGO'

                # CORRECCIÓN 4: Ajuste correspondiente en el bloque de intercambio
                perfil_op = getattr(oponente, 'Usuario', None)
                username_anonimo = perfil_op.nickname if perfil_op and perfil_op.nickname else oponente.username
                es_tienda = perfil_op.es_tienda if perfil_op else False
                verificado = perfil_op.verificado if perfil_op else False

                oponentes_match.append({
                    'usuario': oponente,
                    'username_anonimo': username_anonimo,
                    'es_tienda': es_tienda,
                    'verificado': verificado,
                    'cartas_oponente': cartas_filtradas, 
                    'estado_relacion': estado_relacion
                })

    context = {
        'oponentes_match': oponentes_match,
        'juego_query': juego_query,
        'radio': radio_str,
        'modo_activo': modo,
    }
    return render(request, 'tcg_app/match.html', context)



@login_required(login_url='tcg_app:login')
def match_intercambio_view(request):
    try:
        mi_perfil = Usuario.objects.get(usuario=request.user)
        if not mi_perfil.verificado or not mi_perfil.rut:
            messages.error(request, "🔒 Acceso Bloqueado: Debes verificar tu identidad subiendo tu Cédula.")
            return redirect('tcg_app:perfil')
    except Usuario.DoesNotExist:
        return redirect('tcg_app:perfil')

    radio = Decimal(request.GET.get('radio_intercambio', '0'))
    mis_deseos_ids = CartaUsuario.objects.filter(usuario=request.user, estado='DESEADO').values_list('carta_api_id', flat=True)
    
    oponentes_qs = Usuario.objects.filter(
        usuario__mis_cartas__carta_api_id__in=mis_deseos_ids, usuario__mis_cartas__estado='VENTA'
    ).exclude(usuario=request.user).distinct()
    
    if radio > 0 and mi_perfil.latitud:
        oponentes_qs = oponentes_qs.filter(
            latitud__range=(mi_perfil.latitud - radio, mi_perfil.latitud + radio),
            longitud__range=(mi_perfil.longitud - radio, mi_perfil.longitud + radio)
        )

    oponentes_anonimos = []
    for op in oponentes_qs:
        oponentes_anonimos.append({
            'id': op.usuario.id,
            'username_anonimo': op.nickname if op.nickname else op.usuario.username, 
            'es_tienda': op.es_tienda,
            'verificado': op.verificado,
        })

    return render(request, 'tcg_app/match.html', {'oponentes': oponentes_anonimos, 'tipo': 'intercambio'})


# ==========================================
# CONTROLADORES DE AMISTAD Y CHATS
# ==========================================


@login_required(login_url='tcg_app:login')
def enviar_solicitud(request, user_id):
    """
    Controlador encargado de procesar la inserción ORM de solicitudes de match.
    """
    oponente = get_object_or_404(User, id=user_id)
    
    if oponente == request.user:
        messages.error(request, "No puedes enviarte una solicitud a ti mismo.")
        return redirect('tcg_app:match_view')

    relacion_existente = Friendship.objects.filter(
        (models.Q(user_a=request.user) & models.Q(user_b=oponente)) |
        (models.Q(user_a=oponente) & models.Q(user_b=request.user))
    ).first()

    if relacion_existente:
        estado = relacion_existente.status.upper()
        
        if estado == 'PENDIENTE':
            messages.warning(request, f"Ya existe una solicitud pendiente con @{oponente.username}.")
        elif estado in ['ACEPTADA', 'AMIGO', 'ACEPTADO']:
            messages.info(request, f"¡Ya eres amigo de @{oponente.username}!")
        elif estado == 'RECHAZADO':

            relacion_existente.user_a = request.user  
            relacion_existente.user_b = oponente
            relacion_existente.status = 'PENDIENTE'
            relacion_existente.save()
            messages.success(request, f"Solicitud de match reenviada con éxito a @{oponente.username}.")
    else:

        Friendship.objects.create(
            user_a=request.user,
            user_b=oponente,
            status='PENDIENTE'
        )
        messages.success(request, f"Solicitud de match enviada con éxito a @{oponente.username}.")

    return redirect('tcg_app:match_view')

@login_required(login_url='tcg_app:login')
def solicitudes_recibidas(request):
    solicitudes = Friendship.objects.filter(user_b=request.user, status='PENDIENTE')
    return render(request, 'tcg_app/solicitudes_recibidas.html', {'solicitudes': solicitudes})

@login_required(login_url='tcg_app:login')
def aceptar_match_view(request, friendship_id): 

    friendship = get_object_or_404(Friendship, id=friendship_id, user_b=request.user)
    if request.method == 'POST':
        friendship.status = 'ACEPTADO'
        friendship.save()
        

        conv = Conversation.objects.create()
        conv.participants.add(friendship.user_a, friendship.user_b)
        
        messages.success(request, "¡Match aceptado! Conversación iniciada.")
        return redirect('tcg_app:sala_chat', conversacion_id=conv.id) 
    return redirect('tcg_app:solicitudes_recibidas')

@login_required(login_url='tcg_app:login')
def rechazar_solicitud(request, solicitud_id):
    if request.method == 'POST':

        solicitud = get_object_or_404(Friendship, id=solicitud_id, user_b=request.user)
        

        solicitud.delete() 
        
        messages.info(request, "Solicitud rechazada. El estado se ha restablecido.")
        
    return redirect('tcg_app:solicitudes_recibidas')

@login_required(login_url='tcg_app:login')
def lista_amigos_view(request):
    amistades = Friendship.objects.filter((Q(user_a=request.user) | Q(user_b=request.user)), status='ACEPTADO')
    mis_amigos = []
    for rel in amistades:
        amigo_usuario = rel.user_b if rel.user_a == request.user else rel.user_a
        perfil_amigo = Usuario.objects.filter(usuario=amigo_usuario).first()

        mis_amigos.append({
            'id': amigo_usuario.id,
            'username': amigo_usuario.username,
            'nickname': perfil_amigo.nickname if perfil_amigo else amigo_usuario.username,
            'nombre_real': amigo_usuario.get_full_name() or "Sin nombre",
            'email': amigo_usuario.email,
            'telefono': perfil_amigo.telefono if perfil_amigo else "No registrado",
            'es_tienda': perfil_amigo.es_tienda if perfil_amigo else False,
        })
    return render(request, 'tcg_app/lista_amigos.html', {'amigos': mis_amigos})

@login_required(login_url='tcg_app:login')
def eliminar_amigo(request, amigo_id):
    if request.method == 'POST':
        oponente = get_object_or_404(User, id=amigo_id)
        Conversation.objects.filter(participants=request.user).filter(participants=oponente).delete()
        Friendship.objects.filter(Q(user_a=request.user, user_b=oponente) | Q(user_b=request.user, user_a=oponente)).delete()
        messages.success(request, "Vínculo roto y canal de chat destruido con éxito.")
    return redirect('tcg_app:lista_amigos')


# ==========================================
# CATÁLOGO PÚBLICO DEL OPONENTE
# ==========================================

@login_required
def ver_inventario(request, user_id):

    usuario_oponente = get_object_or_404(User, id=user_id)
    

    cartas_oponente = CartaUsuario.objects.filter(
        usuario=usuario_oponente, 
        estado__in=['EXHIBIR', 'VENTA']
    )
    

    relacion = Friendship.objects.filter(
        (models.Q(user_a=request.user) & models.Q(user_b=usuario_oponente)) |
        (models.Q(user_a=usuario_oponente) & models.Q(user_b=request.user))
    ).first()

    if relacion:
        status_real = relacion.status.strip().upper()
        estado_relacion = 'PENDIENTE' if status_real == 'PENDIENTE' else 'ACEPTADA'
    else:
        estado_relacion = None


    context = {
        'usuario': usuario_oponente, 
        'cartas_oponente': cartas_oponente,
        'estado_relacion': estado_relacion, 
    }
    return render(request, 'tcg_app/inventario_oponente.html', context)


# ==========================================
# CONTROLADORES SATELLITE DE TIENDAS SAAS
# ==========================================
@login_required
def tienda_view(request):
    if not request.user.Usuario.es_tienda: 
        return redirect('tcg_app:index')
        
    cartas = CartaUsuario.objects.filter(usuario=request.user)
    

    valor_catalogo = cartas.filter(estado='VENTA').aggregate(
        total=Sum(F('precio_venta') * F('cantidad'))
    )['total'] or 0

    return render(request, 'tcg_app/tienda.html', {
        'total_productos': cartas.count(),
        'publicaciones_activas': cartas.filter(estado='VENTA').count(),
        'productos_sin_stock': cartas.filter(cantidad=0).count(),  
        'valor_catalogo': valor_catalogo,
    })

@login_required(login_url='tcg_app:login')
def tienda_catalogo_view(request):
    if not request.user.Usuario.es_tienda: return redirect('tcg_app:index')
    return render(request, 'tcg_app/tienda_catalogo.html', {'cartas_venta': CartaUsuario.objects.filter(usuario=request.user, estado='VENTA').order_by('-fecha_registro')})

@login_required(login_url='tcg_app:login')
def tienda_stock_view(request):
    if not request.user.Usuario.es_tienda: return redirect('tcg_app:index')
    return render(request, 'tcg_app/tienda_stock.html', {'cartas_stock': CartaUsuario.objects.filter(usuario=request.user).order_by('-fecha_registro')})

@login_required(login_url='tcg_app:login')
def tienda_ventas_view(request):
    if not request.user.Usuario.es_tienda: return redirect('tcg_app:index')
    return render(request, 'tcg_app/tienda_ventas.html', {'cartas_venta': CartaUsuario.objects.filter(usuario=request.user, estado='VENTA').order_by('-fecha_registro')})

@login_required(login_url='tcg_app:login')
def actualizar_stock_tienda_view(request, carta_id):
    if not request.user.Usuario.es_tienda: return redirect('tcg_app:index')
    carta = get_object_or_404(CartaUsuario, id=carta_id, usuario=request.user)

    if request.method == 'POST':
        cantidad = request.POST.get('cantidad')
        precio = request.POST.get('precio_venta')
        estado = request.POST.get('estado')

        try:
            cantidad_int = int(cantidad)
            if cantidad_int < 0:
                messages.error(request, "La cantidad no puede ser negativa.")
                return redirect('tcg_app:tienda_stock')

            carta.cantidad = cantidad_int
            carta.estado = estado
            carta.precio_venta = int(precio) if precio and estado == 'VENTA' else None
            carta.save()
            messages.success(request, f"Stock actualizado para {carta.nombre_carta}.")
        except ValueError:
            messages.error(request, "Cantidad o precio inválido.")
    return redirect('tcg_app:tienda_stock')


# ==========================================
# SALA DE CHAT Y MENSAJERÍA ASÍNCRONA
# ==========================================
@login_required(login_url='tcg_app:login')
def sala_chat_view(request, conversacion_id):
    conversacion = get_object_or_404(Conversation, id=conversacion_id, participants=request.user)
    mensajes = conversacion.mensajes.all().order_by('timestamp')
    conversacion.mensajes.exclude(sender=request.user).update(is_read=True)

    oponente = conversacion.participants.exclude(id=request.user.id).first()
    perfil_oponente = getattr(oponente, 'Usuario', None)
    nombre_oponente = perfil_oponente.nickname if perfil_oponente and perfil_oponente.nickname else oponente.username

    return render(request, 'tcg_app/chat.html', {
        'conversacion': conversacion, 'mensajes': mensajes,
        'nombre_oponente': nombre_oponente, 'oponente': oponente,
    })

@login_required(login_url='tcg_app:login')
def enviar_mensaje_api(request, conversacion_id):
    if request.method == 'POST':
        conversacion = get_object_or_404(Conversation, id=conversacion_id, participants=request.user)
        try:
            data = json.loads(request.body)
            contenido = data.get('content', '').strip()
        except Exception:
            return JsonResponse({'status': 'error', 'message': 'JSON Inválido'}, status=400)

        if not contenido:
            return JsonResponse({'status': 'error', 'message': 'El mensaje está vacío'}, status=400)

        nuevo_mensaje = Message.objects.create(conversation=conversacion, sender=request.user, content=contenido)
        return JsonResponse({
            'status': 'success', 'id': nuevo_mensaje.id, 'sender': nuevo_mensaje.sender.username,
            'content': nuevo_mensaje.content, 'timestamp': nuevo_mensaje.timestamp.strftime('%H:%M')
        })
    return JsonResponse({'status': 'error', 'message': 'Método no permitido'}, status=405)

@login_required(login_url='tcg_app:login')
def obtener_o_crear_chat_view(request, usuario_id):
    oponente = get_object_or_404(User, id=usuario_id)
    if oponente == request.user:
        messages.error(request, "No puedes abrir un chat contigo mismo.")
        return redirect('tcg_app:index')

    conversacion = Conversation.objects.filter(participants=request.user).filter(participants=oponente).first()
    if not conversacion:
        conversacion = Conversation.objects.create()
        conversacion.participants.add(request.user, oponente)

    return redirect('tcg_app:sala_chat', conversacion_id=conversacion.id)


def directorio_tiendas_view(request):
    """
    Muestra la lista de todas las tiendas registradas y verificadas en la plataforma.
    """

    tiendas = Usuario.objects.filter(es_tienda=True)
    
    return render(request, 'tcg_app/tiendas.html', {
        'tiendas': tiendas
    })
def catalogo_publico_tienda_view(request, tienda_id):
    """
    Muestra la vitrina comercial pública de una tienda específica para los compradores.
    """
    
    perfil_tienda = get_object_or_404(Usuario, id=tienda_id, es_tienda=True)
    
    
    cartas_venta = CartaUsuario.objects.filter(usuario=perfil_tienda.usuario, estado='VENTA').order_by('-id')
    
    return render(request, 'tcg_app/tienda_catalogo.html', {
        'tienda': perfil_tienda,
        'cartas_venta': cartas_venta,
        'es_publico': True  
    })