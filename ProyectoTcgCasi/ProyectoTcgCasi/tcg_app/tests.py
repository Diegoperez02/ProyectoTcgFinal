# 1. Cambiamos TestCase por TransactionTestCase
from django.test import TransactionTestCase 
from django.contrib.auth.models import User
from django.db import IntegrityError
from .models import CartaUsuario

# 2. Heredamos de TransactionTestCase
class InventarioWishlistBDTest(TransactionTestCase):

    def setUp(self):
        # Creamos el usuario de prueba para las relaciones
        self.user = User.objects.create_user(
            username='diego_test@tcgconnect.cl',
            password='TcgCartas!'
        )

    def test_cp01_diseno_y_normalizacion_relaciones(self):
        # CP-01: Validar diseño y normalización de base de datos del inventario
        
        # Paso 3 y 4: Crear un registro válido de inventario (Estado: EXHIBIR)
        carta_inventario = CartaUsuario.objects.create(
            usuario=self.user,
            carta_api_id="pok-v1-001",
            nombre_carta="Charizard Base Set",
            imagen_url="https://api.scrydex.com/img/pok-v1-001.png",
            expansion="Base Set",
            estado='EXHIBIR',
            cantidad=1,
            juego='POKEMON'
        )

        # Paso 5 y 6: Validar persistencia básica
        self.assertIsNotNone(carta_inventario.id)
        self.assertEqual(carta_inventario.usuario.username, 'diego_test@tcgconnect.cl')

        # --- VALIDAR RESTRICCIÓN DE INTEGRIDAD (unique_together) ---
        # Con TransactionTestCase, capturar este error no romperá el flujo posterior
        with self.assertRaises(IntegrityError):
            CartaUsuario.objects.create(
                usuario=self.user,
                carta_api_id="pok-v1-001",  # Mismo ID de API
                nombre_carta="Charizard Base Set",
                imagen_url="https://api.scrydex.com/img/pok-v1-001.png",
                estado='EXHIBIR',          # Mismo Estado (Inventario)
                cantidad=2
            )

        # --- VALIDAR MUESTRA EN DIFERENTE ESTADO (Permitido) ---
        # Ahora la base de datos estará limpia y te dejará ejecutar esta consulta sin errores
        carta_wishlist = CartaUsuario.objects.create(
            usuario=self.user,
            carta_api_id="pok-v1-001",  # Mismo ID de API
            nombre_carta="Charizard Base Set",
            imagen_url="https://api.scrydex.com/img/pok-v1-001.png",
            estado='DESEADO',          # Estado Diferente (Wishlist)
            cantidad=1
        )
        self.assertIsNotNone(carta_wishlist.id)


    def test_cp02_validar_creacion_crud_inventario(self):
        print("\n PASO 1 y 2 Preparando datos válidos para la carta y el usuario propietario ===")
        # El usuario propietario ya está disponible gracias al setUp: self.user
        
        carta_api_id_test = "pok-v1-025"
        nombre_test = "Pikachu Secret Rare"
        url_imagen_test = "https://api.scrydex.com/img/pok-v1-025.png"
        expansion_test = "Crown Zenith"
        estado_test = "VENTA"
        cantidad_test = 3
        juego_test = "POKEMON"
        precio_test = 25000

        print("Ejecutando la creación de un ítem de inventario a nivel de backend...")
        # Simula la operación "Create" del CRUD ejecutada por tu controlador 'accionar_carta_view'
        nuevo_item = CartaUsuario.objects.create(
            usuario=self.user,
            carta_api_id=carta_api_id_test,
            nombre_carta=nombre_test,
            imagen_url=url_imagen_test,
            expansion=expansion_test,
            estado=estado_test,
            cantidad=cantidad_test,
            juego=juego_test,
            precio_venta=precio_test
        )
        print(f"Registro insertado temporalmente con ID primario: {nuevo_item.id}")

        print("Consultando la base local de prueba para validar persistencia de metadatos...")
        # Consultamos el registro directo desde la base de datos para comprobar que los datos no se corrompieron
        item_persistido = CartaUsuario.objects.get(id=nuevo_item.id)

        print(" Verificando que se conserven los datos principales de forma exacta...")
        # Ejecutamos las aserciones de caja blanca requeridas por la HU 7
        self.assertEqual(item_persistido.carta_api_id, carta_api_id_test)
        self.assertEqual(item_persistido.nombre_carta, nombre_test)
        self.assertEqual(item_persistido.cantidad, cantidad_test)
        self.assertEqual(item_persistido.estado, estado_test)
        self.assertEqual(item_persistido.usuario, self.user)
        self.assertEqual(item_persistido.precio_venta, precio_test)
        
        print("El ítem se guarda correctamente en la base de datos local y conserva sus datos principales.")