# tcg_app/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.dispatch import receiver
from django.db.models.signals import post_save



class Usuario(models.Model):
    usuario = models.OneToOneField(User, on_delete=models.CASCADE, related_name='Usuario')
    nickname = models.CharField(max_length=50, unique=True, null=True, blank=True, verbose_name='Apodo Público')
    rut = models.CharField(max_length=12, unique=True, verbose_name='RUT')
    fecha_nacimiento = models.DateField(verbose_name='Fecha de Nacimiento')
    telefono = models.CharField(max_length=15, blank=True, null=True, verbose_name='Teléfono')
    es_tienda = models.BooleanField(default=False, verbose_name='¿Es cuenta de tienda/Empresa?')
    fecha_registro = models.DateTimeField(auto_now_add=True, verbose_name='Fecha de Registro')
    verificado = models.BooleanField(default=False, verbose_name='¿Usuario Verificado?')
    documento_rut = models.ImageField(upload_to='cedulas/', blank=True, null=True, verbose_name='Documento Identidad')
    latitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitud = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    last_updated = models.DateTimeField(auto_now=True)
    
    # EL NUEVO CAMPO AGREGADO: Las fotos de perfil irán a la carpeta media/perfiles/
    foto = models.ImageField(upload_to='perfiles/', blank=True, null=True, verbose_name='Foto de Perfil')

    class Meta:
        verbose_name = 'Perfil de Usuario'
        verbose_name_plural = 'Perfiles de Usuario'

    def __str__(self):
        tipo = 'Tienda' if self.es_tienda else 'Cliente'
        return f"{self.usuario.get_full_name()} ({tipo}) - RUT: {self.rut}"


# =====================================================================
#  Copia esto al final de tu archivo models.py
# Esto automatiza que no se caiga el sistema si un usuario no tiene perfil
# =====================================================================





# ==========================================
# CATÁLOGO BURSÁTIL E INVENTARIO DE CARTAS
# ==========================================
class CartaUsuario(models.Model):
    JUEGOS_DISPONIBLES = [
        ('POKEMON', 'Pokémon TCG'),
        ('MAGIC', 'Magic: The Gathering'),
        ('YUGIOH', 'Yu-Gi-Oh!'),
        ('ONEPIECE', 'One Piece Card Game'),
        ('DRAGONBALL', 'Dragon Ball Super TCG'),
        ('LORCANA', 'Disney Lorcana'),       
        ('STARWARS', 'Star Wars: Unlimited'), 
    ]

    ESTADOS_CARTA = [
        ('EXHIBIR', 'En Exhibición / Inventario'),
        ('VENTA', 'Puesta a la Venta'),
        ('DESEADO', 'En Lista de Deseados (Wishlist)'),
    ]
    ESTADO_FISICO_CARTA = [
        ('NM', 'Mint (M) / Near Mint (NM): Casi Nueva'),
        ('LP', 'Lightly Played (LP): Ligeramente Jugada'),
        ('MP', 'Moderately Played (MP): Moderadamente Jugada'),
        ('HP', 'Heavily Played (HP): Muy Usada'),
        ('D', 'Damaged (D): Dañada'),
    ]

    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mis_cartas')
    carta_api_id = models.CharField(max_length=255, db_index=True)
    nombre_carta = models.CharField(max_length=150)
    imagen_url = models.URLField(max_length=500)
    expansion = models.CharField(max_length=150, blank=True, null=True)
    
    estado = models.CharField(max_length=15, choices=ESTADOS_CARTA, default='EXHIBIR')
    
    # 🔥 CAMPO CORREGIDO CON MAX_LENGTH=10 PARA VALIDAR TODO SIN ERRORES
    estado_fisico = models.CharField(
        max_length=10, 
        choices=ESTADO_FISICO_CARTA, 
        default='NM',
        verbose_name="Estado Físico de la Carta"
    )
    
    precio_venta = models.IntegerField(blank=True, null=True, verbose_name="Precio en CLP (si aplica)")
    cantidad = models.PositiveIntegerField(default=1, verbose_name="Cantidad disponible")
    fecha_registro = models.DateTimeField(auto_now_add=True)
    juego = models.CharField(max_length=20, choices=JUEGOS_DISPONIBLES, default='POKEMON')

    class Meta:
        verbose_name = "Carta de Usuario"
        verbose_name_plural = "Cartas de Usuarios"
        unique_together = ('usuario', 'carta_api_id', 'estado', 'estado_fisico')

    def __str__(self):
        return f"{self.usuario.username} - {self.nombre_carta} [{self.estado_fisico}] ({self.estado})"

class Partida(models.Model):
    organizador = models.ForeignKey(User, on_delete=models.CASCADE, related_name='partidas_creadas')
    participante = models.ForeignKey(User, on_delete=models.CASCADE, related_name='partidas_recibidas')
    
    carta_ofertada = models.ForeignKey(CartaUsuario, on_delete=models.CASCADE, related_name='partidas_como_oferta',null=True)
    carta_buscada = models.ForeignKey(CartaUsuario, on_delete=models.CASCADE, related_name='partidas_como_busqueda',null=True)
    
    estado_match = models.CharField(max_length=20, default='PENDIENTE') # PENDIENTE, ACEPTADO, RECHAZADO
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Match: {self.organizador.username} <-> {self.participante.username}" 

class LocationAuditLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    timestamp = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)

    class Meta:
        verbose_name = "Registro de Auditoría de Ubicación"

class Friendship(models.Model):
    user_a = models.ForeignKey(User, related_name='amigos_iniciados', on_delete=models.CASCADE)
    user_b = models.ForeignKey(User, related_name='amigos_recibidos', on_delete=models.CASCADE)
    status = models.CharField(max_length=20, default='PENDIENTE') # PENDIENTE, ACEPTADO, BLOQUEADO
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user_a', 'user_b')

class Conversation(models.Model):
    participants = models.ManyToManyField(User, related_name='conversaciones')
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Conversación {self.id}"

class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name='mensajes')
    sender = models.ForeignKey(User, on_delete=models.CASCADE)
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)   