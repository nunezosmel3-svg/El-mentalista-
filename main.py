import os
import sys
import json
import math
import glob
import array
import gc
import pygame
from collections import deque

# Asegurar que Python trabaje en la carpeta del script actual
os.chdir(os.path.dirname(os.path.abspath(__file__)))

gc.set_threshold(50000, 20, 20)      # recolector de basura menos frecuente: evita tirones

ANCHO, ALTO = 1280, 720
FPS = 60

NOMBRE_DEFECTO = "Osmel"      # nombre del jugador si se deja vacío el campo
TOTAL_PISTAS = 12             # pistas repartidas por todos los escenarios
PISTAS_MINIMAS = 8            # pruebas necesarias para poder condenar al culpable (Ronda 9b); antes abria el interrogatorio
INTERROGATORIO_ABIERTO_DESDE = 0   # Ronda 9b: la sala de interrogatorios esta abierta desde el principio
SAVE_FILE = "savegame.json"   # archivo NUEVO: se crea solo al guardar
ALTURA_JUGADOR = 290          # altura (px) del sprite de Patrick a escala 1.0
ESCALA_PROPS = 1.5            # misma densidad de pixel que los sprites de personajes

VELOCIDADES_TEXTO = [("Lento", 0.45), ("Normal", 1.0), ("Rápido", 2.4)]

# ---------------------------------------------------------------------------
#  DATOS DEL CASO
# ---------------------------------------------------------------------------
LUGARES = {
    "oficina": "Oficina CBI",
    "pasillo_ascensores": "Pasillo de ascensores",
    "sala_investigacion": "Sala de investigación",
    "archivo": "Archivo del sótano",
    "interrogatorio": "Sala de interrogatorios",
    "biblioteca": "Biblioteca",
    "laboratorio": "Laboratorio",
    "hospital": "Hospital · habitación 102",
    "pasillo_hospital": "Hospital · pasillo",
    "esena_hospital_2": "Hospital · pediatría",
    "esena_hospital_3": "Hospital · habitación privada",
    # --- lugares nuevos ---
    "universidad": "Universidad",
    "universidad_pasillo": "Universidad · pasillo",
    "universidad_cancha": "Universidad · cancha",
    "despacho_decano": "Despacho del Decano",
}

# Zonas del mapa -> escenas que cuentan para su contador de pistas
ZONAS_MAPA = [
    ("1", "Biblioteca", ["biblioteca"]),
    ("2", "Laboratorio", ["laboratorio"]),
    ("3", "Hospital", ["hospital", "pasillo_hospital", "esena_hospital_2", "esena_hospital_3"]),
    ("4", "Edificio principal", ["oficina", "pasillo_ascensores", "sala_investigacion"]),
    # --- zonas nuevas del mapa actualizado ---
    ("6", "Universidad", ["universidad", "universidad_pasillo", "universidad_cancha"]),
    ("7", "Sótano", ["archivo"]),
    ("8", "Despacho del Decano", ["despacho_decano"]),
]

# Mapa actualizado (mapa_mundo.png, 1344x756): rotulo (x, y, w, h), zona del edificio y escena de destino
MAPA_BASE = (1344, 756)
MAPA_ZONAS = {
    "6": dict(label=(318, 120, 206, 66), edificio=(555, 30, 235, 160), destino="universidad"),
    "7": dict(label=(905, 90, 163, 63), edificio=(915, 155, 160, 80), destino="archivo"),
    "3": dict(label=(910, 238, 177, 60), edificio=(895, 300, 270, 75), destino="hospital"),
    "4": dict(label=(565, 238, 252, 50), edificio=(610, 320, 155, 95), destino="oficina"),
    "1": dict(label=(211, 262, 190, 63), edificio=(235, 350, 155, 60), destino="biblioteca"),
    "2": dict(label=(407, 543, 200, 64), edificio=(415, 465, 95, 100), destino="laboratorio"),
    "8": dict(label=(910, 547, 303, 63), edificio=(820, 455, 120, 60), destino="despacho_decano"),
}

# pos = (x, y) del suelo (pies) dentro del escenario. ally = quién reacciona primero.
CLUES = [
    dict(id="evidencia_taza", nombre="Taza «Las matemáticas también matan»", escena="biblioteca",
         pos=(1422, 540), icono="evidencia_taza", inv="evidencia_taza", importante=True, ally="cho",
         jane="Una taza abandonada en la biblioteca... y huele a almendras amargas. No fue un infarto, {nombre}.",
         reaccion="Trazas de cianuro en el borde, Jane. Dosis más que suficiente para un paro cardíaco.",
         dato_lisbon="La taza estaba lejos del despacho del decano. Alguien la movió después del crimen.",
         dato_cho="Cianuro en la taza. Actúa en minutos y simula un infarto."),
    dict(id="evidencia_notas_matematicas", nombre="Cuaderno de derivadas con carita sonriente", escena="biblioteca",
         pos=(575, 545), icono="evidencia_notas_matematicas", inv="evidencia_notas_matematicas", importante=False, ally="lisbon",
         jane="Derivadas, límites... y una carita sonriente al margen. Alguien firma sus crímenes con humor.",
         reaccion="Esa sonrisa me suena del caso Red John. Archívalo, {nombre}; no quiero que Jane lo pierda.",
         dato_lisbon="La letra coincide con apuntes de la facultad de ciencias. Es alguien del campus.",
         dato_cho="El papel tiene restos del mismo polvo que la taza: estuvieron juntos."),
    dict(id="evidencia_tubo_ensayo", nombre="Tubo de ensayo con residuo", escena="laboratorio",
         pos=(790, 560), icono="proc:tubo", inv=None, importante=True, ally="cho",
         jane="Un tubo de ensayo escondido entre las cajas. Alguien preparó algo aquí.",
         reaccion="El residuo coincide con la sustancia de la taza. Se sintetizó en este laboratorio.",
         dato_lisbon="El registro de entradas del laboratorio tiene dos horas borradas.",
         dato_cho="Compuesto sintetizado artesanalmente: la mano de un químico experto."),
    dict(id="pista_hospital_informe", nombre="Informe de ingreso alterado", escena="esena_hospital_2",
         pos=(1500, 610), icono="pista_documentos_b", inv=None, importante=True, ally="lisbon",
         jane="El informe dice una hora de muerte, la autopsia dice otra. Alguien retocó el papel.",
         reaccion="La hora no coincide con la autopsia. Quien alteró esto tenía acceso a los registros.",
         dato_lisbon="Los registros del hospital se modificaron desde un terminal interno.",
         dato_cho="La tinta del sello es más reciente que la fecha del documento."),
    dict(id="pista_hospital_vidrio", nombre="Cristales de una ampolla rota", escena="esena_hospital_3",
         pos=(1180, 615), icono="pista_vidrio", inv=None, importante=False, ally="cho",
         jane="Cristales bajo la cama. Una ampolla pequeña, rota a propósito.",
         reaccion="Mismo vidrio de laboratorio que el tubo. Alguien trajo el veneno hasta aquí.",
         dato_lisbon="La habitación privada pertenecía al decano: venía a revisarse cada semana.",
         dato_cho="Vidrio borosilicato de laboratorio, no de farmacia hospitalaria."),
    dict(id="pista_oficina_sobre", nombre="Sobre sin remitente", escena="oficina",
         pos=(640, 625), icono="pista_sobre", inv=None, importante=False, ally="lisbon",
         jane="Un sobre sin remitente junto a la marca número 3. Dentro, solo una carita sonriente.",
         reaccion="Entró al edificio sin que nadie lo viera, {nombre}. Voy a pedir las cámaras.",
         dato_lisbon="Nadie del turno de noche recuerda haber recibido este sobre.",
         dato_cho="Sin huellas en el exterior. El pegamento es de un sobre de uso universitario."),
    dict(id="pista_pasillo_cables", nombre="Panel del ascensor manipulado", escena="pasillo_ascensores",
         pos=(760, 530), icono="pista_cables", inv=None, importante=True, ally="cho",
         jane="Cables cortados y empalmados con prisa. Alguien detuvo el ascensor a propósito.",
         reaccion="El corte es limpio, de alguien que sabe de electricidad. Dejó la cabina atascada.",
         dato_lisbon="El ascensor B estuvo bloqueado justo a la hora estimada de la muerte.",
         dato_cho="Empalme profesional. Quien lo hizo sabía exactamente qué cable cortar."),
    dict(id="pista_pasillo_huellas", nombre="Huellas de zapatos con yeso", escena="pasillo_ascensores",
         pos=(1420, 640), icono="pista_huellas_a", inv=None, importante=False, ally="lisbon",
         jane="Pisadas con polvo blanco. Salen del ascensor y se dirigen a la sala de investigación.",
         reaccion="Talla grande, suela lisa. Es un zapato de vestir, no de agente. Tomo nota.",
         dato_lisbon="Las pisadas van de los ascensores a la sala de investigación. No volvieron.",
         dato_cho="Yeso de pizarra. Alguien venía de un aula con la tiza todavía en la suela."),
    # Ronda 9b: la pista del tablero de hilos rojos se cambio por otra distinta y ahora esta escondida en las cajas de evidencias.
    # (texto anterior: "Tablero con la red de conexiones": hilos rojos hacia el decano, Red John y una foto tachada del Dr. Derivada)
    dict(id="pista_investigacion_tablero", nombre="Registro de acceso al despacho", escena="sala_investigacion",
         pos=(1720, 590), icono="pista_documentos_b", inv=None, importante=True, ally="lisbon",
         jane="Pegada tras el cartel de advertencia, una hoja de registro: la noche del crimen alguien entró al despacho del decano con una tarjeta de profesor. La firma es ilegible, pero empieza por una D.",
         reaccion="¿Una D? Jane, hay muchos profesores con esa inicial. Necesito algo más sólido antes de acusar a nadie.",
         dato_lisbon="El registro marca una entrada a las 23:41, siete minutos antes de la hora de la muerte.",
         dato_cho="La tinta del registro coincide con los bolígrafos del departamento de matemáticas."),
    dict(id="evidencia_adn", nombre="Informe de ADN", escena="sala_investigacion",
         pos=(700, 590), icono="pista_adn_carpeta", inv="evidencia_adn", importante=True, ally="cho",
         jane="Un informe de ADN doblado dentro de la caja de empalmes de la pared. El resultado... es muy interesante.",
         reaccion="El ADN de la taza coincide con un empleado de la universidad. Te mando el nombre.",
         dato_lisbon="Con este ADN ya podemos pedir una orden de interrogatorio formal.",
         dato_cho="Perfil genético completo: el mismo en la taza y en el sobre del despacho."),
    dict(id="pista_archivo_expediente", nombre="Expediente del decano manipulado", escena="archivo",
         pos=(1100, 665), icono="pista_documentos_a", inv=None, importante=True, ally="lisbon",
         jane="El expediente del decano tiene páginas sustituidas. Faltan sus informes médicos reales.",
         reaccion="Quien lo cambió quería ocultar que el decano sospechaba de alguien. Bien visto, {nombre}.",
         dato_lisbon="El expediente se abrió por última vez con una tarjeta de nivel 3.",
         dato_cho="Hay huellas parciales en el borde de las hojas. Las cruzo con la base de datos."),
    dict(id="pista_archivo_tarjeta", nombre="Tarjeta de seguridad del Dr. Derivada", escena="archivo",
         pos=(2050, 540), icono="elementos:tarjeta_seguridad", inv="tarjeta_seguridad", importante=True, ally="cho",
         jane="Una tarjeta de seguridad tirada tras los archivadores. El nombre grabado: Dr. Derivada.",
         reaccion="Esta tarjeta abrió el archivo la noche del crimen. Tengo el registro exacto, Jane.",
         dato_lisbon="Con la tarjeta sumamos acceso, motivo y oportunidad. Casi lo tenemos.",
         dato_cho="El registro de la tarjeta marca las 23:48: la hora aproximada de la muerte."),
]
# --- pistas nuevas (universidad y despacho del decano); las 12 originales no se tocan ---
CLUES.extend([
    dict(id="pista_universidad_papelera", nombre="Pase de profesor roto", escena="universidad",
         pos=(1225, 580), icono="pista_papel_arrugado", inv=None, importante=False, ally="lisbon",
         jane="Un pase de acceso de profesor, partido en dos y tirado en la papelera. Alguien no quería que lo encontraran.",
         reaccion="El pase da acceso nocturno a los laboratorios. Pediré quién lo tenía asignado, {nombre}.",
         dato_lisbon="El pase estaba a nombre de un profesor del departamento de matemáticas.",
         dato_cho="Partido a mano, no por desgaste. Hay restos de tiza en los bordes."),
    dict(id="pista_universidad_pasillo_apuntes", nombre="Apuntes con la firma «D.»", escena="universidad_pasillo",
         pos=(1850, 690), icono="pista_documentos_b", inv=None, importante=True, ally="cho",
         jane="Dentro de un casillero, apuntes de cálculo con una «D.» y una carita sonriente al margen.",
         reaccion="La letra y la carita coinciden con el cuaderno de la biblioteca. Mismo autor, Jane.",
         dato_lisbon="El casillero figura vacío en el registro: alguien lo usó sin autorización.",
         dato_cho="Tinta idéntica a la del cuaderno de derivadas. Misma pluma, mismo día."),
    dict(id="pista_cancha_guante", nombre="Guante de látex con polvo blanco", escena="universidad_cancha",
         pos=(1000, 560), icono="pista_sobre", inv=None, importante=False, ally="cho",
         jane="Un guante de látex escondido en la bolsa del equipo. Huele a almendras amargas.",
         reaccion="Restos de cianuro en el látex. Preparó la taza con estos guantes puestos.",
         dato_lisbon="Nadie del equipo de baloncesto usa guantes de látex. No es suyo.",
         dato_cho="El polvo blanco es yeso de pizarra mezclado con el compuesto del laboratorio."),
    dict(id="pista_despacho_agenda", nombre="Agenda del decano", escena="despacho_decano",
         pos=(1100, 680), icono="pista_documentos_a", inv=None, importante=True, ally="lisbon",
         jane="La agenda del decano. La noche del crimen: «23:30, reunión con D.», subrayado dos veces.",
         reaccion="Una cita a las 23:30, solo una inicial. Cuadra con la hora de la tarjeta, {nombre}.",
         dato_lisbon="La reunión no figura en el calendario oficial: el decano la ocultó a propósito.",
         dato_cho="La tinta de ese renglón es distinta: añadido después, con otra pluma."),
    dict(id="pista_despacho_carta", nombre="Carta de amenaza sin firma", escena="despacho_decano",
         pos=(600, 560), icono="pista_sobre", inv=None, importante=False, ally="cho",
         jane="Entre dos libros de cálculo, una carta: «Lo que sabes te va a costar caro». Sin firma, con carita sonriente.",
         reaccion="El papel es el mismo del sobre de la oficina. Todo apunta al mismo remitente.",
         dato_lisbon="El decano guardó la carta una semana sin denunciarla. Tenía miedo.",
         dato_cho="Fibras de papel universitario y un resto de tiza en el pliegue."),
])
TOTAL_PISTAS = len(CLUES)     # recalculado: 12 originales + las nuevas
FILA_CUADERNO = 40 if len(CLUES) <= 12 else 29   # alto de fila del cuaderno segun el numero de pistas

CLUES_POR_ID = {c["id"]: c for c in CLUES}


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def wrap_text(font, text, max_w):
    """Divide un texto en líneas que caben en max_w píxeles."""
    lineas, actual = [], ""
    for palabra in text.split():
        prueba = (actual + " " + palabra).strip()
        if font.size(prueba)[0] <= max_w:
            actual = prueba
        else:
            if actual:
                lineas.append(actual)
            actual = palabra
    if actual:
        lineas.append(actual)
    return lineas or [""]


_PANEL_CACHE = {}


def draw_panel(screen, rect, fill=(20, 20, 30), border=(220, 190, 130), alpha=235, radius=10, width=3):
    rect = pygame.Rect(rect)
    clave = (rect.size, tuple(fill), alpha, radius)
    s = _PANEL_CACHE.get(clave)
    if s is None:
        if len(_PANEL_CACHE) > 60:
            _PANEL_CACHE.clear()
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        pygame.draw.rect(s, (*fill, alpha), s.get_rect(), border_radius=radius)
        _PANEL_CACHE[clave] = s
    screen.blit(s, rect.topleft)
    if width:
        pygame.draw.rect(screen, border, rect, width, border_radius=radius)


_TEXTO_CACHE = {}


def _texto_render(font, text, color):
    """Renderiza texto una sola vez y lo reutiliza (acelera mucho en moviles)."""
    k = (id(font), text, tuple(color))
    s = _TEXTO_CACHE.get(k)
    if s is None:
        if len(_TEXTO_CACHE) > 800:
            _TEXTO_CACHE.clear()
        s = font.render(text, True, color)
        _TEXTO_CACHE[k] = s
    return s


def draw_text(screen, font, text, color, pos, shadow=True, center=False, right=False):
    surf = _texto_render(font, text, color)
    x, y = pos
    if center:
        x -= surf.get_width() // 2
    elif right:
        x -= surf.get_width()
    if shadow:
        screen.blit(_texto_render(font, text, (0, 0, 0)), (x + 2, y + 2))
    screen.blit(surf, (x, y))
    return surf.get_width()


# ---------------------------------------------------------------------------
#  ASSETS
# ---------------------------------------------------------------------------
IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".bmp")


class AssetManager:
    # Carpetas donde se busca primero cada tipo de asset (las originales se conservan)
    HINT_ROOTS = {
        "cinematicas": ["output", "assets/output", "sprites"],
        "portraits": [
            "assets/01_personajes/personajes_secundarios", "01_personajes/personajes_secundarios",
            "assets/01_personajes", "01_personajes", "assets/02_aliados/poses",
            "sprites/asistente_sprites", "Screenshots/asistente_sprites", "fondos",
        ],
        "sprites": [
            "assets/04_sprites_limpios/patrick_sprites", "assets/04_sprites_limpios/lisbon_sprites",
            "assets/04_sprites_limpios/nieves_sprites", "assets/04_sprites_limpios/asistente_sprites",
            "assets/04_sprites_limpios/npc_medico",
            "sprites/patrick_sprites", "Screenshots/patrick_sprites", "sprites", "assets/sprites",
            "Screenshots/lisbon_sprites", "Screenshots/nieves_sprites", "sprites/asistente_sprites",
            "Screenshots/asistente_sprites", "npc_medico", "Screenshots/npc_medico",
            "assets/02_aliados", "assets/03_escenografia",
        ],
        "hospital": [
            "fondos/esena_hospital", "fondos/escena_hospital", "esena_hospital", "escena_hospital",
            "assets/esena_hospital", "assets/escena_hospital", "assets/03_escenografia",
        ],
        None: [
            "fondos", "01_personajes/personajes_secundarios", "01_personajes", "npc_medico",
            "assets/03_escenografia", "assets/02_aliados", "elementos", "inventory",
        ],
    }
    LIMPIAR = ("sprites", "portraits", "hospital")
    # Retratos de burbuja nuevos: el nombre antiguo sigue funcionando y apunta al archivo nuevo
    ALIAS = {"lisbon_seria": "lisbon_seria_pixel", "lisbon_pensando": "lisbon_pensando_pixel",
             "kim_cho": "kim_cho_pixel"}
    # Retratos de los personajes con sprites nuevos (los nombres antiguos siguen valiendo)
    ALIAS.update({"lisbon_seria": "lisbon_n_seria", "lisbon_pensando": "lisbon_n_pensando",
                  "kim_cho": "kim_cho_n", "doctor_serio": "derivada_n_serio", "dr_riendo": "derivada_n_riendo",
                  "secundario_nieves": "nieves_x_retrato", "secundario_profesor": "profesor_n_retrato",
                  "secundario_enfermera": "enfermera_n_retrato", "medico_frente": "medico_n_hablando", "evidencia_taza": "evidencia_taza_n"})

    def __init__(self):
        self.images = {}
        self.sprites = {}
        self.scaled_cache = {}
        self._index = None
        self.diag = []          # diagnostico (se muestra en pantalla en Android si algo falla)

    # --- índice de archivos (se construye una sola vez) ---
    def _build_index(self):
        idx = {}
        for root, dirs, files in os.walk("."):
            if "__pycache__" in root:
                continue
            for f in files:
                if not f.lower().endswith(IMG_EXT):
                    continue
                p = os.path.relpath(os.path.join(root, f), ".").replace("\\", "/")
                idx.setdefault(os.path.splitext(f)[0].lower(), []).append(p)
                idx.setdefault(f.lower(), []).append(p)
        for v in idx.values():
            v.sort()
        self._index = idx

    def find_path(self, name, folder_hint=None):
        if self._index is None:
            self._build_index()
        alias = self.ALIAS.get(os.path.splitext(name.lower())[0])
        if alias and self._index.get(alias):
            name = alias
        if os.path.isfile(name):
            return name
        key = name.lower()
        cands = self._index.get(key) or self._index.get(os.path.splitext(key)[0])
        if not cands:
            return None
        for root in self.HINT_ROOTS.get(folder_hint, self.HINT_ROOTS[None]):
            prefijo = root.strip("./").lower() + "/"
            for p in cands:
                if p.lower().startswith(prefijo):
                    return p
        return cands[0]

    # --- limpieza de fondo blanco (rápida con máscaras; con respaldo al método original) ---
    def remove_white_bg(self, surface):
        surface = surface.convert_alpha()
        width, height = surface.get_size()
        try:
            mask = pygame.mask.from_threshold(surface, (242, 242, 242, 255), (14, 14, 14, 255))
            borde = pygame.mask.Mask((width, height))
            for x in range(width):
                borde.set_at((x, 0), 1)
                borde.set_at((x, height - 1), 1)
            for y in range(height):
                borde.set_at((0, y), 1)
                borde.set_at((width - 1, y), 1)
            fondo = pygame.mask.Mask((width, height))
            for comp in mask.connected_components():
                if comp.overlap(borde, (0, 0)):
                    fondo.draw(comp, (0, 0))
            capa = fondo.to_surface(setcolor=(0, 0, 0, 0), unsetcolor=(255, 255, 255, 255))
            surface.blit(capa, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
            return surface
        except Exception:
            return self._remove_white_bg_bfs(surface)

    def _remove_white_bg_bfs(self, surface):
        width, height = surface.get_size()

        def es_fondo(x, y):
            r, g, b, a = surface.get_at((x, y))
            if a == 0:
                return False
            return min(r, g, b) >= 230 and (max(r, g, b) - min(r, g, b)) <= 25

        visitados = bytearray(width * height)
        cola = deque()

        def agregar(x, y):
            idx = y * width + x
            if not visitados[idx] and es_fondo(x, y):
                visitados[idx] = 1
                cola.append((x, y))

        for x in range(width):
            agregar(x, 0)
            agregar(x, height - 1)
        for y in range(height):
            agregar(0, y)
            agregar(width - 1, y)
        while cola:
            x, y = cola.popleft()
            surface.set_at((x, y), (0, 0, 0, 0))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < width and 0 <= ny < height:
                        agregar(nx, ny)
        return surface

    def _tiene_alfa(self, surf):
        try:
            return surf.get_at((0, 0))[3] < 250 or surf.get_at((surf.get_width() - 1, surf.get_height() - 1))[3] < 250
        except Exception:
            return False

    def load_image(self, name, size=None, clean_bg=False, folder_hint=None, pixel=False):
        cache_key = (name, size, clean_bg, folder_hint, pixel)
        if cache_key in self.images:
            return self.images[cache_key]
        found_path = self.find_path(name, folder_hint)
        if not found_path:
            if len(self.diag) < 3:
                self.diag.append("no encontrado: %s (indice=%d)" % (name, len(self._index or {})))
            return None
        try:
            surf = pygame.image.load(os.path.abspath(found_path)).convert_alpha()
            limpiar = (clean_bg or folder_hint in self.LIMPIAR) and not self._tiene_alfa(surf)
            escalar = pygame.transform.scale if pixel else pygame.transform.smoothscale
            # imágenes grandes: reducir primero y limpiar después (mucho más rápido)
            if limpiar and size and surf.get_width() * surf.get_height() > 250000:
                surf = escalar(surf, size)
                surf = self.remove_white_bg(surf)
            else:
                if limpiar:
                    surf = self.remove_white_bg(surf)
                if size:
                    surf = escalar(surf, size)
            if surf.get_width() * surf.get_height() >= 400000 and not self._tiene_alfa(surf):
                surf = surf.convert()      # fondo opaco: dibujarlo es mucho mas rapido que con alfa
            self.images[cache_key] = surf
            return surf
        except Exception as e:
            if len(self.diag) < 3:
                self.diag.append("%s: %s" % (found_path, repr(e)[:90]))
            return None

    def load_sprite(self, name, folder_hint="sprites"):
        """Sprite original (sin escalar) recortado a su contenido. Se escala con 'nearest' al dibujar."""
        key = (name, folder_hint)
        if key in self.sprites:
            return self.sprites[key]
        path = self.find_path(name, folder_hint)
        surf = None
        if path:
            try:
                s = pygame.image.load(os.path.abspath(path)).convert_alpha()
                if not self._tiene_alfa(s):
                    s = self.remove_white_bg(s)
                r = s.get_bounding_rect(min_alpha=40)
                if r.width > 4 and r.height > 4:
                    surf = s.subsurface(r).copy()
            except Exception:
                surf = None
        self.sprites[key] = surf
        return surf

    def load_sprite_fijo(self, name, folder_hint="sprites"):
        """Sprite en lienzo fijo (sin recortar): todos los frames de un set conservan su ancla (caminar estable)."""
        key = ("fijo", name, folder_hint)
        if key in self.sprites:
            return self.sprites[key]
        path = self.find_path(name, folder_hint)
        surf = None
        if path:
            try:
                surf = pygame.image.load(os.path.abspath(path)).convert_alpha()
            except Exception:
                surf = None
        self.sprites[key] = surf
        return surf

    def load_portrait(self, name, size):
        """Retrato cuadrado centrado (evita deformar imágenes anchas)."""
        key = ("portrait", name, size)
        if key in self.images:
            return self.images[key]
        base = self.load_image(name, None, folder_hint="portraits")
        if not base:
            return None
        w, h = base.get_size()
        lado = min(w, h)
        recorte = base.subsurface(pygame.Rect((w - lado) // 2, 0, lado, lado)).copy() if w != h else base
        surf = pygame.transform.smoothscale(recorte, size)
        self.images[key] = surf
        return surf

    def scaled(self, src, size, flip=False):
        key = (id(src), size, flip)
        s = self.scaled_cache.get(key)
        if s is None:
            if len(self.scaled_cache) > 1500:
                self.scaled_cache.clear()
            s = pygame.transform.scale(src, size)
            if flip:
                s = pygame.transform.flip(s, True, False)
            self.scaled_cache[key] = s
        return s


class SpriteSet:
    """Frames originales agrupados por estado. Todos se dibujan con la misma escala (misma densidad de pixel)."""

    def __init__(self, assets, estados, hint="sprites", ref=("idle", 0), fijo=False):
        self.assets = assets
        self.frames = {}
        cargar = assets.load_sprite_fijo if fijo else assets.load_sprite
        for estado, nombres in estados.items():
            lst = []
            for n in nombres:
                s = cargar(n, hint)
                if s:
                    lst.append(s)
            if lst:
                self.frames[estado] = lst
        ref_frames = self.frames.get(ref[0]) or next(iter(self.frames.values()), None)
        self.ref_h = ref_frames[min(ref[1], len(ref_frames) - 1)].get_height() if ref_frames else 1

    def tiene(self, estado):
        return estado in self.frames

    def draw(self, screen, estado, idx, x, y, altura, k=1.0, flip=False):
        frames = self.frames.get(estado) or next(iter(self.frames.values()), None)
        if not frames:
            return pygame.Rect(x, y, 0, 0)
        src = frames[int(idx) % len(frames)]
        f = altura * k / self.ref_h
        alto = max(4, int(round(src.get_height() * f / 4.0)) * 4)       # pasos de 4 px: la cache acierta siempre
        size = (max(1, int(round(src.get_width() * alto / src.get_height()))), alto)
        img = self.assets.scaled(src, size, flip)
        rect = img.get_rect(midbottom=(int(x), int(y)))
        screen.blit(img, rect)
        return rect


# ---------------------------------------------------------------------------
#  AUDIO, GUARDADO, INVENTARIO Y DIÁLOGOS
# ---------------------------------------------------------------------------
class AudioManager:
    def __init__(self):
        self.ok = False
        self.sfx = {}
        self.vol_musica = 0.5
        self.vol_sfx = 0.7
        try:
            pygame.mixer.init()
            self.ok = True
        except Exception:
            return
        self._crear_efectos()
        try:
            mp3 = glob.glob("*.mp3")
            if mp3:
                pygame.mixer.music.load(os.path.abspath(mp3[0]))
                pygame.mixer.music.set_volume(self.vol_musica)
                pygame.mixer.music.play(-1)
        except Exception:
            pass

    def _tono(self, notas):
        info = pygame.mixer.get_init()
        if not info or info[1] != -16:
            return None
        freq, _, canales = info
        datos = array.array("h")
        for f, ms in notas:
            n = int(freq * ms / 1000)
            for i in range(n):
                env = min(1.0, i / 200, (n - i) / 400)
                v = int(9000 * env * math.sin(2 * math.pi * f * i / freq)) if f else 0
                for _c in range(canales):
                    datos.append(v)
        return pygame.mixer.Sound(buffer=datos.tobytes())

    def _crear_efectos(self):
        try:
            self.sfx = {
                "pista": self._tono([(660, 90), (880, 90), (1175, 160)]),
                "puerta": self._tono([(220, 80), (160, 140)]),
                "error": self._tono([(180, 140), (140, 180)]),
                "click": self._tono([(900, 40)]),
                "ascensor": self._tono([(520, 120), (0, 60), (520, 120), (0, 60), (780, 220)]),
                "texto": self._tono([(520, 12)]),
            }
        except Exception:
            self.sfx = {}

    def play(self, nombre):
        s = self.sfx.get(nombre)
        if self.ok and s:
            s.set_volume(self.vol_sfx)
            s.play()

    def set_volumes(self, musica, sfx):
        self.vol_musica, self.vol_sfx = musica, sfx
        if self.ok:
            try:
                pygame.mixer.music.set_volume(musica)
            except Exception:
                pass


class SaveSystem:
    """Guarda nombre, opciones y progreso en savegame.json (archivo nuevo, junto a main.py)."""
    POR_DEFECTO = {
        "nombre": NOMBRE_DEFECTO,
        "opciones": {"musica": 0.5, "sfx": 0.7, "velocidad_texto": 1, "pantalla_completa": False},
        "progreso": {"partida": False, "pistas": [], "escena": "oficina", "caso_resuelto": False, "tutorial": False},
    }

    def __init__(self, path=SAVE_FILE):
        self.path = path

    def load(self):
        data = json.loads(json.dumps(self.POR_DEFECTO))
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                leido = json.load(f)
            data["nombre"] = str(leido.get("nombre", data["nombre"]))
            data["opciones"].update(leido.get("opciones", {}))
            data["progreso"].update(leido.get("progreso", {}))
        except Exception:
            pass
        return data

    def save(self, data):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass


class InventorySystem:
    def __init__(self):
        self.items = []

    def add_item(self, item_key):
        if item_key not in self.items:
            self.items.append(item_key)
            return True
        return False

    def has_item(self, item_key):
        return item_key in self.items

    def count(self):
        return len(self.items)

    def clear(self):
        self.items = []


class DialogueEngine:
    def __init__(self, engine=None):
        self.engine = engine
        self.queue = []
        self.current_dialogue = None
        self.is_active = False
        self.chars = 0.0
        self.on_end = None

    def load_sequence(self, dialogue_list, on_end=None):
        self.queue = list(dialogue_list)
        self.on_end = on_end
        self.next_line()

    def next_line(self):
        if self.queue:
            d = dict(self.queue.pop(0))
            if self.engine:
                d["text"] = self.engine.fmt(d["text"])
                d["speaker"] = self.engine.fmt(d["speaker"])
            self.current_dialogue = d
            self.is_active = True
            self.chars = 0.0
        else:
            self.current_dialogue = None
            self.is_active = False
            cb, self.on_end = self.on_end, None
            if cb:
                cb()

    def update(self, velocidad=1.0):
        if self.is_active and self.current_dialogue:
            total = len(self.current_dialogue["text"])
            if self.chars < total:
                self.chars = min(total, self.chars + velocidad)

    def avanzar(self):
        if not self.is_active:
            return
        if self.chars < len(self.current_dialogue["text"]):
            self.chars = len(self.current_dialogue["text"])
        else:
            self.next_line()

    def texto_visible(self):
        if not self.current_dialogue:
            return ""
        return self.current_dialogue["text"][:int(self.chars)]


# ---------------------------------------------------------------------------
#  ICONOS DE INTERFAZ (dibujados en código con estética pixel: lupa, teclas, ?, !, burbuja, destellos)
# ---------------------------------------------------------------------------
class UIIcons:
    def __init__(self, engine):
        self.engine = engine
        self.cache = {}

    def lupa(self, s=38):
        k = ("lupa", s)
        if k not in self.cache:
            surf = pygame.Surface((s, s), pygame.SRCALPHA)
            c = (int(s * 0.42), int(s * 0.42))
            pygame.draw.circle(surf, (255, 255, 255, 60), c, int(s * 0.3))
            pygame.draw.circle(surf, (40, 30, 20), c, int(s * 0.3) + 2, 5)
            pygame.draw.circle(surf, (255, 236, 160), c, int(s * 0.3), 3)
            pygame.draw.line(surf, (40, 30, 20), (int(s * 0.64), int(s * 0.64)), (int(s * 0.92), int(s * 0.92)), 8)
            pygame.draw.line(surf, (190, 140, 80), (int(s * 0.64), int(s * 0.64)), (int(s * 0.92), int(s * 0.92)), 4)
            self.cache[k] = surf
        return self.cache[k]

    def tecla(self, letra):
        k = ("tecla", letra)
        if k not in self.cache:
            w = max(34, 20 + 12 * len(letra))
            surf = pygame.Surface((w, 38), pygame.SRCALPHA)
            pygame.draw.rect(surf, (90, 90, 85), (0, 5, w, 33), border_radius=6)
            pygame.draw.rect(surf, (238, 238, 228), (0, 0, w, 32), border_radius=6)
            pygame.draw.rect(surf, (40, 40, 40), (0, 0, w, 32), 2, border_radius=6)
            t = self.engine.font_med.render(letra, True, (30, 30, 30))
            surf.blit(t, (w // 2 - t.get_width() // 2, 16 - t.get_height() // 2))
            self.cache[k] = surf
        return self.cache[k]

    def signo(self, ch, color):
        k = ("signo", ch, color)
        if k not in self.cache:
            surf = pygame.Surface((38, 46), pygame.SRCALPHA)
            pygame.draw.rect(surf, (250, 250, 240), (0, 0, 38, 34), border_radius=8)
            pygame.draw.polygon(surf, (250, 250, 240), [(10, 32), (20, 32), (12, 45)])
            pygame.draw.rect(surf, (30, 30, 40), (0, 0, 38, 34), 2, border_radius=8)
            t = self.engine.font_big.render(ch, True, color)
            surf.blit(t, (19 - t.get_width() // 2, 17 - t.get_height() // 2))
            self.cache[k] = surf
        return self.cache[k]

    def burbuja(self):
        k = "burbuja"
        if k not in self.cache:
            surf = pygame.Surface((46, 46), pygame.SRCALPHA)
            pygame.draw.rect(surf, (250, 250, 240), (0, 0, 46, 34), border_radius=10)
            pygame.draw.polygon(surf, (250, 250, 240), [(12, 32), (24, 32), (14, 45)])
            pygame.draw.rect(surf, (30, 30, 40), (0, 0, 46, 34), 2, border_radius=10)
            for i in range(3):
                pygame.draw.circle(surf, (50, 50, 60), (12 + i * 11, 17), 3)
            self.cache[k] = surf
        return self.cache[k]

    def candado(self):
        k = "candado"
        if k not in self.cache:
            surf = pygame.Surface((30, 36), pygame.SRCALPHA)
            pygame.draw.rect(surf, (200, 200, 205), (6, 2, 18, 18), 4, border_radius=8)
            pygame.draw.rect(surf, (230, 190, 70), (2, 15, 26, 20), border_radius=4)
            pygame.draw.rect(surf, (60, 40, 10), (2, 15, 26, 20), 2, border_radius=4)
            pygame.draw.circle(surf, (60, 40, 10), (15, 25), 3)
            self.cache[k] = surf
        return self.cache[k]

    def cartel(self, texto, ancho=None, color=(30, 60, 90)):
        k = ("cartel", texto, ancho, color)
        if k not in self.cache:
            fuente = self.engine.font_med
            tw = fuente.size(texto)[0]
            w = ancho or tw + 36
            surf = pygame.Surface((w, 40), pygame.SRCALPHA)
            pygame.draw.rect(surf, (15, 15, 20), (0, 0, w, 40), border_radius=5)
            pygame.draw.rect(surf, color, (3, 3, w - 6, 34), border_radius=4)
            pygame.draw.rect(surf, (225, 225, 215), (0, 0, w, 40), 2, border_radius=5)
            t = fuente.render(texto, True, (245, 245, 235))
            surf.blit(t, (w // 2 - t.get_width() // 2, 20 - t.get_height() // 2))
            self.cache[k] = surf
        return self.cache[k]

    def destello(self, screen, x, y, t, tam=14):
        r = tam * (0.55 + 0.45 * math.sin(t * 0.12))
        p = [(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y), (x + r * 0.28, y + r * 0.28),
             (x, y + r), (x - r * 0.28, y + r * 0.28), (x - r, y), (x - r * 0.28, y - r * 0.28)]
        pygame.draw.polygon(screen, (255, 244, 170), p)
        pygame.draw.polygon(screen, (255, 255, 255), [(x, y - r * 0.5), (x + r * 0.5, y), (x, y + r * 0.5), (x - r * 0.5, y)])

    def icono_pista(self, nombre, altura):
        """Sprite de una pista: archivo del proyecto o dibujo propio (prefijo 'proc:')."""
        k = ("pista", nombre, altura)
        if k in self.cache:
            return self.cache[k]
        a = self.engine.assets
        surf = None
        if nombre == "proc:tubo":
            surf = pygame.Surface((26, 56), pygame.SRCALPHA)
            pygame.draw.rect(surf, (220, 235, 245, 170), (6, 0, 14, 44), border_radius=3)
            pygame.draw.rect(surf, (90, 200, 120), (7, 20, 12, 24), border_bottom_left_radius=6, border_bottom_right_radius=6)
            pygame.draw.circle(surf, (90, 200, 120), (13, 44), 6)
            pygame.draw.rect(surf, (30, 40, 50), (4, 0, 18, 6), border_radius=2)
            pygame.draw.rect(surf, (255, 255, 255), (8, 8, 2, 28))
        elif nombre.startswith("elementos:"):
            surf = a.load_sprite(nombre.split(":", 1)[1], None)
        else:
            surf = a.load_sprite(nombre, "sprites") or a.load_sprite(nombre, None)
        if surf is None:
            surf = pygame.Surface((30, 30), pygame.SRCALPHA)
            pygame.draw.rect(surf, (230, 210, 120), (0, 0, 30, 30), border_radius=4)
        f = altura / surf.get_height()
        out = pygame.transform.scale(surf, (max(1, int(surf.get_width() * f)), altura))
        self.cache[k] = out
        return out


# ---------------------------------------------------------------------------
#  ESCENA BASE Y ELEMENTOS DE ESCENARIO
# ---------------------------------------------------------------------------
class Scene:
    permite_hud = False   # True en escenarios explorables (muestra HUD y cuaderno)

    def __init__(self, engine):
        self.engine = engine
        self.icono_mapa = self.engine.assets.load_image("icono_mapa", (45, 45), clean_bg=True)
        self.rect_icono_mapa = pygame.Rect(20, ALTO - 65, 45, 45)

    def draw_map_icon(self, screen):
        if self.icono_mapa:
            pygame.draw.rect(screen, (20, 20, 30), self.rect_icono_mapa, border_radius=6)
            pygame.draw.rect(screen, (220, 190, 130), self.rect_icono_mapa, 2, border_radius=6)
            screen.blit(self.icono_mapa, self.rect_icono_mapa.topleft)

    def check_map_click(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect_icono_mapa.collidepoint(event.pos):
                self.engine.change_scene("mapa")
                return True
        return False

    def on_enter(self):
        pass

    def handle_input(self, event):
        pass

    def update(self):
        pass

    def render(self, screen):
        pass


class Prop:
    """Objeto de escenografía (puertas, mobiliario...). Si bloquea, genera una colisión en el suelo."""

    def __init__(self, engine, nombre, x, y, k=ESCALA_PROPS, altura=None, flip=False):
        src = engine.assets.load_sprite(nombre, "sprites")
        self.x, self.y = x, y
        self.img = None
        if src:
            f = (altura / src.get_height()) if altura else k
            size = (max(1, int(src.get_width() * f)), max(1, int(src.get_height() * f)))
            # objetos nuevos (ob_*): al reducirlos se suavizan para que no pierdan detalle; el resto sigue en pixel-art
            reducir = nombre.startswith("ob_") and f < 0.95
            img = (pygame.transform.smoothscale if reducir else pygame.transform.scale)(src, size)
            self.img = pygame.transform.flip(img, True, False) if flip else img
        self.surf = None

    def set_surface(self, surf):
        self.img = surf

    @property
    def ancho(self):
        return self.img.get_width() if self.img else 0

    def draw(self, screen, cam):
        if self.img:
            screen.blit(self.img, (self.x - self.img.get_width() // 2 - cam, self.y - self.img.get_height()))


class ClueSpot:
    def __init__(self, engine, data):
        self.data = data
        self.id = data["id"]
        self.x, self.y = data["pos"]
        self.img = engine.icons.icono_pista(data["icono"], 52)
        self.oculta = False     # True: la pista esta dentro de un escondite y no se dibuja
        self.sutil = False      # True: sin destellos ni signos; solo se ve al acercarse

    @property
    def rect(self):
        return self.img.get_rect(midbottom=(self.x, self.y))


class Portal:
    def __init__(self, zona, destino, etiqueta, spawn=None, bloqueo=None, banner=None, sfx="puerta",
                 img=None, img_abierta=None, img_pos=None, flecha=True, flecha_dir=None):
        self.zona = pygame.Rect(zona)
        self.destino = destino
        self.etiqueta = etiqueta
        self.spawn = spawn
        self.bloqueo = bloqueo      # función(scene) -> texto si está bloqueado, o None
        self.banner = banner
        self.sfx = sfx
        self.img = img
        self.img_abierta = img_abierta
        self.img_pos = img_pos      # (x centro, y base)
        self.flecha = flecha
        self.flecha_dir = flecha_dir   # "arriba", "izq", "der" o None (comportamiento original)


def dividir_hoja_dos_estados(hoja, umbral=40):
    """Hoja con dos estados lado a lado (izquierda = cerrado, derecha = abierto) y fondo transparente.
    Devuelve (cerrado, abierto): dos Surface independientes, recortadas y con la misma base y el mismo
    centro horizontal del cuerpo cerrado, para que al abrirse el objeto no salte ni cambie de tamaño."""
    masc = pygame.mask.from_surface(hoja, umbral)
    cajas = sorted(masc.get_bounding_rects(), key=lambda r: r.x)
    tramos = []
    for r in cajas:
        if r.w * r.h < 40:
            continue
        if tramos and r.x <= tramos[-1][1]:
            tramos[-1][1] = max(tramos[-1][1], r.right)
        else:
            tramos.append([r.x, r.right])
    ancho = hoja.get_width()
    corte, mejor = ancho // 2, -1
    for a, b in zip(tramos, tramos[1:]):
        hueco, centro = b[0] - a[1], (a[1] + b[0]) // 2
        if hueco > mejor and ancho * 0.25 < centro < ancho * 0.75:
            mejor, corte = hueco, centro
    mitades = []
    for x0, x1 in ((0, corte), (corte, ancho)):
        parte = hoja.subsurface(pygame.Rect(x0, 0, x1 - x0, hoja.get_height())).copy()
        caja = parte.get_bounding_rect(umbral)
        mitades.append(parte.subsurface(caja).copy() if caja.w and caja.h else parte)
    cerrado, abierto = mitades
    cx = cerrado.get_width() // 2
    mitad = max(cx, abierto.get_width()) + 2
    alto = max(cerrado.get_height(), abierto.get_height())
    lienzos = []
    for im, ancla_x in ((cerrado, cx), (abierto, abierto.get_width() // 2)):
        lienzo = pygame.Surface((mitad * 2, alto), pygame.SRCALPHA)
        lienzo.blit(im, (mitad - ancla_x, alto - im.get_height()))
        lienzos.append(lienzo)
    return lienzos[0], lienzos[1]


class Escondite:
    """Lugar donde puede (o no) haber una pista: papelera, cajon, armario... o una zona del propio fondo.
    Con sprite usa los pares esc_<tipo>_cerrado / esc_<tipo>_abierto (assets/03_escenografia/escondites);
    si solo existe una hoja esc_<tipo>_hoja (dos estados lado a lado) la divide al cargar.
    rect_visual: sprite anclado por midbottom. rect_colision: huella en el suelo. rect_interaccion: zona
    donde se pulsa [E] (la huella ensanchada, no todo el PNG)."""

    def __init__(self, engine, nombre, zona, sprite=None, x=0, y=0, altura=None, clue=None, vacio=None, area=None, alcance=0):
        self.engine = engine
        self.nombre = nombre
        self.zona = pygame.Rect(zona)
        self.clue = clue
        self.vacio = vacio or "Nada de interés. Sigamos buscando."
        self.x, self.y = x, y
        self.img_c = self.img_a = None
        self.revisado = False
        self.frames = None            # animacion de apertura: esc_<tipo>_anim_1..N (se reproduce una vez al abrir)
        self.anim_i = 0.0
        self.y_orden = None           # si se indica, se usa para ordenar el dibujado (p. ej. objeto sobre una mesa)
        self.puzzle = None            # acertijo que hay que resolver antes de registrar el escondite
        self.puzzle_ok = False
        self.falsa = None             # id de pista falsa que contiene
        self.rect_visual = self.rect_colision = self.rect_interaccion = None
        if sprite:
            cerrado = engine.assets.load_sprite(f"esc_{sprite}_cerrado", "sprites")
            abierto = engine.assets.load_sprite(f"esc_{sprite}_abierto", "sprites")
            marcos = []
            for _i in range(1, 13):
                _fr = engine.assets.load_sprite(f"esc_{sprite}_anim_{_i}", "sprites")
                if not _fr:
                    break
                marcos.append(_fr)
            if len(marcos) >= 2:
                cerrado, abierto = marcos[0], marcos[-1]
            else:
                marcos = []
            if not cerrado:
                cerrado = engine.assets.load_sprite(f"ob_{sprite}", "sprites")      # objetos de las hojas nuevas
                abierto = None
            if not cerrado:
                hoja = engine.assets.load_image(f"esc_{sprite}_hoja", None, folder_hint="sprites")
                if hoja:
                    cerrado, abierto = dividir_hoja_dos_estados(hoja)
            if cerrado:
                f = (altura or cerrado.get_height()) / cerrado.get_height()
                tam = lambda im: (max(1, int(im.get_width() * f)), max(1, int(im.get_height() * f)))
                self.img_c = pygame.transform.scale(cerrado, tam(cerrado))      # pixel-art: sin suavizado
                self.img_a = pygame.transform.scale(abierto, tam(cerrado)) if abierto else self.img_c
                self.rect_visual = self.img_c.get_rect(midbottom=(x, y))
                if marcos:
                    self.frames = [pygame.transform.scale(m, tam(cerrado)) for m in marcos]
                    br = self.img_c.get_bounding_rect()
                    if br.w < 4:
                        br = self.img_c.get_rect()
                    ancho_base = int(br.w * 0.8)
                else:
                    ancho_base = int(self.img_c.get_width() * 0.8)
                self.rect_colision = pygame.Rect(0, 0, ancho_base, 18)
                self.rect_colision.midbottom = (x, y + 4)
                self.rect_interaccion = self.rect_colision.inflate(40, 20)
                if alcance:      # objetos sobre mesas o paredes: se alcanzan desde el suelo
                    r_ = self.rect_interaccion
                    self.rect_interaccion = pygame.Rect(r_.x, r_.y, r_.w, r_.h + alcance)
                self.zona = pygame.Rect(self.rect_interaccion)
                area = self.rect_visual.inflate(20, 20)
                if marcos:       # el lienzo de la animacion es ancho (tapas que se abren): el area util es el cuerpo
                    br = self.img_c.get_bounding_rect()
                    area = pygame.Rect(self.rect_visual.x + br.x, self.rect_visual.y + br.y, br.w, br.h).inflate(20, 20)
        self.area = pygame.Rect(area) if area else pygame.Rect(self.zona.x, self.zona.y - 140, self.zona.w, self.zona.h + 140)

    @property
    def ancho(self):
        return self.img_c.get_width() if self.img_c else 0

    def draw(self, screen, cam):
        if not self.img_c:
            return
        abierto = bool(self.clue) and self.engine.inventory.has_item(self.clue)
        if self.frames:
            objetivo = (len(self.frames) - 1) if (abierto or self.revisado) else 0
            if self.anim_i < objetivo:
                self.anim_i = min(objetivo, self.anim_i + 0.2)
            elif self.anim_i > objetivo:
                self.anim_i = max(objetivo, self.anim_i - 0.2)
            img = self.frames[min(len(self.frames) - 1, int(self.anim_i + 0.001))]
        else:
            img = self.img_a if abierto else self.img_c
        r = img.get_rect(midbottom=(int(self.x - cam), int(self.y)))
        screen.blit(img, r)


class Accion:
    """Zona interactiva con una función propia (por ejemplo, acusar en la mesa)."""

    def __init__(self, zona, etiqueta, fn):
        self.zona = pygame.Rect(zona)
        self.etiqueta = etiqueta
        self.fn = fn


class Luz:
    def __init__(self, engine, nombre, x, y, ancho, alpha=120, parpadeo=False):
        src = engine.assets.load_sprite(nombre, "sprites")
        self.x, self.y, self.alpha, self.parpadeo = x, y, alpha, parpadeo
        self.img = None
        if src:
            f = ancho / src.get_width()
            self.img = pygame.transform.scale(src, (int(ancho), int(src.get_height() * f)))

    def draw(self, screen, cam, t):
        if not self.img:
            return
        a = self.alpha if not self.parpadeo else int(self.alpha * (0.85 + 0.15 * math.sin(t * 0.07)))
        self.img.set_alpha(a)
        screen.blit(self.img, (self.x - self.img.get_width() // 2 - cam, self.y))


class WalkingNPC:
    """Aliado o NPC. Puede patrullar entre x_min y x_max o quedarse quieto con una pose."""

    def __init__(self, engine, name, sprites, x_min, x_max, y, lines=None, target_h=ALTURA_JUGADOR,
                 portrait="secundario_asistente", pose="idle", rol=None, speed=1.0):
        self.engine = engine
        self.name = name
        self.sprites = sprites
        self.x = float(x_min)
        self.x_min = float(x_min)
        self.x_max = float(x_max)
        self.y = float(y)
        self.speed = speed
        self.moving_left = False
        self.lines = list(lines or [])
        self.line_index = 0
        self.talk_count = 0
        self.target_h = target_h
        self.portrait = portrait
        self.pose = pose
        self.rol = rol                # "lisbon", "cho" o None (NPC con líneas fijas)
        self.anim_tick = 0
        self.pausa = 0
        self.visto_pistas = 0
        self.altura_dibujada = target_h
        self.frame_ticks = 9          # ticks por frame al caminar (se ajusta a la velocidad para que no "patine")
        self.idle_ticks = 40          # ticks por frame en reposo (el baloncestista driblando usa un valor menor)
        self.flip_idle = False        # orientacion en reposo

    @property
    def patrulla(self):
        return self.x_max > self.x_min

    @property
    def foot_rect(self):
        return pygame.Rect(int(self.x) - 26, int(self.y) - 12, 52, 14)

    def update(self, scene, bloqueado=False):
        self.anim_tick += 1
        if self.pausa > 0:
            self.pausa -= 1
            return
        if bloqueado or not self.patrulla:
            return
        paso = self.speed
        nx = self.x - paso if self.moving_left else self.x + paso
        if nx <= self.x_min:
            nx, self.moving_left = self.x_min, False
        elif nx >= self.x_max:
            nx, self.moving_left = self.x_max, True
        # no atraviesa al jugador
        prueba = pygame.Rect(int(nx) - 26, int(self.y) - 12, 52, 14)
        if prueba.colliderect(pygame.Rect(int(scene.player_x) - 26, int(scene.player_y) - 12, 52, 14)):
            self.moving_left = not self.moving_left
            return
        self.x = nx

    def tiene_novedad(self):
        n = self.engine.inventory.count()
        return self.rol is not None and n > self.visto_pistas

    def draw(self, screen, cam, scene):
        k = scene.persp(self.y)
        moviendo = self.patrulla and self.pausa == 0 and not self.engine.bloqueado()
        if moviendo:
            estado = "izq" if self.moving_left else "der"
            flip = False
            if not self.sprites.tiene(estado):
                estado, flip = "der", self.moving_left
            idx = self.anim_tick // self.frame_ticks
        else:
            estado, flip, idx = self.pose, self.flip_idle, self.anim_tick // self.idle_ticks
            if self.pausa > 0:         # te mira cuando le hablas
                flip = scene.player_x < self.x - 6
        dlg = self.engine.dialogue
        if dlg.is_active and dlg.current_dialogue and dlg.current_dialogue.get("speaker", "") == self.name \
                and self.sprites.tiene("habla"):
            estado = "burla" if (self.talk_count % 2 == 0 and self.sprites.tiene("burla")) else "habla"
            flip, idx = scene.player_x < self.x - 6, self.anim_tick // 8
        scene.draw_shadow(screen, self.x - cam, self.y, k)
        rect = self.sprites.draw(screen, estado, idx, self.x - cam, self.y, self.target_h, k, flip)
        self.altura_dibujada = rect.height

    def interact(self, player_rect):
        """Compatibilidad con el prototipo: devuelve la siguiente línea si el jugador está cerca."""
        if player_rect.inflate(160, 100).colliderect(self.foot_rect):
            text = self.lines[self.line_index % len(self.lines)]
            self.line_index += 1
            return text
        return None


def crear_fondo_ajustado(engine, nombre, stretch=1.0, espejo=1, alternos=None, zoom=1.0):
    """Escala el fondo a la altura de pantalla; stretch ensancha y espejo repite en espejo (escenarios más amplios)."""
    raw = engine.assets.load_image(nombre, None)
    if not raw:
        for alt in (alternos or []):
            raw = engine.assets.load_image(alt, None)
            if raw:
                break
    if not raw:
        return None, ANCHO * 2
    rw, rh = raw.get_size()
    w = int(rw * (ALTO / rh) * stretch * zoom)
    if zoom != 1.0:        # Ronda 9c: fondo ampliado (zoom>1): se escala y se recorta por arriba, el suelo queda abajo
        hz = int(ALTO * zoom)
        base = pygame.transform.smoothscale(raw, (w, hz)).subsurface((0, hz - ALTO, w, ALTO)).copy()
    else:
        base = pygame.transform.smoothscale(raw, (w, ALTO))
    try:
        if not engine.assets._tiene_alfa(base):
            base = base.convert()
    except Exception:
        pass
    if espejo <= 1:
        return base, w
    total = pygame.Surface((w * espejo, ALTO))
    for i in range(espejo):
        total.blit(base if i % 2 == 0 else pygame.transform.flip(base, True, False), (i * w, 0))
    return total, w * espejo


# ---------------------------------------------------------------------------
#  ACERTIJOS Y MINIJUEGOS (capas modales que se abren sobre la escena actual)
# ---------------------------------------------------------------------------
class Overlay:
    """Capa modal: recibe los eventos, se actualiza y se dibuja encima de la escena. Al terminar llama a al_cerrar(ok)."""

    def __init__(self, engine, al_cerrar=None):
        self.engine = engine
        self.al_cerrar = al_cerrar
        self.t = 0
        self.terminado = False
        self.ok = False

    def cerrar(self, ok=False):
        self.terminado = True
        self.ok = ok

    def handle(self, event):
        pass

    def update(self):
        self.t += 1

    def draw(self, screen):
        pass


def _boton(screen, engine, rect, texto, activo=True, color=(60, 90, 130)):
    fondo = color if activo else (60, 60, 66)
    pygame.draw.rect(screen, fondo, rect, border_radius=8)
    pygame.draw.rect(screen, (230, 200, 130) if activo else (110, 110, 116), rect, 2, border_radius=8)
    draw_text(screen, engine.font_med, texto, (255, 255, 255) if activo else (160, 160, 165),
              (rect.centerx, rect.centery - 12), center=True)


def _engranaje(screen, cx, cy, r, color, ang=0.0):
    n = max(8, int(r / 4))
    pts = []
    for i in range(n * 2):
        a = ang + math.pi * i / n
        rr = r if (i % 2 == 0) else r * 0.80
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    pygame.draw.polygon(screen, color, pts)
    pygame.draw.polygon(screen, (40, 28, 16), pts, 2)
    pygame.draw.circle(screen, (70, 50, 30), (int(cx), int(cy)), max(4, int(r * 0.28)))
    pygame.draw.circle(screen, (30, 20, 10), (int(cx), int(cy)), max(4, int(r * 0.28)), 2)


PUZZLES = {
    "caja_fuerte": dict(tipo="ruedas", titulo="Caja fuerte del decano", alfabeto="0123456789", clave="2348",
                        spr=("puz_caja_1", "puz_caja_4"),
                        pista="Cuatro cifras. Recuerda la hora (HHMM) a la que se paró el reloj de pie del despacho."),
    "criptex": dict(tipo="ruedas", titulo="Criptex de los libros antiguos", alfabeto="ABCDEFGHIJKLMNOPQRSTUVWXYZ", clave="MATAN",
                    spr=("puz_cripto_1", "puz_cripto_4"),
                    pista="Cinco letras. Piensa en lo que decía la taza de la mesita: «Las matemáticas también…»"),
    "fusibles": dict(tipo="fusibles", titulo="Caja de fusibles", orden=["rojo", "azul", "amarillo", "verde"],
                     spr=("puz_fus_1", "puz_fus_3"),
                     pista="El esquema pegado en la tapa dice: rojo → azul → amarillo → verde. Coloca cada fusible en su casilla."),
    "llaves": dict(tipo="simbolos", titulo="Cerradura de tres símbolos", orden=["estrella", "triangulo", "circulo"],
                   spr=("puz_llaves_1", "puz_llaves_3"),
                   pista="La enfermera lo comentó: primero la estrella, después el triángulo y por último el círculo."),
    "engranajes": dict(tipo="engranajes", titulo="Mecanismo de engranajes", tamanos=[3, 1, 2, 1],
                       spr=("puz_engr_1", "puz_engr_3"),
                       pista="Elige un engranaje de abajo y colócalo en la espiga del tamaño que le corresponde."),
}

FALSAS = {
    "falsa_reloj": dict(nombre="Reloj de bolsillo detenido",
                        jane="Un reloj de bolsillo parado a las diez y diez. Elegante, pero no es la hora del crimen.",
                        aliado=("Teresa Lisbon", "lisbon_seria", "Pertenece a un coleccionista que lo olvidó años atrás, {nombre}. No encaja con nada.")),
    "falsa_llave": dict(nombre="Llave equivocada (SÓTANO #104)",
                        jane="Una llave con la etiqueta «SÓTANO #104». Qué raro: esa puerta es un trastero vacío.",
                        aliado=("Kim Cho", "kim_cho", "Probé la llave en la puerta 104. Solo guarda material de limpieza. Pista falsa.")),
    "falsa_carta": dict(nombre="Carta manchada",
                        jane="Una carta empapada de café, con un sello de cera. Es correspondencia vieja, nada que ver.",
                        aliado=("Teresa Lisbon", "lisbon_seria", "Es de hace diez años y va dirigida a otro profesor. Descartada, {nombre}.")),
    "falsa_labios": dict(nombre="Pintalabios y pañuelo",
                         jane="Un pintalabios rojo y un pañuelo con un beso. Romántico... y totalmente irrelevante.",
                         aliado=("Kim Cho", "kim_cho", "La marca de labios es de una alumna que ya declaró. No tiene relación con el caso.")),
    "falsa_huella": dict(nombre="Huella de bota #04",
                         jane="Una huella de bota en el barro, con etiqueta #04. Qué conveniente que alguien la dejara aquí.",
                         aliado=("Teresa Lisbon", "lisbon_seria", "Es un molde de prácticas del curso de criminalística. Hay que saber distinguirlas, {nombre}.")),
}


class PuzzleOverlay(Overlay):
    """Acertijos con ratón/toque. Tipos: ruedas (cifras/letras), fusibles, simbolos, engranajes."""

    def __init__(self, engine, clave, al_cerrar):
        super().__init__(engine, al_cerrar)
        self.cfg = PUZZLES[clave]
        self.tipo = self.cfg["tipo"]
        self.panel = pygame.Rect(120, 50, 1040, 620)
        self.rect_cerrar = pygame.Rect(self.panel.right - 150, self.panel.y + 14, 130, 40)
        self.msg, self.msg_t = "", 0
        self.resuelto_t = 0
        self.botones = []
        self._spr = {}
        getattr(self, "_ini_" + self.tipo)()

    # --- utilidades ---
    def _sprite(self, nombre, alto=None, ancho=None):
        k = (nombre, alto, ancho)
        if k not in self._spr:
            im = self.engine.assets.load_sprite(nombre, "sprites")
            if im and alto:
                im = pygame.transform.scale(im, (max(1, int(im.get_width() * alto / im.get_height())), alto))
            elif im and ancho:
                im = pygame.transform.scale(im, (ancho, max(1, int(im.get_height() * ancho / im.get_width()))))
            self._spr[k] = im
        return self._spr[k]

    def _aviso(self, texto, t=90):
        self.msg, self.msg_t = texto, t

    def _resolver(self):
        self.resuelto_t = 70
        self.engine.sfx("pista")

    def _pista_texto(self):
        c = self.cfg
        return c["pista"]

    # --- ruedas ---
    def _ini_ruedas(self):
        self.alf = self.cfg["alfabeto"]
        self.rueda = [0] * len(self.cfg["clave"])

    def _ruedas_geom(self):
        n = len(self.rueda)
        ancho, sep = 96, 24
        x0 = self.panel.centerx - (n * ancho + (n - 1) * sep) // 2
        y = self.panel.y + 290
        return [(pygame.Rect(x0 + i * (ancho + sep), y, ancho, 90),
                 pygame.Rect(x0 + i * (ancho + sep), y - 58, ancho, 48),
                 pygame.Rect(x0 + i * (ancho + sep), y + 100, ancho, 48)) for i in range(n)]

    def _ruedas_click(self, pos):
        for i, (_c, arr, aba) in enumerate(self._ruedas_geom()):
            if arr.collidepoint(pos):
                self.rueda[i] = (self.rueda[i] + 1) % len(self.alf)
                self.engine.sfx("click")
                return True
            if aba.collidepoint(pos):
                self.rueda[i] = (self.rueda[i] - 1) % len(self.alf)
                self.engine.sfx("click")
                return True
        if self._rect_abrir().collidepoint(pos):
            self._ruedas_comprobar()
            return True
        return False

    def _rect_abrir(self):
        return pygame.Rect(self.panel.centerx - 110, self.panel.bottom - 62, 220, 48)

    def _ruedas_comprobar(self):
        if "".join(self.alf[i] for i in self.rueda) == self.cfg["clave"]:
            self._resolver()
        else:
            self.engine.sfx("error")
            self._aviso("No cede. La combinación no es correcta.")

    # --- fusibles ---
    COLORES_FUS = {"rojo": (220, 60, 50), "azul": (70, 110, 230), "amarillo": (240, 210, 60), "verde": (70, 200, 100)}

    def _ini_fusibles(self):
        self.ranuras = [None] * 4

    def _fus_geom(self):
        ranuras = [pygame.Rect(self.panel.x + 330 + i * 150, self.panel.y + 250, 110, 150) for i in range(4)]
        sacos = [pygame.Rect(self.panel.x + 330 + i * 150, self.panel.y + 400, 110, 40) for i in range(4)]
        return ranuras, sacos

    def _fus_click(self, pos):
        ranuras, _s = self._fus_geom()
        for i, r in enumerate(ranuras):
            if r.collidepoint(pos):
                orden = [None] + list(self.COLORES_FUS.keys())
                self.ranuras[i] = orden[(orden.index(self.ranuras[i]) + 1) % len(orden)]
                self.engine.sfx("click")
                return True
        if self._rect_abrir().collidepoint(pos):
            if self.ranuras == self.cfg["orden"]:
                self._resolver()
            else:
                self.engine.sfx("error")
                self._aviso("Chispazo. El circuito no se cierra: revisa el orden del esquema.")
            return True
        return False

    # --- simbolos ---
    def _ini_simbolos(self):
        self.entrada = []

    def _sim_geom(self):
        return {s: pygame.Rect(self.panel.centerx - 255 + i * 180, self.panel.y + 250, 150, 150)
                for i, s in enumerate(["triangulo", "estrella", "circulo"])}

    def _sim_click(self, pos):
        for s, r in self._sim_geom().items():
            if r.collidepoint(pos):
                self.entrada.append(s)
                self.engine.sfx("click")
                n = len(self.entrada)
                if self.entrada[-1] != self.cfg["orden"][n - 1]:
                    self.entrada = []
                    self.engine.sfx("error")
                    self._aviso("Clac. El mecanismo se reinicia: el orden no es ese.")
                elif n == len(self.cfg["orden"]):
                    self._resolver()
                return True
        return False

    # --- engranajes ---
    def _ini_engranajes(self):
        self.huecos = [None] * 4           # que engranaje (indice) hay en cada espiga
        self.sel = None
        self.piezas = [3, 1, 2, 1]         # tamanos de las piezas sueltas (1 peq, 2 med, 3 grande)
        self.colocadas = [False] * 4

    def _eng_geom(self):
        sp = self.panel
        huecos = [(sp.x + 380, sp.y + 140), (sp.x + 580, sp.y + 125), (sp.x + 720, sp.y + 205), (sp.x + 490, sp.y + 225)]
        piezas = [(sp.x + 330 + i * 140, sp.y + 385) for i in range(4)]
        return huecos, piezas

    RADIO = {1: 26, 2: 40, 3: 56}

    def _eng_click(self, pos):
        huecos, piezas = self._eng_geom()
        for i, (cx, cy) in enumerate(piezas):
            if not self.colocadas[i] and math.hypot(pos[0] - cx, pos[1] - cy) < self.RADIO[self.piezas[i]] + 8:
                self.sel = None if self.sel == i else i
                self.engine.sfx("click")
                return True
        for j, (cx, cy) in enumerate(huecos):
            r = self.RADIO[self.cfg["tamanos"][j]]
            if math.hypot(pos[0] - cx, pos[1] - cy) < r + 8:
                if self.huecos[j] is not None:             # devolver la pieza
                    self.colocadas[self.huecos[j]] = False
                    self.huecos[j] = None
                    return True
                if self.sel is None:
                    self._aviso("Elige primero un engranaje de abajo.", 60)
                    return True
                if self.piezas[self.sel] == self.cfg["tamanos"][j]:
                    self.huecos[j] = self.sel
                    self.colocadas[self.sel] = True
                    self.sel = None
                    self.engine.sfx("click")
                    if all(h is not None for h in self.huecos):
                        self._resolver()
                else:
                    self.engine.sfx("error")
                    self._aviso("No encaja: ese engranaje es de otro tamaño.", 70)
                return True
        return False

    # --- entrada ---
    def handle(self, event):
        if self.resuelto_t > 0:
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.cerrar(False)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER) and self.tipo == "ruedas":
                self._ruedas_comprobar()
            return
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect_cerrar.collidepoint(event.pos):
                self.cerrar(False)
                return
            getattr(self, {"ruedas": "_ruedas_click", "fusibles": "_fus_click", "simbolos": "_sim_click",
                           "engranajes": "_eng_click"}[self.tipo])(event.pos)

    def update(self):
        self.t += 1
        if self.msg_t > 0:
            self.msg_t -= 1
        if self.resuelto_t > 0:
            self.resuelto_t -= 1
            if self.resuelto_t == 0:
                self.cerrar(True)

    # --- dibujo ---
    def draw(self, screen):
        e = self.engine
        sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 170))
        screen.blit(sombra, (0, 0))
        draw_panel(screen, self.panel, (24, 22, 30), (220, 190, 130), 245, 14, 3)
        draw_text(screen, e.font_big, self.cfg["titulo"], (250, 214, 120), (self.panel.x + 30, self.panel.y + 14))
        _boton(screen, e, self.rect_cerrar, "Cerrar", True, (110, 60, 60))
        resuelto = self.resuelto_t > 0
        ancha = "cripto" in self.cfg["spr"][0]
        sp = self._sprite(self.cfg["spr"][1 if resuelto else 0], alto=None if ancha else 150, ancho=330 if ancha else None)
        if sp and self.tipo != "engranajes":
            screen.blit(sp, sp.get_rect(center=(self.panel.centerx, self.panel.y + 150)))
        getattr(self, "_dib_" + self.tipo)(screen, resuelto)
        if self.tipo == "engranajes" and resuelto:
            sp = self._sprite(self.cfg["spr"][1], alto=250)
            if sp:
                screen.blit(sp, sp.get_rect(center=(self.panel.centerx, self.panel.y + 190)))
        # pista y mensajes
        y = self.panel.bottom - 172
        for l in wrap_text(e.font_small, "Pista: " + self._pista_texto(), self.panel.w - 80)[:3]:
            draw_text(screen, e.font_small, l, (190, 200, 220), (self.panel.x + 40, y), shadow=False)
            y += 22
        if resuelto:
            draw_text(screen, e.font_med, "¡Resuelto!", (140, 240, 160), (self.panel.centerx, self.panel.bottom - 100), center=True)
        elif self.msg_t > 0:
            draw_text(screen, e.font_med, self.msg, (255, 170, 150), (self.panel.centerx, self.panel.bottom - 100), center=True)

    def _dib_ruedas(self, screen, resuelto):
        e = self.engine
        for i, (cuadro, arr, aba) in enumerate(self._ruedas_geom()):
            pygame.draw.rect(screen, (235, 225, 190), cuadro, border_radius=8)
            pygame.draw.rect(screen, (90, 70, 40), cuadro, 3, border_radius=8)
            draw_text(screen, e.font_title, self.alf[self.rueda[i]], (40, 30, 20), (cuadro.centerx, cuadro.y + 6), shadow=False, center=True)
            for r, arriba in ((arr, True), (aba, False)):
                pygame.draw.rect(screen, (60, 90, 130), r, border_radius=8)
                pygame.draw.rect(screen, (230, 200, 130), r, 2, border_radius=8)
                c = r.center
                pts = [(c[0], c[1] - 10), (c[0] - 16, c[1] + 8), (c[0] + 16, c[1] + 8)] if arriba else \
                      [(c[0], c[1] + 10), (c[0] - 16, c[1] - 8), (c[0] + 16, c[1] - 8)]
                pygame.draw.polygon(screen, (255, 255, 255), pts)
        _boton(screen, e, self._rect_abrir(), "Abrir", not resuelto)

    def _dib_fusibles(self, screen, resuelto):
        e = self.engine
        ranuras, sacos = self._fus_geom()
        for i, r in enumerate(ranuras):
            pygame.draw.rect(screen, (50, 56, 66), r, border_radius=8)
            pygame.draw.rect(screen, (150, 160, 175), r, 3, border_radius=8)
            c = self.ranuras[i]
            if c:
                f = pygame.Rect(r.x + 30, r.y + 18, 50, 114)
                pygame.draw.rect(screen, self.COLORES_FUS[c], f, border_radius=10)
                pygame.draw.rect(screen, (255, 255, 255), f, 2, border_radius=10)
            else:
                draw_text(screen, e.font_small, "vacío", (140, 145, 155), (r.centerx, r.centery - 10), center=True)
            draw_text(screen, e.font_small, str(i + 1), (230, 210, 150), (r.centerx, r.y - 24), center=True)
        draw_text(screen, e.font_small, "Pulsa una casilla para cambiar de color de fusible", (190, 200, 220),
                  (self.panel.centerx, ranuras[0].bottom + 12), center=True)
        _boton(screen, e, self._rect_abrir(), "Cerrar circuito", not resuelto)

    def _dib_simbolos(self, screen, resuelto):
        e = self.engine
        for s, r in self._sim_geom().items():
            pygame.draw.rect(screen, (150, 110, 50), r, border_radius=14)
            pygame.draw.rect(screen, (240, 210, 130), r, 4, border_radius=14)
            c, k = r.center, 46
            if s == "triangulo":
                pygame.draw.polygon(screen, (40, 28, 14), [(c[0], c[1] - k), (c[0] - k, c[1] + k * 0.8), (c[0] + k, c[1] + k * 0.8)])
            elif s == "circulo":
                pygame.draw.circle(screen, (40, 28, 14), c, k)
            else:
                pts = []
                for i in range(10):
                    a = -math.pi / 2 + i * math.pi / 5
                    rr = k * (1.1 if i % 2 == 0 else 0.46)
                    pts.append((c[0] + math.cos(a) * rr, c[1] + math.sin(a) * rr))
                pygame.draw.polygon(screen, (40, 28, 14), pts)
        draw_text(screen, e.font_small, f"Pulsados: {len(self.entrada)}/{len(self.cfg['orden'])}", (190, 200, 220),
                  (self.panel.centerx, self.panel.y + 415), center=True)

    def _dib_engranajes(self, screen, resuelto):
        e = self.engine
        huecos, piezas = self._eng_geom()
        tablero = pygame.Rect(self.panel.x + 250, self.panel.y + 60, 580, 260)
        pygame.draw.rect(screen, (120, 80, 40), tablero, border_radius=12)
        pygame.draw.rect(screen, (220, 180, 90), tablero, 4, border_radius=12)
        for j, (cx, cy) in enumerate(huecos):
            r = self.RADIO[self.cfg["tamanos"][j]]
            if self.huecos[j] is None:
                pygame.draw.circle(screen, (70, 46, 24), (cx, cy), r)
                pygame.draw.circle(screen, (30, 20, 10), (cx, cy), r, 3)
            else:
                _engranaje(screen, cx, cy, r, (225, 180, 70), self.t * 0.02 * (1 if j % 2 == 0 else -1))
        for i, (cx, cy) in enumerate(piezas):
            if self.colocadas[i]:
                continue
            r = self.RADIO[self.piezas[i]]
            col = (225, 180, 70) if self.sel != i else (255, 240, 140)
            _engranaje(screen, cx, cy, r, col)
            if self.sel == i:
                pygame.draw.circle(screen, (255, 255, 255), (cx, cy), r + 8, 2)


class BasketOverlay(Overlay):
    """Reto de tiros libres: 5 tiros cada uno. Se pulsa (clic / [E] / espacio) cuando el indicador pasa por la zona verde."""

    TIROS = 5
    HOOP = (1010, 250)

    def __init__(self, engine, al_cerrar):
        super().__init__(engine, al_cerrar)
        import random as _r
        self.rnd = _r.Random()
        a = engine.assets
        self.fondo = a.load_image("esena_universidad_cancha", (ANCHO, ALTO))
        self.puntos = {"p": 0, "r": 0}
        self.n = {"p": 0, "r": 0}
        self.turno = "p"
        self.fase = "intro"          # intro, apuntar, tiro, vuelo, resultado, fin
        self.t_fase = 0
        self.pos = 0.0
        self.dir = 1
        self.zona_c, self.zona_w = 0.5, 0.26
        self.tiro_ok = False
        self.texto = "¡Tiros libres! Cinco cada uno. Gana quien más canastas meta."
        self.sx, self.suelo = 380, 650
        self.bola = None
        self.fr_p = self._cargar("bask_pat", range(1, 12), 0.72)
        self.fr_r = self._cargar("bask_riv", range(1, 13), 0.75)
        self.dr_p = self._cargar("bask_pat_dr", range(1, 13), 0.72, margen0=True)      # driblando (Patrick)
        self.dr_r = self._cargar("bask_riv_dr", range(1, 13), 0.75, margen0=True)      # driblando (rival)
        self.seqs = {"p": [0, 0, 1, 1, 2, 3, 4, 5, 6, 6, 7, 8, 9, 10],            # indices en la lista de frames del tirador
                     "r": [0, 0, 1, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11]}
        self.seq = self.seqs["p"]
        self.rel = {"p": 6, "r": 5}          # fotograma en el que el balon sale de las manos
        self.soltado = False
        self.seq_t = 0
        self.rect_cerrar = pygame.Rect(ANCHO - 170, 16, 140, 40)

    def _cargar(self, pref, ids, f, margen0=False):
        res = []
        margen = 0 if margen0 else None
        for i in ids:
            im = self.engine.assets.load_sprite_fijo(f"{pref}_{i}", "sprites")      # lienzo fijo: en el salto los pies suben
            if im:
                if margen is None:       # el suelo se toma del primer fotograma
                    margen = int((im.get_height() - im.get_bounding_rect().bottom) * f)
                im = pygame.transform.smoothscale(im, (max(1, int(im.get_width() * f)), max(1, int(im.get_height() * f))))
                res.append((im, margen))
        return res

    def _cambiar(self, fase):
        self.fase, self.t_fase = fase, 0

    def _siguiente(self):
        p, r = self.n["p"], self.n["r"]
        if p >= self.TIROS and p == r and self.puntos["p"] != self.puntos["r"]:
            self.ok = self.puntos["p"] > self.puntos["r"]
            self._cambiar("fin")
            return
        self.turno = "r" if self.turno == "p" else "p"
        if self.turno == "p":
            self.zona_c = self.rnd.uniform(0.35, 0.65)
        self._empezar_turno()

    def _empezar_turno(self):
        if self.turno == "p":
            self.texto = f"Tu tiro {self.n['p'] + 1}. Pulsa cuando el indicador esté en la zona verde."
            self.pos, self.dir = 0.0, 1
            self._cambiar("apuntar")
        else:
            self.texto = "Turno del rival..."
            self.tiro_ok = self.rnd.random() < 0.42
            self.seq_t = 0
            self.soltado = False
            self.seq = self.seqs["r"]
            self._cambiar("tiro")

    def _lanzar(self):
        """Patrick suelta el balon: acierta si el indicador esta dentro de la zona."""
        self.tiro_ok = abs(self.pos - self.zona_c) <= self.zona_w / 2
        self.seq_t = 0
        self.soltado = False
        self.seq = self.seqs["p"]
        self._cambiar("tiro")

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.cerrar(False)
            elif event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                self._accion()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect_cerrar.collidepoint(event.pos):
                self.cerrar(False)
            else:
                self._accion()

    def _accion(self):
        if self.fase == "intro":
            self.turno = "p"
            self.zona_c = self.rnd.uniform(0.35, 0.65)
            self._empezar_turno()
        elif self.fase == "apuntar":
            self._lanzar()
        elif self.fase == "fin" and self.t_fase > 20:
            self.cerrar(self.ok)

    def update(self):
        self.t += 1
        self.t_fase += 1
        if self.fase == "apuntar":
            self.pos += 0.017 * self.dir
            if self.pos >= 1.0:
                self.pos, self.dir = 1.0, -1
            elif self.pos <= 0.0:
                self.pos, self.dir = 0.0, 1
        elif self.fase == "tiro":
            self.seq_t += 1
            paso = self.seq_t // 4
            if not self.soltado and self.seq[min(paso, len(self.seq) - 1)] >= self.rel[self.turno]:       # el balon sale de las manos
                self.soltado = True
                self.bola = {"u": 0.0, "ok": self.tiro_ok, "t": 0}
            if self.bola is not None:
                self.bola["u"] = min(1.0, self.bola["u"] + 0.03)
                if self.bola["u"] >= 1.0:
                    self.bola["t"] += 1
            if self.bola is not None and self.bola["t"] > 40:
                quien = self.turno
                self.n[quien] += 1
                if self.tiro_ok:
                    self.puntos[quien] += 1
                self.texto = "¡Canasta!" if self.tiro_ok else "Falló..."
                self.engine.sfx("pista" if self.tiro_ok and quien == "p" else "click")
                self.bola = None
                self._cambiar("resultado")
        elif self.fase == "resultado" and self.t_fase > 55:
            self._siguiente()

    def _frame(self):
        fr = self.fr_p if self.turno == "p" else self.fr_r
        if not fr:
            return None, 0
        if self.fase == "tiro":
            i = self.seq[min(self.seq_t // 4, len(self.seq) - 1)]
        elif self.fase in ("apuntar", "intro"):
            i = 0
        else:
            i = len(fr) - 1
        return fr[min(i, len(fr) - 1)]

    def _pos_bola(self):
        b = self.bola
        hx, hy = self.HOOP
        x0, y0 = self.sx + 45, self.suelo - (310 if self.turno == "p" else 390)
        u = b["u"]
        if u < 1.0:
            return (x0 + (hx - x0) * u, y0 + (hy - y0) * u - 4 * 170 * u * (1 - u))
        k = b["t"]
        if b["ok"]:
            return (hx, hy + min(k, 30) * 3.2)
        return (hx + k * 3.0, hy - 40 * math.sin(min(k, 20) / 20 * math.pi) + max(0, k - 10) * 5.5)

    def draw(self, screen):
        e = self.engine
        if self.fondo:
            screen.blit(self.fondo, (0, 0))
        sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 120))
        screen.blit(sombra, (0, 0))
        hx, hy = self.HOOP
        pygame.draw.rect(screen, (235, 235, 240), (hx + 12, hy - 130, 14, 160), border_radius=3)         # poste y tablero
        pygame.draw.rect(screen, (245, 245, 250), (hx + 4, hy - 120, 22, 110), border_radius=3)
        pygame.draw.rect(screen, (200, 60, 50), (hx + 8, hy - 70, 14, 38), 2)
        for k in range(-3, 4):                                                                          # red
            pygame.draw.line(screen, (235, 235, 235), (hx - 34 + k * 10, hy + 2), (hx - 26 + k * 6, hy + 40), 2)
        pygame.draw.ellipse(screen, (240, 110, 30), (hx - 36, hy - 8, 72, 16), 4)
        # jugador
        espera = self.dr_r if self.turno == "p" else self.dr_p          # el que no tira, driblando a un lado
        if espera:
            ie, me = espera[(self.t // 5) % len(espera)]
            screen.blit(ie, ie.get_rect(midbottom=(self.sx - 230, self.suelo + me)))
        if self.fase == "intro":
            fr = self.dr_p
            img, margen = fr[(self.t // 5) % len(fr)] if fr else (None, 0)
        else:
            img, margen = self._frame()
        if img:
            screen.blit(img, img.get_rect(midbottom=(self.sx, self.suelo + margen)))
        if self.bola is not None:
            bx, by = self._pos_bola()
            pygame.draw.circle(screen, (225, 105, 35), (int(bx), int(by)), 17)
            pygame.draw.circle(screen, (60, 30, 15), (int(bx), int(by)), 17, 2)
            pygame.draw.line(screen, (60, 30, 15), (int(bx) - 17, int(by)), (int(bx) + 17, int(by)), 2)
            pygame.draw.arc(screen, (60, 30, 15), (int(bx) - 9, int(by) - 17, 18, 34), 0, math.pi * 2, 2)
        # marcador
        draw_panel(screen, pygame.Rect(30, 16, 520, 84), (20, 20, 30), (220, 190, 130), 235, 10, 3)
        draw_text(screen, e.font_big, f"Patrick {self.puntos['p']}  -  {self.puntos['r']} Rival", (255, 255, 255), (50, 24))
        draw_text(screen, e.font_small, f"Tiros: Patrick {self.n['p']}/{self.TIROS}   Rival {self.n['r']}/{self.TIROS}",
                  (200, 210, 230), (50, 66))
        _boton(screen, e, self.rect_cerrar, "Salir", True, (110, 60, 60))
        # barra
        if self.fase in ("apuntar", "tiro", "intro") and self.turno == "p":
            barra = pygame.Rect(390, 118, 500, 30)
            pygame.draw.rect(screen, (30, 30, 40), barra, border_radius=8)
            zx = barra.x + int((self.zona_c - self.zona_w / 2) * barra.w)
            pygame.draw.rect(screen, (70, 200, 100), (zx, barra.y, int(self.zona_w * barra.w), barra.h), border_radius=6)
            pygame.draw.rect(screen, (230, 200, 130), barra, 2, border_radius=8)
            px = barra.x + int(self.pos * barra.w)
            pygame.draw.rect(screen, (255, 255, 255), (px - 4, barra.y - 8, 8, barra.h + 16), border_radius=3)
        # texto
        draw_panel(screen, pygame.Rect(240, ALTO - 64, 800, 48), (20, 20, 30), (220, 190, 130), 235, 10, 2)
        txt = self.texto
        if self.fase == "intro":
            txt += "  [Clic para empezar]"
        draw_text(screen, e.font_med, txt, (255, 255, 255), (ANCHO // 2, ALTO - 55), center=True)
        if self.fase == "fin":
            r = pygame.Rect(340, 250, 600, 200)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 245, 14, 3)
            gana = self.ok
            draw_text(screen, e.font_big, "¡Le ganaste al rival!" if gana else "El rival gana esta vez", (140, 240, 160) if gana else (255, 170, 150),
                      (r.centerx, r.y + 30), center=True)
            draw_text(screen, e.font_med, f"Marcador final: {self.puntos['p']} - {self.puntos['r']}", (255, 255, 255), (r.centerx, r.y + 90), center=True)
            draw_text(screen, e.font_small, "Clic para continuar" if gana else "Clic para salir (puedes pedir la revancha)",
                      (200, 210, 230), (r.centerx, r.y + 140), center=True)


class Basket1v1Overlay(BasketOverlay):
    """Ronda 9c: uno contra uno a 5 puntos (sustituye a los tiros libres; BasketOverlay queda intacto).
    Flechas / A-D: moverse. [E]/Espacio: tirar (ataque) o robar / tapar (defensa). [F]/Mayus: finta (regate rapido que aturde al defensor cercano).
    Tambien hay botones en pantalla para el movil. Sprites sin balon (bk_*): el balon se dibuja aparte (bk_balon) y solo lo lleva el atacante."""

    META = 5
    SUELO = 600
    X_MIN, X_MAX = 130, 880
    HOOP = (981, 340)                  # centro del aro sobre la canasta bk_canasta_der (ver _preparar_cancha)
    # factores de escala (cada hoja tiene su propia escala) para que Patrick mida ~280 px y el rival ~300 px de pie
    ESC = {"bk_pat_tiro": 0.81, "bk_pat_corre": 1.14, "bk_pat_camina": 1.14,
           "bk_riv_tiro": 0.96, "bk_riv_corre": 0.96, "bk_riv_defensa": 0.96, "bk_riv_lateral": 0.96, "bk_riv_siu": 1.05}
    NFR = {"bk_pat_tiro": 11, "bk_pat_corre": 12, "bk_pat_camina": 12,
           "bk_riv_tiro": 8, "bk_riv_corre": 8, "bk_riv_defensa": 8, "bk_riv_lateral": 8, "bk_riv_siu": 8}

    def __init__(self, engine, al_cerrar):
        # no se llama a BasketOverlay.__init__ (cargaba sprites antiguos con balon y escalaba el fondo cada vez)
        Overlay.__init__(self, engine, al_cerrar)
        import random as _r
        self.rnd = _r.Random()
        self.puntos = {"p": 0, "r": 0}
        self.n = {"p": 0, "r": 0}
        self.suelo = self.SUELO
        self.fase = "intro"
        self.t_fase = 0
        self.tiro_ok = False
        self.bola = None
        self.texto = "¡Uno contra uno a 5 puntos! Mueve con las flechas (A/D), tira con E o TIRAR."
        self.keys = set()
        self.touch_dir = 0
        self.x = {"p": 420.0, "r": 640.0}
        self.poss = "p"
        self.stun = {"p": 0, "r": 0}
        self.cd_finta = {"p": 0, "r": 0}
        self.cd_acc = 0
        self.dash = {"p": 0, "r": 0}
        self.dash_dir = {"p": 1, "r": 1}
        self.reloj = 0
        self.obj_dist = 380
        self.bloqueo = False
        self.bloq_en = -1
        self.mueve = {"p": False, "r": False}
        self.seqs = {"p": [0, 1, 2, 3, 4, 5, 5, 6, 7, 8, 9, 10], "r": [0, 1, 2, 3, 4, 5, 6, 7]}
        self.seq = self.seqs["p"]
        self.rel = {"p": 5, "r": 4}          # indice del fotograma en el que el balon sale de las manos
        self.soltado = False
        self.seq_t = 0
        self.rect_cerrar = pygame.Rect(ANCHO - 170, 16, 140, 40)
        self.rect_izq = pygame.Rect(30, 632, 96, 70)
        self.rect_der = pygame.Rect(136, 632, 96, 70)
        self.rect_finta = pygame.Rect(880, 632, 150, 70)
        self.rect_acc = pygame.Rect(1050, 632, 200, 70)
        self._preparar_cancha()

    # ---------- recursos (se calculan una sola vez y se guardan en el motor: evita tirones en el movil) ----------
    def _preparar_cancha(self):
        e = self.engine
        c = getattr(e, "_cache_1v1", None)
        if c is None:
            a = e.assets
            c = {}
            raw = a.load_image("esena_universidad_cancha", None)
            if raw:
                w = int(raw.get_width() * ALTO / raw.get_height())
                big = pygame.transform.smoothscale(raw, (w, ALTO))
                c["fondo"] = big.subsurface((max(0, w - ANCHO), 0, ANCHO, ALTO)).copy().convert()       # lado derecho de la pista
            else:
                c["fondo"] = None
            can = a.load_sprite_fijo("bk_canasta_der", "sprites")
            if can:
                k = 0.62
                c["canasta"] = pygame.transform.smoothscale(can, (int(can.get_width() * k), int(can.get_height() * k)))
            else:
                c["canasta"] = None
            bal = a.load_sprite_fijo("bk_balon", "sprites")
            c["balon"] = pygame.transform.smoothscale(bal, (36, 36)) if bal else None
            c["sombra"] = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
            c["sombra"].fill((0, 0, 0, 60))
            c["frames"] = {}
            for pref, esc in self.ESC.items():
                lst = []
                for i in range(1, self.NFR[pref] + 1):
                    im = a.load_sprite_fijo(f"{pref}_{i}", "sprites")
                    if im:
                        im = pygame.transform.smoothscale(im, (max(1, int(im.get_width() * esc)), max(1, int(im.get_height() * esc))))
                        lst.append((im, pygame.transform.flip(im, True, False), im.get_bounding_rect()))
                c["frames"][pref] = lst
            e._cache_1v1 = c
        self.fondo = c["fondo"]
        self.canasta = c["canasta"]
        self.balon = c["balon"]
        self.sombra = c["sombra"]
        self.F = c["frames"]

    def _frame(self, pref, i):
        lst = self.F.get(pref) or []
        return lst[int(i) % len(lst)] if lst else None

    # ---------- control ----------
    def _dir_p(self):
        d = 0
        if self.keys & {pygame.K_LEFT, pygame.K_a}:
            d -= 1
        if self.keys & {pygame.K_RIGHT, pygame.K_d}:
            d += 1
        return d if d else self.touch_dir

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            self.keys.add(event.key)
            if event.key == pygame.K_ESCAPE:
                self.cerrar(False)
            elif event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN):
                self._accion()
            elif event.key in (pygame.K_f, pygame.K_LSHIFT, pygame.K_RSHIFT):
                self._finta("p")
        elif event.type == pygame.KEYUP:
            self.keys.discard(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            p = event.pos
            if self.rect_cerrar.collidepoint(p):
                self.cerrar(False)
            elif self.fase == "juego" and self.rect_izq.collidepoint(p):
                self.touch_dir = -1
            elif self.fase == "juego" and self.rect_der.collidepoint(p):
                self.touch_dir = 1
            elif self.fase == "juego" and self.rect_finta.collidepoint(p):
                self._finta("p")
            elif self.rect_acc.collidepoint(p) or self.fase in ("intro", "fin"):
                self._accion()
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.touch_dir = 0

    def _accion(self):
        if self.fase == "intro":
            self._reiniciar_posesion("p", "¡Tienes el balón! Tira cuando estés bien situado.")
        elif self.fase == "fin":
            if self.t_fase > 20:
                self.cerrar(self.ok)
        elif self.fase == "juego":
            if self.poss == "p":
                self._tirar("p")
            elif self.cd_acc <= 0:
                self._robar()
        elif self.fase == "tiro" and self.poss == "r":
            self._tapar()

    # ---------- reglas ----------
    def _reiniciar_posesion(self, quien, texto=""):
        self.poss = quien
        otro = "r" if quien == "p" else "p"
        self.x = {quien: 420.0, otro: 640.0}
        self.stun = {"p": 0, "r": 0}
        self.dash = {"p": 0, "r": 0}
        self.cd_acc = 20
        self.reloj = 60 * 11
        self.obj_dist = self.rnd.randint(300, 480)
        self.bola = None
        self.bloqueo = False
        if texto:
            self.texto = texto
        elif quien == "p":
            self.texto = "Tu balón. Busca el hueco y tira."
        else:
            self.texto = "Balón del rival: defiende y roba (ROBAR cerca de él)."
        self._cambiar("juego")

    def _prob_tiro(self, quien):
        hx = self.HOOP[0]
        otro = "r" if quien == "p" else "p"
        dist = max(0.0, hx - self.x[quien])
        p = 0.96 - 0.0011 * dist
        dd = abs(self.x[otro] - self.x[quien])
        if self.stun[otro] <= 0 and self.x[otro] >= self.x[quien] - 30:
            if dd < 60:
                p -= 0.40
            elif dd < 110:
                p -= 0.22
        if quien == "r":
            p *= 0.95
        return max(0.08, min(0.92, p))

    def _tirar(self, quien):
        if self.stun[quien] > 0:
            return
        self.tiro_ok = self.rnd.random() < self._prob_tiro(quien)
        self.seq_t = 0
        self.soltado = False
        self.bloqueo = False
        self.seq = self.seqs[quien]
        otro = "r" if quien == "p" else "p"
        dd = abs(self.x[otro] - self.x[quien])
        self.bloq_en = 14 if (quien == "p" and dd < 110 and self.rnd.random() < 0.28) else -1   # el rival intenta taponar
        self.texto = "¡Tira!" if quien == "p" else "El rival tira..."
        self._cambiar("tiro")

    def _tapar(self):
        """Patrick defiende y pulsa durante el tiro del rival: tapon si esta cerca y a tiempo."""
        if self.soltado or self.bloqueo or self.cd_acc > 0:
            return
        self.cd_acc = 40
        if abs(self.x["p"] - self.x["r"]) < 125 and self.rnd.random() < 0.62:
            self._tapon()

    def _tapon(self):
        self.bloqueo = True
        self.texto = "¡TAPÓN!"
        self.engine.sfx("pista")
        self.bola = None
        self._cambiar("resultado")

    def _robar(self):
        self.cd_acc = 55
        if abs(self.x["p"] - self.x["r"]) < 100 and self.stun["p"] <= 0 and self.rnd.random() < 0.5:
            self.engine.sfx("pista")
            self._reiniciar_posesion("p", "¡Robo! Ahora atacas tú.")
        else:
            self.texto = "Robo fallido... acércate más y vuelve a intentarlo."

    def _finta(self, quien):
        if self.fase != "juego" or self.poss != quien or self.cd_finta[quien] > 0 or self.stun[quien] > 0:
            return
        otro = "r" if quien == "p" else "p"
        self.cd_finta[quien] = 100
        self.dash[quien] = 10
        d = self._dir_p() if quien == "p" else 1
        self.dash_dir[quien] = d if d else 1
        if abs(self.x[otro] - self.x[quien]) < 110:
            self.stun[otro] = 45
            self.engine.sfx("click")
            if quien == "p":
                self.texto = "¡Finta! El rival queda descolocado."

    def _siguiente_posesion(self):
        """Tras el resultado: canasta -> balon al otro; fallo o tapon -> rebote para el defensor."""
        att = self.poss
        otro = "r" if att == "p" else "p"
        if self.puntos["p"] >= self.META or self.puntos["r"] >= self.META:
            self.ok = self.puntos["p"] >= self.META
            self._cambiar("fin")
            return
        self._reiniciar_posesion(otro)

    # ---------- bucle ----------
    def update(self):
        self.t += 1
        self.t_fase += 1
        for d in (self.cd_finta, self.stun):
            for k in d:
                if d[k] > 0:
                    d[k] -= 1
        if self.cd_acc > 0:
            self.cd_acc -= 1
        if self.fase == "juego":
            self._upd_juego()
        elif self.fase == "tiro":
            self._upd_tiro()
        elif self.fase == "resultado" and self.t_fase > (90 if getattr(self, "_celebra", False) else 60):
            self._celebra = False
            self._siguiente_posesion()

    def _mover(self, q, d, vel):
        self.mueve[q] = bool(d) and self.stun[q] <= 0
        if self.dash[q] > 0:
            self.dash[q] -= 1
            self.x[q] += self.dash_dir[q] * 7.5
        elif d and self.stun[q] <= 0:
            self.x[q] += d * vel
        self.x[q] = max(self.X_MIN, min(self.X_MAX, self.x[q]))

    def _upd_juego(self):
        att = self.poss
        self._mover("p", self._dir_p(), 4.4)
        if att == "p":                       # el rival defiende
            meta = max(self.X_MIN, min(self.X_MAX, self.x["p"] + 130))
            d = 0 if abs(self.x["r"] - meta) < 8 else (1 if meta > self.x["r"] else -1)
            self._mover("r", d, 2.9)
            if abs(self.x["r"] - self.x["p"]) < 70 and self.stun["r"] <= 0 and self.dash["p"] <= 0 and self.rnd.random() < 0.004:
                self.engine.sfx("click")
                self._reiniciar_posesion("r", "¡El rival te roba el balón! Defiende.")
                return
            self.reloj -= 1
            if self.reloj <= 0:
                self._reiniciar_posesion("r", "¡Se acabó la posesión! Balón para el rival.")
        else:                                # el rival ataca
            meta = self.HOOP[0] - self.obj_dist
            d = 0 if abs(self.x["r"] - meta) < 10 else (1 if meta > self.x["r"] else -1)
            self._mover("r", d, 3.0)
            if abs(self.x["p"] - self.x["r"]) < 75 and self.cd_finta["r"] <= 0 and self.rnd.random() < 0.02:
                self._finta("r")
            self.reloj -= 1
            if (d == 0 and self.t_fase > 40 and self.rnd.random() < 0.05) or self.reloj < 120:
                self._tirar("r")

    def _upd_tiro(self):
        att = self.poss
        self.seq_t += 1
        if att == "p" and self.bloq_en >= 0 and self.seq_t == self.bloq_en and not self.soltado:
            if abs(self.x["p"] - self.x["r"]) < 125:
                self._tapon()
                return
        paso = self.seq_t // 4
        if not self.soltado and self.seq[min(paso, len(self.seq) - 1)] >= self.rel[att]:
            self.soltado = True
            self.bola = {"u": 0.0, "ok": self.tiro_ok, "t": 0, "p0": self._mano(att)}
        if self.bola is not None:
            self.bola["u"] = min(1.0, self.bola["u"] + 0.03)
            if self.bola["u"] >= 1.0:
                self.bola["t"] += 1
            if self.bola["t"] > 40:
                if self.tiro_ok:
                    self.puntos[att] += 1
                    self.texto = "¡Canasta de Patrick!" if att == "p" else "Canasta del rival... ¡SIUUU!"
                    self._celebra = (att == "r")
                else:
                    self.texto = "Falló... rebote para el defensor."
                self.engine.sfx("pista" if self.tiro_ok and att == "p" else "click")
                self.bola = None
                self._cambiar("resultado")

    # ---------- dibujo ----------
    def _mano(self, q):
        """Posicion de las manos del tirador en el fotograma actual (sale de la caja del sprite)."""
        pref = "bk_pat_tiro" if q == "p" else "bk_riv_tiro"
        fr = self._frame(pref, self.seq[min(self.seq_t // 4, len(self.seq) - 1)])
        if not fr:
            return (self.x[q] + 30, self.suelo - 250)
        im, _fl, br = fr
        return (self.x[q] + 22, self.suelo - im.get_height() + br.top + 10)

    def _pos_bola(self):
        b = self.bola
        hx, hy = self.HOOP
        x0, y0 = b["p0"]
        u = b["u"]
        if u < 1.0:
            return (x0 + (hx - x0) * u, y0 + (hy - y0) * u - 4 * 120 * u * (1 - u))
        k = b["t"]
        if b["ok"]:
            return (hx, hy + min(k, 30) * 3.2)
        return (hx + k * 3.0, hy - 40 * math.sin(min(k, 20) / 20 * math.pi) + max(0, k - 10) * 5.5)

    def _sprite_jugador(self, q):
        """(imagen, mira_izquierda) del jugador q segun la fase y lo que hace."""
        att = self.poss
        defiende = q != att
        otro = "r" if q == "p" else "p"
        mira_izq = defiende and self.x[otro] < self.x[q]
        mueve = self.mueve[q]
        pat = q == "p"
        t = self.t
        if self.fase == "intro":
            pref, i = ("bk_pat_camina", 0) if pat else ("bk_riv_defensa", (t // 10) % 8)
        elif self.fase == "tiro" and q == att:
            pref = "bk_pat_tiro" if pat else "bk_riv_tiro"
            i = self.seq[min(self.seq_t // 4, len(self.seq) - 1)]
            if self.bloqueo:
                i = 0
        elif self.fase == "resultado" and q == "r" and getattr(self, "_celebra", False):
            pref, i = "bk_riv_siu", min(7, self.t_fase // 9)             # celebracion "SIU"
        elif self.fase == "resultado" and pat and self.puntos["p"] > 0 and not self.bloqueo and q == att and self.tiro_ok:
            pref, i = "bk_pat_tiro", 6                                  # brazos en alto tras encestar
        elif pat:
            pref, i = ("bk_pat_corre", (t // 4) % 12) if mueve else ("bk_pat_camina", 0)
        else:
            if defiende:
                pref, i = ("bk_riv_lateral", (t // 5) % 8) if mueve else ("bk_riv_defensa", (t // 12) % 8)
            else:
                pref, i = ("bk_riv_corre", (t // 4) % 8) if mueve else ("bk_riv_defensa", (t // 12) % 8)
        fr = self._frame(pref, i)
        return (fr, mira_izq) if fr else (None, mira_izq)

    def draw(self, screen):
        e = self.engine
        if self.fondo:
            screen.blit(self.fondo, (0, 0))
        else:
            screen.fill((30, 60, 110))
        screen.blit(self.sombra, (0, 0))
        hx, hy = self.HOOP
        if self.canasta:
            screen.blit(self.canasta, self.canasta.get_rect(midbottom=(hx + 115, self.suelo + 16)))
        att = self.poss
        # jugadores (el mas cercano a la camara -sin profundidad- se dibuja despues: atacante encima)
        orden = ("r", "p") if att == "p" else ("p", "r")
        for q in orden:
            fr, fl = self._sprite_jugador(q)
            pygame.draw.ellipse(screen, (0, 0, 0), pygame.Rect(int(self.x[q]) - 55, self.suelo - 10, 110, 20))
            if fr and not (self.stun[q] > 0 and (self.t // 3) % 2 == 0):
                im = fr[1] if fl else fr[0]
                screen.blit(im, im.get_rect(midbottom=(int(self.x[q]), self.suelo)))
        # balon: botando junto al atacante, en las manos al tirar, o en vuelo
        if self.balon:
            if self.bola is not None:
                bx, by = self._pos_bola()
                screen.blit(self.balon, self.balon.get_rect(center=(int(bx), int(by))))
            elif self.fase == "tiro":
                mx, my = self._mano(att)
                screen.blit(self.balon, self.balon.get_rect(center=(int(mx), int(my))))
            elif self.fase in ("juego", "intro") and att:
                rebote = abs(math.sin(self.t * 0.16)) if self.fase == "juego" else 0.4
                bx = self.x[att] + 46
                by = self.suelo - 14 - rebote * 105
                screen.blit(self.balon, self.balon.get_rect(center=(int(bx), int(by))))
        # marcador
        draw_panel(screen, pygame.Rect(30, 16, 520, 84), (20, 20, 30), (220, 190, 130), 235, 10, 3)
        draw_text(screen, e.font_big, f"Patrick {self.puntos['p']}  -  {self.puntos['r']} Rival", (255, 255, 255), (50, 24))
        draw_text(screen, e.font_small, f"Uno contra uno · gana el primero en llegar a {self.META}", (200, 210, 230), (50, 66))
        _boton(screen, e, self.rect_cerrar, "Salir", True, (110, 60, 60))
        if self.fase in ("juego", "tiro", "resultado"):
            tag = "ATACAS" if att == "p" else "DEFIENDES"
            draw_text(screen, e.font_med, tag, (140, 240, 160) if att == "p" else (255, 190, 140), (570, 40))
            if att == "p" and self.fase == "juego":
                seg = max(0, self.reloj // 60)
                draw_text(screen, e.font_small, f"Reloj: {seg}s", (255, 255, 255) if seg > 4 else (255, 120, 100), (570, 70))
        if self.fase in ("juego", "tiro"):
            _boton(screen, e, self.rect_izq, "<", True, (50, 70, 110))
            _boton(screen, e, self.rect_der, ">", True, (50, 70, 110))
            lf = "FINTA" if self.cd_finta["p"] <= 0 else "..."
            _boton(screen, e, self.rect_finta, lf, att == "p" and self.cd_finta["p"] <= 0, (90, 70, 130))
            _boton(screen, e, self.rect_acc, "TIRAR" if att == "p" else "ROBAR / TAPAR", True, (150, 80, 40))
        draw_panel(screen, pygame.Rect(240, 108, 800, 44), (20, 20, 30), (220, 190, 130), 235, 10, 2)
        txt = self.texto + ("  [Clic para empezar]" if self.fase == "intro" else "")
        draw_text(screen, e.font_med, txt, (255, 255, 255), (ANCHO // 2, 117), center=True)
        if self.fase == "fin":
            r = pygame.Rect(340, 250, 600, 200)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 245, 14, 3)
            gana = self.ok
            draw_text(screen, e.font_big, "¡Le ganaste al rival!" if gana else "El rival gana esta vez", (140, 240, 160) if gana else (255, 170, 150),
                      (r.centerx, r.y + 30), center=True)
            draw_text(screen, e.font_med, f"Marcador final: {self.puntos['p']} - {self.puntos['r']}", (255, 255, 255), (r.centerx, r.y + 90), center=True)
            draw_text(screen, e.font_small, "Clic para continuar" if gana else "Clic para salir (puedes pedir la revancha)",
                      (200, 210, 230), (r.centerx, r.y + 140), center=True)


class PersecucionOverlay(Overlay):
    """Ronda 9c: tras acusar bien, Derivada huye por el campus de noche y Patrick lo persigue. No se puede perder:
    Derivada se cansa; si corres (mantener ▶ / D / clic) lo alcanzas antes. Al atraparlo se pasa a la resolucion."""

    ESC_P = 1.35        # escala de pat_corre_* (hoja mas pequena)
    ESC_D = 0.90        # escala de derivada_corre_*
    SUELO = 650

    def __init__(self, engine, al_cerrar):
        super().__init__(engine, al_cerrar)
        a = engine.assets
        bg = a.load_sprite_fijo("esena_campus_noche", "fondos") or a.load_image("esena_campus_noche", None)
        self.bg = None
        if bg:
            f = ALTO / bg.get_height()
            self.bg = pygame.transform.smoothscale(bg, (max(1, int(bg.get_width() * f)), ALTO))
            self.bg_esp = pygame.transform.flip(self.bg, True, False)       # mosaico en espejo: sin costuras
        self.fr_p = self._cargar("pat_corre", self.ESC_P)
        self.fr_d = self._cargar("derivada_corre", self.ESC_D)
        self.cam = 0.0
        self.gap = 520.0
        self.fase = "intro"            # intro, corre, captura
        self.t_fase = 0
        self.vp = 5.5
        self.keys = set()
        self.mouse_down = False
        self.tiempo = 0
        self.rect_cerrar = pygame.Rect(ANCHO - 170, 16, 140, 40)

    def _cargar(self, pref, esc):
        res = []
        for i in range(1, 11):
            im = self.engine.assets.load_sprite_fijo(f"{pref}_{i}", "sprites")
            if im:
                res.append(pygame.transform.smoothscale(im, (max(1, int(im.get_width() * esc)), max(1, int(im.get_height() * esc)))))
        return res

    def _cambiar(self, f):
        self.fase, self.t_fase = f, 0

    def _corriendo(self):
        return bool(self.keys & {pygame.K_RIGHT, pygame.K_d, pygame.K_e, pygame.K_SPACE}) or self.mouse_down

    def handle(self, event):
        if event.type == pygame.KEYDOWN:
            self.keys.add(event.key)
            if self.fase == "intro" and event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN, pygame.K_RIGHT, pygame.K_d):
                self._cambiar("corre")
        elif event.type == pygame.KEYUP:
            self.keys.discard(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect_cerrar.collidepoint(event.pos):
                self.cerrar(True)
                return
            self.mouse_down = True
            if self.fase == "intro":
                self._cambiar("corre")
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            self.mouse_down = False

    def update(self):
        self.t += 1
        self.t_fase += 1
        if self.fase == "corre":
            self.tiempo += 1
            vd = max(4.6, 7.2 - 0.0016 * self.tiempo)               # Derivada se va cansando
            run = self._corriendo()
            self.vp = 8.2 if run else 5.6
            if self.tiempo > 60 * 22:                                # nunca se pierde: tropieza
                vd = 3.0
            self.gap += vd - self.vp
            self.cam += self.vp
            if self.gap <= 70:
                self.engine.sfx("pista")
                self._cambiar("captura")
        elif self.fase == "captura":
            self.cam += 0.0
            if self.t_fase > 170:
                self.cerrar(True)

    def draw(self, screen):
        e = self.engine
        screen.fill((8, 10, 20))
        if self.bg:
            w = self.bg.get_width()
            off = int(self.cam * 0.9) % (2 * w)
            for k in (-1, 0, 1, 2):
                x = k * w - off
                img = self.bg if (k % 2 == 0) else self.bg_esp
                if x < ANCHO and x + w > 0:
                    screen.blit(img, (x, 0))
        px = 380
        dx = px + int(self.gap)
        run = self._corriendo() and self.fase == "corre"
        ritmo = 3 if run else (4 if self.fase == "corre" else 8)
        if self.fase == "captura":
            ritmo = 99999
        if self.fr_p:
            im = self.fr_p[(self.t // ritmo) % len(self.fr_p)] if self.fase != "captura" else self.fr_p[0]
            pygame.draw.ellipse(screen, (0, 0, 0), pygame.Rect(px - 70, self.SUELO - 10, 140, 20))
            screen.blit(im, im.get_rect(midbottom=(px, self.SUELO + 8)))
        if self.fr_d:
            im = self.fr_d[(self.t // 4) % len(self.fr_d)] if self.fase != "captura" else self.fr_d[0]
            pygame.draw.ellipse(screen, (0, 0, 0), pygame.Rect(dx - 70, self.SUELO - 10, 140, 20))
            screen.blit(im, im.get_rect(midbottom=(dx, self.SUELO + 4)))
        if 0 < dx - 0 and dx > ANCHO - 40 and self.fase == "corre":
            draw_text(screen, e.font_med, "Derivada >>", (255, 200, 140), (ANCHO - 30, 330), right=True)
        # barra de distancia
        if self.fase in ("intro", "corre"):
            barra = pygame.Rect(390, 24, 500, 18)
            pygame.draw.rect(screen, (30, 30, 40), barra, border_radius=8)
            u = max(0.0, min(1.0, 1.0 - (self.gap - 70) / 450.0))
            pygame.draw.rect(screen, (230, 170, 70), (barra.x, barra.y, int(barra.w * u), barra.h), border_radius=8)
            pygame.draw.rect(screen, (230, 200, 130), barra, 2, border_radius=8)
            draw_text(screen, e.font_tiny, "Alcanza a Derivada", (255, 255, 255), (barra.centerx, barra.bottom + 4), center=True)
        # mensajes
        if self.fase == "intro":
            r = pygame.Rect(300, 180, 680, 150)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 240, 14, 3)
            draw_text(screen, e.font_big, "¡Derivada huye!", (255, 190, 140), (r.centerx, r.y + 22), center=True)
            draw_text(screen, e.font_med, "Mantén la flecha derecha / D / [E] o pulsa la pantalla para correr", (255, 255, 255), (r.centerx, r.y + 78), center=True)
            draw_text(screen, e.font_small, "Se cansa con el tiempo: no puede escapar.", (200, 210, 230), (r.centerx, r.y + 112), center=True)
        elif self.fase == "captura":
            r = pygame.Rect(260, 200, 760, 190)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 245, 14, 3)
            draw_text(screen, e.font_big, "¡Alto, doctor Derivada!", (255, 255, 255), (r.centerx, r.y + 24), center=True)
            draw_text(screen, e.font_med, "Patrick lo alcanza. Se acabó la carrera.", (255, 230, 160), (r.centerx, r.y + 84), center=True)
            draw_text(screen, e.font_small, "Lisbon llega con las esposas...", (200, 210, 230), (r.centerx, r.y + 130), center=True)
        _boton(screen, e, self.rect_cerrar, "Saltar", True, (110, 60, 60))


# ---------------------------------------------------------------------------
#  ACUSACION: sospechosos que se descartan con las pistas (Ronda 9b)
# ---------------------------------------------------------------------------
SOSPECHOSOS = [
    dict(id="derivada", nombre="Dr. Derivada", rol="Profesor de cálculo", retrato="doctor_serio", culpable=True, descartes=[]),
    dict(id="ortega", nombre="Profesor Ortega", rol="Profesor de historia", retrato="secundario_profesor", culpable=False, descartes=[
        ("pista_universidad_pasillo_apuntes", "Los apuntes llevan la firma «D.»; él firma siempre como «J. Ortega»."),
        ("pista_universidad_papelera", "El pase roto es del departamento de matemáticas; Ortega enseña historia.")]),
    dict(id="clara", nombre="Enfermera Clara", rol="Enfermera de pediatría", retrato="secundario_enfermera", culpable=False, descartes=[
        ("pista_hospital_vidrio", "El vidrio es de laboratorio químico, no de farmacia: ella no tiene acceso a esos materiales."),
        ("pista_pasillo_huellas", "Las pisadas son de zapato de vestir talla grande; ella calza zapato clínico, talla 37.")]),
    dict(id="medico", nombre="Médico de guardia", rol="Médico del hospital", retrato="medico_frente", culpable=False, descartes=[
        ("evidencia_adn", "El ADN de la taza es de un empleado de la universidad; el médico solo trabaja en el hospital."),
        ("pista_archivo_expediente", "El expediente se manipuló en el archivo del sótano, donde el médico no tiene acceso.")]),
    dict(id="nathalia", nombre="Nathalia", rol="Ayudante del decano", retrato="secundario_nieves", culpable=False, descartes=[
        ("pista_despacho_agenda", "La agenda cita una reunión con «D.» a las 23:30; Nathalia estaba en la oficina del CBI con Lisbon."),
        ("pista_pasillo_cables", "Los cables del ascensor se cortaron a las 23:15; Nathalia figura en el registro de la oficina a esa hora.")]),
    dict(id="rivas", nombre="Capitán Rivas", rol="Capitán de baloncesto", retrato="baloncestista_retrato", culpable=False, descartes=[
        ("pista_cancha_guante", "Nadie del equipo usa guantes de látex y el polvo es yeso de laboratorio. No es suyo."),
        ("evidencia_notas_matematicas", "Las notas son de cálculo avanzado; el capitán ni siquiera cursa matemáticas.")]),
]


def estado_sospechosos(engine):
    """[(sospechoso, motivo_del_descarte o None)] segun las pistas reunidas. El culpable nunca se descarta."""
    res = []
    for sp in SOSPECHOSOS:
        motivo = None
        for cid, txt in sp["descartes"]:
            if engine.inventory.has_item(cid):
                motivo = txt
                break
        res.append((sp, motivo))
    return res


class AccusationOverlay(Overlay):
    """Elegir a quien acusar. Cada pista descarta sospechosos. Acusar a un inocente, o al culpable sin pruebas suficientes, es perder."""

    def __init__(self, engine, al_cerrar):
        super().__init__(engine, al_cerrar)
        self.fase = "elegir"          # elegir, confirmar, derrota
        self.sel = None
        self.titulo = ""
        self.mensaje = ""
        self.cartas = []
        for i in range(len(SOSPECHOSOS)):
            self.cartas.append(pygame.Rect(70 + (i % 3) * 400, 150 + (i // 3) * 270, 370, 250))
        self.rect_cerrar = pygame.Rect(ANCHO - 190, 40, 140, 40)
        self.rect_si = pygame.Rect(380, 410, 240, 50)
        self.rect_no = pygame.Rect(660, 410, 240, 50)
        self.rect_seguir = pygame.Rect(330, 470, 300, 54)
        self.rect_menu = pygame.Rect(650, 470, 300, 54)

    def handle(self, event):
        if self.fase == "derrota" and event.type == pygame.KEYDOWN:   # perder obliga a reiniciar
            if event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_e):
                self.cerrar(False)
                self.engine.nueva_partida()
            return
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.fase == "confirmar":
                self.fase = "elegir"
            elif self.fase == "elegir":
                self.cerrar(False)
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos
        e = self.engine
        if self.fase == "elegir":
            if self.rect_cerrar.collidepoint(pos):
                self.cerrar(False)
                return
            estado = estado_sospechosos(e)
            for i, r in enumerate(self.cartas):
                if r.collidepoint(pos):
                    sp, motivo = estado[i]
                    if motivo:
                        e.sfx("click")
                    else:
                        self.sel = sp
                        self.fase = "confirmar"
                        e.sfx("click")
                    return
        elif self.fase == "confirmar":
            if self.rect_si.collidepoint(pos):
                self._acusar()
            elif self.rect_no.collidepoint(pos):
                self.fase = "elegir"
        elif self.fase == "derrota":
            if self.rect_seguir.collidepoint(pos):
                self.cerrar(False)
                e.nueva_partida()
            elif self.rect_menu.collidepoint(pos):
                self.cerrar(False)
                e.nueva_partida()
                e.change_scene("menu")

    def _acusar(self):
        e = self.engine
        n = e.inventory.count()
        sp = self.sel
        if sp["culpable"] and n >= PISTAS_MINIMAS:
            self.cerrar(True)
            return
        e.progreso["derrotas"] = e.progreso.get("derrotas", 0) + 1
        e.guardar()
        if sp["culpable"]:
            self.titulo = "SIN PRUEBAS SUFICIENTES"
            self.mensaje = (f"Acertaste: {sp['nombre']} es el culpable. Pero el fiscal necesita al menos {PISTAS_MINIMAS} pruebas "
                            f"y solo tienes {n}. El juez desestima la acusación y lo deja en libertad. Caso perdido.")
        else:
            self.titulo = "ACUSACIÓN ERRÓNEA"
            self.mensaje = (f"{sp['nombre']} es inocente. Mientras lo interrogas, el verdadero culpable desaparece del campus. Caso perdido.")
        e.sfx("click")
        self.fase = "derrota"

    def draw(self, screen):
        e = self.engine
        sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 215))
        screen.blit(sombra, (0, 0))
        n = e.inventory.count()
        if self.fase == "derrota":
            r = pygame.Rect(240, 190, 800, 360)
            draw_panel(screen, r, (40, 18, 18), (230, 120, 100), 245, 14, 3)
            draw_text(screen, e.font_big, self.titulo, (255, 150, 130), (r.centerx, r.y + 24), center=True)
            y = r.y + 100
            for l in wrap_text(e.font_med, self.mensaje, r.w - 80)[:6]:
                draw_text(screen, e.font_med, l, (240, 235, 235), (r.centerx, y), center=True)
                y += 34
            _boton(screen, e, self.rect_seguir, "Reiniciar desde cero", True, (60, 90, 130))
            _boton(screen, e, self.rect_menu, "Menú principal", True, (110, 60, 60))
            return
        draw_text(screen, e.font_title, "¿QUIÉN ES EL CULPABLE?", (250, 214, 120), (ANCHO // 2, 36), center=True)
        listos = n >= PISTAS_MINIMAS
        draw_text(screen, e.font_small,
                  f"Pruebas reunidas: {n}/{PISTAS_MINIMAS} necesarias para condenar"
                  + ("" if listos else "  ·  con menos pruebas no podrás culparlo y perderás"),
                  (140, 240, 160) if listos else (255, 190, 140), (ANCHO // 2, 100), center=True)
        _boton(screen, e, self.rect_cerrar, "Salir", True, (110, 60, 60))
        mouse = pygame.mouse.get_pos()
        for i, (sp, motivo) in enumerate(estado_sospechosos(e)):
            r = self.cartas[i]
            hover = r.collidepoint(mouse) and not motivo and self.fase == "elegir"
            draw_panel(screen, r, (26, 30, 44) if not motivo else (24, 24, 28), (255, 226, 120) if hover else ((200, 180, 120) if not motivo else (90, 90, 96)),
                       240, 12, 4 if hover else 2)
            av = e.assets.load_portrait(sp["retrato"], (140, 140))
            if av:
                if motivo:
                    av = av.copy()
                    av.fill((90, 90, 95, 255), special_flags=pygame.BLEND_RGBA_MULT)
                screen.blit(av, (r.x + 14, r.y + 14))
            col = (255, 255, 255) if not motivo else (150, 150, 155)
            draw_text(screen, e.font_med, sp["nombre"], col, (r.x + 172, r.y + 20))
            draw_text(screen, e.font_small, sp["rol"], (190, 195, 210) if not motivo else (130, 130, 135), (r.x + 172, r.y + 58))
            if motivo:
                draw_text(screen, e.font_small, "DESCARTADO", (230, 120, 110), (r.x + 172, r.y + 96))
                y = r.y + 164
                for l in wrap_text(e.font_tiny, motivo, r.w - 28)[:4]:
                    draw_text(screen, e.font_tiny, l, (190, 190, 196), (r.x + 14, y), shadow=False)
                    y += 20
            else:
                draw_text(screen, e.font_small, "SOSPECHOSO", (255, 210, 110), (r.x + 172, r.y + 96))
                draw_text(screen, e.font_tiny, "Pulsa para acusar", (170, 190, 220), (r.x + 172, r.y + 130), shadow=False)
        vivos = sum(1 for _s, m in estado_sospechosos(e) if not m)
        draw_text(screen, e.font_small, f"Sospechosos restantes: {vivos}/{len(SOSPECHOSOS)}", (220, 220, 230), (70, ALTO - 50))
        if self.fase == "confirmar":
            sombra2 = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
            sombra2.fill((0, 0, 0, 150))
            screen.blit(sombra2, (0, 0))
            r = pygame.Rect(320, 220, 640, 270)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 250, 14, 3)
            draw_text(screen, e.font_big, f"¿Acusar a {self.sel['nombre']}?", (255, 255, 255), (r.centerx, r.y + 24), center=True)
            draw_text(screen, e.font_med, f"Pruebas: {n}/{PISTAS_MINIMAS}", (140, 240, 160) if listos else (255, 170, 140), (r.centerx, r.y + 90), center=True)
            if not listos:
                draw_text(screen, e.font_small, "Con tan pocas pruebas la acusación no se sostendrá.", (255, 170, 140), (r.centerx, r.y + 130), center=True)
            _boton(screen, e, self.rect_si, "Acusar", True, (130, 60, 60))
            _boton(screen, e, self.rect_no, "Volver", True, (60, 90, 130))


# Ronda 9c: datos de la ficha de cada sospechoso (edad, perfil, sprite sentado)
SOSPECHOSOS_FICHA = {
    "derivada": dict(edad="52", sent="derivada", perfil="Profesor de cálculo y mano derecha académica del decano. Impecable en público, obsesivo con las matemáticas. Nadie sabe dónde estaba a las 23:30."),
    "ortega": dict(edad="41", sent="ortega", perfil="Profesor de historia. Siempre llega tarde y se queja de los recortes del decano. Su despacho está pegado al del decano."),
    "clara": dict(edad="34", sent="clara", perfil="Enfermera de pediatría. Hace turnos dobles y conoce cada rincón del hospital. Esa noche estaba de guardia."),
    "medico": dict(edad="47", sent="medico", perfil="Médico de guardia. Firmó el parte del decano sin pedir autopsia. Asegura que siguió el protocolo."),
    "nathalia": dict(edad="26", sent="nathalia", perfil="Ayudante del decano. Lleva su agenda y tiene copia de las llaves del despacho. La vieron salir con prisa."),
    "rivas": dict(edad="28", sent="rivas", perfil="Capitán del equipo de baloncesto. Entrena de noche en la cancha. Le debe una beca al decano."),
}


class AccusationOverlayFicha(AccusationOverlay):
    """Acusacion con fichas, sospechosos sentados y sellos (Ronda 9c). Misma logica que AccusationOverlay."""

    def __init__(self, engine, al_cerrar):
        super().__init__(engine, al_cerrar)
        self.sel_i = 0
        estado = estado_sospechosos(engine)
        for i, (sp, mot) in enumerate(estado):           # empieza en el primer sospechoso aun vigente
            if not mot:
                self.sel_i = i
                break
        self.thumbs = [pygame.Rect(905 + (i % 2) * 170, 112 + (i // 2) * 190, 160, 178) for i in range(len(SOSPECHOSOS))]
        self.rect_acusar = pygame.Rect(540, 668, 260, 44)
        self.rect_radio = pygame.Rect(ANCHO - 232, 6, 44, 78)
        self.rect_cerrar = pygame.Rect(ANCHO - 170, 24, 130, 40)
        self.rect_derrota_si = pygame.Rect(369, 636, 252, 50)
        self.rect_derrota_no = pygame.Rect(657, 636, 256, 50)
        self.aviso = ""
        self.aviso_t = 0
        self._cache = {}
        self.t_ganar = 0

    # --- imagenes escaladas con cache ---
    def _img(self, nombre, alto=None, ancho=None, rot=0):
        k = (nombre, alto, ancho, rot)
        im = self._cache.get(k)
        if im is None:
            base = self.engine.assets.load_sprite_fijo(nombre, "sprites")
            if not base:
                self._cache[k] = False
                return None
            if alto:
                ancho = max(1, int(base.get_width() * alto / base.get_height()))
            elif ancho:
                alto = max(1, int(base.get_height() * ancho / base.get_width()))
            im = pygame.transform.smoothscale(base, (ancho, alto)) if (ancho, alto) != base.get_size() else base
            if rot:
                im = pygame.transform.rotate(im, rot)
            self._cache[k] = im
        return im or None

    def handle(self, event):
        e = self.engine
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if self.fase == "confirmar":
                self.fase = "elegir"
            elif self.fase == "elegir":
                self.cerrar(False)
            return
        if event.type != pygame.MOUSEBUTTONDOWN or event.button != 1:
            return
        pos = event.pos
        estado = estado_sospechosos(e)
        if self.fase == "elegir":
            if self.rect_cerrar.collidepoint(pos):
                self.cerrar(False)
            elif self.rect_radio.collidepoint(pos):
                self._radio()
            elif self.rect_acusar.collidepoint(pos):
                if not estado[self.sel_i][1]:
                    self.sel = estado[self.sel_i][0]
                    self.fase = "confirmar"
                    e.sfx("click")
            else:
                for i, r in enumerate(self.thumbs):
                    if r.collidepoint(pos):
                        self.sel_i = i
                        e.sfx("click")
                        break
        elif self.fase == "confirmar":
            if self.rect_si.collidepoint(pos):
                self._acusar()
            elif self.rect_no.collidepoint(pos):
                self.fase = "elegir"
        elif self.fase == "derrota":
            if self.rect_derrota_si.collidepoint(pos):
                self.cerrar(False)
            elif self.rect_derrota_no.collidepoint(pos):
                self.cerrar(False)
                e.change_scene("menu")

    def _acusar(self):
        n = self.engine.inventory.count()
        if self.sel["culpable"] and n >= PISTAS_MINIMAS:
            self.fase = "ganar"          # sello CULPABLE y despues persecucion
            self.t_ganar = 0
            self.engine.sfx("pista")
            return
        super()._acusar()

    def _radio(self):
        e = self.engine
        vivos = sum(1 for _s, m in estado_sospechosos(e) if not m)
        n = e.inventory.count()
        falt, lugares = e._faltantes()
        if n < PISTAS_MINIMAS:
            txt = f"Faltan {PISTAS_MINIMAS - n} pruebas para poder condenar a alguien. Revisa: {', '.join(lugares[:2])}."
        elif vivos > 1:
            txt = f"Aún hay {vivos} sospechosos. Cada pista descarta a alguien: revisa {', '.join(lugares[:2])}."
        else:
            txt = "Solo queda un sospechoso y tenemos pruebas de sobra. Acúsalo, detective."
        self.aviso = "Lisbon (radio): " + txt
        self.aviso_t = 420
        e.sfx("click")

    def update(self):
        super().update()
        if self.aviso_t > 0:
            self.aviso_t -= 1
        if self.fase == "ganar":
            self.t_ganar += 1
            if self.t_ganar > 110:
                self.cerrar(True)

    def _sentado(self, sp, pose):
        d = SOSPECHOSOS_FICHA.get(sp["id"], {})
        if d.get("sent"):
            return self._img(f"sent_{d['sent']}_{pose + 1}", alto=440)
        return None

    def _dibujar_ficha(self, screen, sp, motivo, fx, fy, k, culpable=False):
        e = self.engine
        d = SOSPECHOSOS_FICHA.get(sp["id"], {})
        f = self._img("ficha_sospechoso", alto=int(786 * k))
        if not f:
            return
        screen.blit(f, (fx, fy))
        P = lambda x, y: (fx + int(x * k), fy + int(y * k))
        tinta = (58, 38, 20)
        # placa con el nombre
        draw_text(screen, e.font_med, sp["nombre"], tinta, P(274, 96), center=True, shadow=False)
        # foto
        av = e.assets.load_portrait(sp["retrato"], (int(186 * k), int(186 * k)))
        if av:
            screen.blit(av, P(76, 200))
        draw_text(screen, e.font_small, d.get("edad", "?"), tinta, P(372, 190), shadow=False)
        draw_text(screen, e.font_tiny, sp["rol"], tinta, P(302, 301), shadow=False)
        est = "CULPABLE" if culpable else ("DESCARTADO" if motivo else "SOSPECHOSO")
        col = (150, 20, 20) if culpable else ((150, 30, 30) if motivo else (170, 100, 10))
        draw_text(screen, e.font_tiny, "Estado:", tinta, P(298, 354), shadow=False)
        draw_text(screen, e.font_small, est, col, P(298, 380), shadow=False)
        texto = d.get("perfil", "")
        if motivo:
            texto += "  DESCARTADO: " + motivo
        y = 482
        for l in wrap_text(e.font_tiny, texto, int(388 * k))[:6]:
            draw_text(screen, e.font_tiny, l, tinta, P(86, y), shadow=False)
            y += 37
        # sello
        nombre = "sello_culpable" if culpable else ("sello_descartado" if motivo else "sello_sospechoso")
        st = self._img(nombre, ancho=int(330 * k), rot=-9)
        if st:
            st = st.copy()
            st.set_alpha(235 if (motivo or culpable) else 190)
            screen.blit(st, st.get_rect(center=P(270, 560)))

    def draw(self, screen):
        e = self.engine
        if self.fase == "derrota":
            im = e.assets.load_image("caso_cerrado_derrota", (ANCHO, ALTO))
            if im:
                screen.blit(im, (0, 0))
            else:
                screen.fill((20, 20, 30))
            panel = pygame.Rect(170, 556, 940, 72)
            draw_panel(screen, panel, (10, 10, 16), (220, 180, 120), 215, 10, 2)
            draw_text(screen, e.font_small, self.titulo + ": ", (255, 170, 140), (panel.x + 14, panel.y + 6), shadow=False)
            y = panel.y + 28
            for l in wrap_text(e.font_tiny, self.mensaje, panel.w - 28)[:2]:
                draw_text(screen, e.font_tiny, l, (235, 235, 240), (panel.x + 14, y), shadow=False)
                y += 18
            return
        sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        sombra.fill((8, 10, 18, 238))
        screen.blit(sombra, (0, 0))
        n = e.inventory.count()
        estado = estado_sospechosos(e)
        listos = n >= PISTAS_MINIMAS
        draw_text(screen, e.font_big, "¿QUIÉN ES EL CULPABLE?", (250, 214, 120), (640, 14), center=True)
        draw_text(screen, e.font_small, f"Pruebas: {n}/{PISTAS_MINIMAS} para condenar" + ("" if listos else "  ·  con menos pruebas perderás"),
                  (140, 240, 160) if listos else (255, 190, 140), (640, 58), center=True)
        _boton(screen, e, self.rect_cerrar, "Salir", True, (110, 60, 60))
        ra = self._img("icono_radio", alto=76)
        if ra:
            screen.blit(ra, self.rect_radio.topleft)
        sp, motivo = estado[self.sel_i]
        win = self.fase == "ganar"
        self._dibujar_ficha(screen, sp, motivo, 40, 96, 0.76, culpable=win)
        # sospechoso sentado
        pose = 7 if self.fase in ("confirmar", "ganar") else (6 if motivo else (self.t // 70) % 2)
        im = self._sentado(sp, pose)
        pygame.draw.ellipse(screen, (0, 0, 0), pygame.Rect(540, 640, 270, 26))
        if im:
            screen.blit(im, im.get_rect(midbottom=(675, 658)))
        else:
            av = e.assets.load_portrait(sp["retrato"], (300, 300))
            if av:
                screen.blit(av, av.get_rect(midbottom=(675, 650)))
        if self.fase == "elegir":
            _boton(screen, e, self.rect_acusar, "ACUSAR" if not motivo else "DESCARTADO", not motivo, (130, 60, 60))
        # miniaturas
        mouse = pygame.mouse.get_pos()
        for i, (s2, m2) in enumerate(estado):
            r = self.thumbs[i]
            act = i == self.sel_i
            draw_panel(screen, r, (26, 30, 44) if not m2 else (24, 24, 28), (255, 226, 120) if act else ((200, 180, 120) if not m2 else (90, 90, 96)),
                       240, 10, 4 if act else 2)
            av = e.assets.load_portrait(s2["retrato"], (112, 112))
            if av:
                if m2:
                    av = av.copy()
                    av.fill((100, 100, 105, 255), special_flags=pygame.BLEND_RGBA_MULT)
                screen.blit(av, (r.x + 24, r.y + 8))
            draw_text(screen, e.font_tiny, s2["nombre"], (255, 255, 255) if not m2 else (150, 150, 155), (r.centerx, r.y + 126), center=True, shadow=False)
            if m2:
                st = self._img("sello_descartado", ancho=120, rot=-9)
                if st:
                    screen.blit(st, st.get_rect(center=(r.centerx, r.y + 78)))
            else:
                draw_text(screen, e.font_tiny, "sospechoso", (255, 210, 110), (r.centerx, r.y + 148), center=True, shadow=False)
        vivos = sum(1 for _s, m in estado if not m)
        draw_text(screen, e.font_small, f"Sospechosos: {vivos}/{len(SOSPECHOSOS)}", (220, 220, 230), (905, 664))
        if self.aviso_t > 0:
            pa = pygame.Rect(170, 640, 940, 56)
            draw_panel(screen, pa, (10, 14, 24), (120, 200, 230), 245, 10, 2)
            for j, l in enumerate(wrap_text(e.font_tiny, self.aviso, pa.w - 24)[:2]):
                draw_text(screen, e.font_tiny, l, (200, 240, 255), (pa.x + 12, pa.y + 8 + j * 20), shadow=False)
        if self.fase == "confirmar":
            sombra2 = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
            sombra2.fill((0, 0, 0, 150))
            screen.blit(sombra2, (0, 0))
            r = pygame.Rect(320, 220, 640, 270)
            draw_panel(screen, r, (20, 24, 34), (220, 190, 130), 250, 14, 3)
            draw_text(screen, e.font_big, f"¿Acusar a {self.sel['nombre']}?", (255, 255, 255), (r.centerx, r.y + 24), center=True)
            draw_text(screen, e.font_med, f"Pruebas: {n}/{PISTAS_MINIMAS}", (140, 240, 160) if listos else (255, 170, 140), (r.centerx, r.y + 90), center=True)
            if not listos:
                draw_text(screen, e.font_small, "Con tan pocas pruebas la acusación no se sostendrá.", (255, 170, 140), (r.centerx, r.y + 130), center=True)
            _boton(screen, e, self.rect_si, "Acusar", True, (130, 60, 60))
            _boton(screen, e, self.rect_no, "Volver", True, (60, 90, 130))


class ExplorableScene(Scene):
    """Escenario amplio con cámara suave, suelo transitable en 2.5D, colisiones, pistas, aliados y portales."""
    permite_hud = True
    PADRE = "oficina"

    def __init__(self, engine, clave, bg=None, world_w=ANCHO * 2, floor=(440, 705), margen=(50, 50), smin=0.8):
        super().__init__(engine)
        self.clave = clave
        self.bg = bg
        self.world_w = self.world_width = world_w
        self.floor_top, self.floor_bottom = floor
        self.x_min = margen[0]
        self.x_max = world_w - margen[1]
        self.smin = smin
        self.spawn_default = (160, self.floor_bottom - 50)
        self.player_x, self.player_y = float(self.spawn_default[0]), float(self.spawn_default[1])
        self.player_dir = "frente"
        self.player_anim = 0.0
        self.player_moving = False
        self.player_running = False
        self.cam_x = 0.0
        self.t = 0
        self.props, self.obstacles, self.luces = [], [], []
        self.npcs, self.portales, self.acciones, self.decor = [], [], [], []
        self.escondites = []
        self.pistas = [ClueSpot(engine, c) for c in CLUES if c["escena"] == clave]
        self.focus = None
        self.prompt = ""
        self._sombras = {}
        self.build()

    # --- construcción (cada escena la redefine) ---
    def build(self):
        pass

    def add_prop(self, nombre, x, y, k=ESCALA_PROPS, altura=None, bloquea=True, flip=False, decor=False, prof=20, col=0.85):
        """prof = fondo (px) de la huella de colision en el suelo; col = fraccion del ancho del sprite que bloquea."""
        p = Prop(self.engine, nombre, x, y, k, altura, flip)
        if p.img is None:
            return p
        (self.decor if decor else self.props).append(p)
        if bloquea:
            w = int(p.ancho * col)
            self.obstacles.append(pygame.Rect(int(x - w / 2), int(y - prof + 4), w, prof))
        return p

    def add_muro_diagonal(self, x0, y0, x1, y1, lado="izq", paso=16):
        """Colision para una pared en diagonal pintada en el fondo (de (x0,y0) a (x1,y1)): 'izq' bloquea hacia x=0
        y 'der' hacia el borde derecho del mundo. Asi Patrick no atraviesa las paredes inclinadas."""
        n = max(1, int(abs(y1 - y0) // paso))
        for i in range(n + 1):
            y = y0 + (y1 - y0) * i / n
            x = x0 + (x1 - x0) * i / n
            r = pygame.Rect(0, int(y), int(x), paso + 6) if lado == "izq" else \
                pygame.Rect(int(x), int(y), int(self.world_w - x), paso + 6)
            if r.width > 0:
                self.obstacles.append(r)

    def add_cartel(self, texto, x, y, ancho=None, color=(30, 60, 90)):
        p = Prop(self.engine, "", x, y)
        p.set_surface(self.engine.icons.cartel(texto, ancho, color))
        self.decor.append(p)
        return p

    def add_portal(self, zona, destino, etiqueta, **kw):
        p = Portal(zona, destino, etiqueta, **kw)
        self.portales.append(p)
        return p

    def add_accion(self, zona, etiqueta, fn):
        a = Accion(zona, etiqueta, fn)
        self.acciones.append(a)
        return a

    def add_npc(self, npc):
        self.npcs.append(npc)
        return npc

    def add_luz(self, nombre, x, y, ancho, alpha=120, parpadeo=False):
        self.luces.append(Luz(self.engine, nombre, x, y, ancho, alpha, parpadeo))

    # --- escondites ---
    def add_escondite(self, e):
        self.escondites.append(e)
        if e.clue:
            for c in self.pistas:
                if c.id == e.clue:
                    c.oculta = True
        return e

    def add_hot(self, nombre, zona, clue=None, vacio=None, area=None):
        """Zona del fondo que se puede registrar (sin sprite)."""
        return self.add_escondite(Escondite(self.engine, nombre, zona, clue=clue, vacio=vacio, area=area))

    def add_cont(self, tipo, x, y, altura, nombre, clue=None, vacio=None, bloquea=True,
                 puzzle=None, falsa=None, y_orden=None, zona=None):
        """Contenedor con sprite (papelera, caja, armario...) colocado en el suelo.
        puzzle: acertijo previo (PUZZLES). falsa: id de pista falsa (FALSAS). y_orden: orden de dibujado
        (objeto sobre una mesa). zona: rectangulo desde el que se alcanza (objetos en pared o sobre muebles)."""
        e = self.add_escondite(Escondite(self.engine, nombre, (x - 40, y - 24, 80, 44), sprite=tipo, x=x, y=y,
                                         altura=altura, clue=clue, vacio=vacio, alcance=0 if bloquea else 60))
        if e.img_c is None:
            return e
        e.puzzle, e.falsa, e.y_orden = puzzle, falsa, y_orden
        if zona:
            e.zona = pygame.Rect(zona)
        if bloquea:
            self.obstacles.append(pygame.Rect(e.rect_colision))
        return e

    def marcar_sutil(self, clue_id):
        for c in self.pistas:
            if c.id == clue_id:
                c.sutil = True

    def add_ascensor(self, x, base, destino, etiqueta, spawn, banner, sfx="ascensor", k=1.2):
        """Ascensor integrado en la pared: solo marco de acero + display + botonera (sin el parche de pared del sprite)."""
        e = self.engine
        mc = Prop(e, "ascensor_marco_cerrado", 0, 0, k).img
        ma = Prop(e, "ascensor_marco_abierto", 0, 0, k).img
        if mc is None:       # respaldo: sprites originales
            mc = Prop(e, "ascensor_cerrado", 0, 0, k).img
            ma = Prop(e, "ascensor_abierto", 0, 0, k).img
        else:
            dsp = Prop(e, "ascensor_display_cerrado", 0, 0, k).img
            btn = Prop(e, "ascensor_boton_cerrado", 0, 0, k).img
            if dsp:
                d = Prop(e, "", x, base - mc.get_height() - 8)
                d.set_surface(dsp)
                self.decor.append(d)
            if btn:
                b = Prop(e, "", x + mc.get_width() // 2 + btn.get_width() // 2 + 10, base - int(mc.get_height() * 0.38))
                b.set_surface(btn)
                self.decor.append(b)
        return self.add_portal((x - 100, base, 200, 255), destino, etiqueta, spawn=spawn, banner=banner, sfx=sfx,
                               img=mc, img_abierta=ma or mc, img_pos=(x, base))

    # --- utilidades ---
    def persp(self, y):
        t = clamp((y - self.floor_top) / max(1, self.floor_bottom - self.floor_top), 0.0, 1.0)
        return self.smin + (1.0 - self.smin) * t

    def draw_shadow(self, screen, x, y, k):
        w, h = int(78 * k), int(18 * k)
        s = self._sombras.get(w)
        if s is None:
            s = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.ellipse(s, (0, 0, 0, 85), s.get_rect())
            self._sombras[w] = s
        screen.blit(s, (int(x - w / 2), int(y - h / 2)))

    def foot_rect(self, x, y):
        return pygame.Rect(int(x) - 26, int(y) - 12, 52, 14)

    def puede_pisar(self, x, y):
        if x < self.x_min or x > self.x_max or y < self.floor_top or y > self.floor_bottom:
            return False
        r = self.foot_rect(x, y)
        if r.collidelist(self.obstacles) != -1:
            return False
        for n in self.npcs:
            if r.colliderect(n.foot_rect):
                return False
        return True

    def pos_inicial(self, spawn):
        if spawn == "mantener":
            return (self.player_x, self.player_y)
        if spawn == "fin":
            return (self.world_w - 260, self.floor_bottom - 50)
        if spawn == "inicio" or spawn is None:
            return self.spawn_default
        return spawn

    def on_enter(self):
        spawn = self.engine.take_spawn()
        x, y = self.pos_inicial(spawn)
        self.player_x, self.player_y = float(x), float(y)
        # si el punto cae dentro de un obstáculo, desplazarlo
        for _ in range(40):
            if self.puede_pisar(self.player_x, self.player_y):
                break
            self.player_y = min(self.floor_bottom, self.player_y + 12)
            self.player_x += 8
        self.cam_x = clamp(self.player_x - ANCHO / 2, 0, max(0, self.world_w - ANCHO))
        self.player_moving = False
        if spawn == "mantener":      # volver de opciones/ayuda: no repetir diálogos de entrada
            return
        self.engine.visitar(self.clave)
        self.al_entrar()

    def al_entrar(self):
        pass

    # --- bucle ---
    def update(self):
        self.t += 1
        bloqueado = self.engine.bloqueado()
        self.player_moving = False
        if not bloqueado:
            self._mover_jugador()
        for n in self.npcs:
            n.update(self, bloqueado)
        objetivo = clamp(self.player_x - ANCHO / 2, 0, max(0, self.world_w - ANCHO))
        self.cam_x += (objetivo - self.cam_x) * 0.12
        self.focus = None if bloqueado else self._buscar_foco()

    def _mover_jugador(self):
        keys = pygame.key.get_pressed()
        dx = (keys[pygame.K_RIGHT] or keys[pygame.K_d]) - (keys[pygame.K_LEFT] or keys[pygame.K_a])
        dy = (keys[pygame.K_DOWN] or keys[pygame.K_s]) - (keys[pygame.K_UP] or keys[pygame.K_w])
        self.player_running = bool(keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT] or self.engine.touch_run)
        if not dx and not dy and self.engine.touch:
            dx, dy = self.engine.touch_dir
        if not dx and not dy:
            return
        vel = 4.8 * (2.5 if self.player_running else 1.0)      # Ronda 9c: correr mas rapido (antes 1.8)
        n = math.hypot(dx, dy)
        vx, vy = dx / n * vel, dy / n * vel * 0.75
        if dx > 0:
            self.player_dir = "der"
        elif dx < 0:
            self.player_dir = "izq"
        elif dy > 0:
            self.player_dir = "frente"
        else:
            self.player_dir = "espalda"
        nx = self.player_x + vx
        if self.puede_pisar(nx, self.player_y):
            self.player_x = nx
            self.player_moving = True
        ny = self.player_y + vy
        if self.puede_pisar(self.player_x, ny):
            self.player_y = ny
            self.player_moving = True
        if self.player_moving:
            self.player_anim += (0.40 if self.player_running else 0.17) * getattr(self.engine, 'patrick_anim_k', 1.0)

    def _buscar_foco(self):
        px, py = self.player_x, self.player_y
        mejor = None
        for s in self.escondites:
            if s.revisado or (s.clue and self.engine.inventory.has_item(s.clue)):
                continue
            if s.zona.inflate(70, 30).collidepoint(px, py):
                d = abs(s.zona.centerx - px) + abs(s.zona.centery - py) * 0.6
                cand = (30 + d * 0.1, "escondite", s)
                mejor = cand if not mejor or cand[0] < mejor[0] else mejor
        for c in self.pistas:
            if c.oculta or self.engine.inventory.has_item(c.id):
                continue
            dx, dy = abs(c.x - px), abs(c.y - py)
            if dx < 100 and dy < 85:
                cand = (dx + dy * 0.6, "pista", c)
                mejor = cand if not mejor or cand[0] < mejor[0] else mejor
        for n in self.npcs:
            dx, dy = abs(n.x - px), abs(n.y - py)
            if dx < 135 and dy < 85 and (n.lines or n.rol):
                cand = (dx + dy * 0.6, "npc", n)
                mejor = cand if not mejor or cand[0] < mejor[0] else mejor
        for p in list(self.portales) + list(self.acciones):
            if p.zona.inflate(70, 30).collidepoint(px, py):
                cand = (60, "portal" if isinstance(p, Portal) else "accion", p)
                mejor = cand if not mejor or cand[0] < mejor[0] else mejor
        return (mejor[1], mejor[2]) if mejor else None

    # --- entrada ---
    def atajos(self, key):
        pass

    def volver(self):
        self.engine.change_scene(self.PADRE, spawn=self.spawn_al_volver())

    def spawn_al_volver(self):
        return None

    def handle_input(self, event):
        if self.check_map_click(event):
            return
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_e:
                self.interactuar()
            elif event.key == pygame.K_m:
                self.engine.change_scene("mapa")
            elif event.key == pygame.K_o:
                self.volver()
            else:
                self.atajos(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mundo = (event.pos[0] + int(self.cam_x), event.pos[1])
            for s in self.escondites:
                if not s.revisado and not (s.clue and self.engine.inventory.has_item(s.clue)) and s.area.collidepoint(mundo):
                    if self.focus and self.focus[1] is s:
                        self.registrar(s)
                    else:
                        self.engine.toast("Acércate más", "Camina hasta allí y pulsa [E] para registrar")
                    return
            for c in self.pistas:
                if c.oculta:
                    continue
                if not self.engine.inventory.has_item(c.id) and c.rect.inflate(30, 30).collidepoint(mundo):
                    if self.focus and self.focus[1] is c:
                        self.inspeccionar(c)
                    else:
                        self.engine.toast("Acércate más a la pista", "Camina hasta ella y pulsa [E]")
                    return

    def interactuar(self):
        if not self.focus:
            return
        tipo, obj = self.focus
        if tipo == "pista":
            self.inspeccionar(obj)
        elif tipo == "npc":
            self.hablar(obj)
        elif tipo == "portal":
            self.usar_portal(obj)
        elif tipo == "accion":
            obj.fn()
        elif tipo == "escondite":
            self.registrar(obj)

    def registrar(self, s):
        """Registrar un escondite: si guarda una pista se recoge; si no, Jane lo descarta."""
        if s.puzzle and not s.puzzle_ok:         # primero hay que resolver el acertijo
            self.engine.sfx("click")
            self.engine.abrir_overlay(PuzzleOverlay(self.engine, s.puzzle, lambda ok, s=s: self._tras_puzzle(s, ok)))
            return
        s.revisado = True
        self.engine.sfx("click")
        if s.falsa:
            self.engine.dar_falsa(s.falsa)
            return
        if s.clue:
            for c in self.pistas:
                if c.id == s.clue:
                    self.inspeccionar(c)
                    return
        self.engine.dialogue.load_sequence([{"speaker": "Patrick Jane", "text": s.vacio, "avatar": "patrick_jane"}])

    def _tras_puzzle(self, s, ok):
        if ok:
            s.puzzle_ok = True
            self.registrar(s)

    def hablar(self, npc):
        if getattr(npc, "al_hablar", None):        # NPC con comportamiento propio (p. ej. el reto de baloncesto)
            npc.pausa = 240
            npc.al_hablar(self, npc)
            return
        npc.pausa = 240
        dialogo = self.engine.dialogo_npc(npc)
        npc.talk_count += 1
        npc.visto_pistas = self.engine.inventory.count()
        self.engine.dialogue.load_sequence(dialogo)

    def usar_portal(self, p):
        if p.bloqueo:
            msg = p.bloqueo(self)
            if msg:
                self.engine.sfx("error")
                self.engine.dialogue.load_sequence(msg if isinstance(msg, list) else
                                                   [{"speaker": "Teresa Lisbon", "text": msg, "avatar": "lisbon_seria"}])
                return
        self.engine.sfx(p.sfx)
        if p.banner:       # ascensor/escalera: primero se disuelve la escena actual (pixelado) y luego se cambia
            self.engine.salida_t = self.engine.salida_len
            self.engine.salida_args = (p.destino, p.spawn, p.banner)
            return
        self.engine.change_scene(p.destino, spawn=p.spawn, banner=p.banner)

    def inspeccionar(self, c):
        d = c.data
        if not self.engine.inventory.add_item(c.id):
            return
        self.engine.sfx("pista")
        n = self.engine.inventory.count()
        self.engine.toast("Nueva pista: " + d["nombre"], f"Pistas {n}/{TOTAL_PISTAS}")
        seq = [{"speaker": "Patrick Jane", "text": d["jane"], "avatar": "patrick_jane"}]
        if c.id == "pista_despacho_carta":
            seq[0]["imagen"] = "pista_carta_n"      # la carta, vista de cerca
        fp = {"evidencia_taza": "fp_taza", "evidencia_notas_matematicas": "fp_cuaderno", "pista_oficina_sobre": "fp_sobre",
              "pista_archivo_expediente": "fp_expediente", "pista_pasillo_cables": "fp_cables",
              "pista_universidad_papelera": "fp_pase"}.get(c.id)
        if fp:
            seq[0]["imagen"] = fp
        seq.append(self.engine.reaccion_aliado(d, self))
        if n == PISTAS_MINIMAS:
            seq.append({"speaker": "Teresa Lisbon", "text": "{nombre}, con esto una acusación ya se sostendría. "
                        "Con esto ya hay pruebas suficientes para condenar. Descarta sospechosos y acusa cuando estés seguro.", "avatar": "lisbon_seria"})
        elif n == TOTAL_PISTAS:
            seq.append({"speaker": "Patrick Jane", "text": f"Las {TOTAL_PISTAS} pistas. No falta ninguna pieza. Hora de cerrar el caso.",
                        "avatar": "patrick_picaro"})
        self.engine.dialogue.load_sequence(seq)
        self.engine.guardar()

    # --- dibujo ---
    def _estado_jugador(self):
        d = self.player_dir
        if self.player_moving:
            if d in ("der", "izq"):
                return ("correr" if self.player_running else "der"), d == "izq"
            return ("frente" if d == "frente" else "espalda"), False
        return {"frente": "idle", "espalda": "idle_espalda", "der": "idle_lado", "izq": "idle_lado"}[d], d == "izq"

    def dibujar_jugador(self, screen, cam):
        estado, flip = self._estado_jugador()
        k = self.persp(self.player_y)
        self.draw_shadow(screen, self.player_x - cam, self.player_y, k)
        dlg = self.engine.dialogue
        if (dlg.is_active and dlg.current_dialogue and not self.player_moving
                and dlg.current_dialogue.get("speaker", "").startswith("Patrick") and self.engine.patrick_habla.tiene("habla")):
            hablando = dlg.chars < len(dlg.current_dialogue["text"])
            idx = (1 + (self.t // 7) % 4) if hablando else 0
            self.engine.patrick_habla.draw(screen, "habla", idx, self.player_x - cam, self.player_y,
                                           ALTURA_JUGADOR, k, self.player_dir == "izq")
            return
        idx = int(self.player_anim) if self.player_moving else 0
        self.engine.patrick.draw(screen, estado, idx, self.player_x - cam, self.player_y, ALTURA_JUGADOR, k, flip)

    def dibujar_fondo(self, screen, cam):
        if self.bg:
            if cam < 0 or self.bg.get_width() - cam < ANCHO or self.bg.get_height() < ALTO:
                screen.fill((0, 0, 0))
            screen.blit(self.bg, (-cam, 0))
        else:
            screen.fill((0, 0, 0))
            pygame.draw.rect(screen, (46, 52, 64), (0, 0, ANCHO, self.floor_top))
            pygame.draw.rect(screen, (92, 98, 108), (0, self.floor_top, ANCHO, ALTO - self.floor_top))

    def render(self, screen):
        cam = int(self.cam_x)
        self.dibujar_fondo(screen, cam)
        for p in self.decor:
            if -400 < p.x - cam < ANCHO + 400:
                p.draw(screen, cam)
        for po in self.portales:
            self._dibujar_portal(screen, po, cam)
        for l in self.luces:
            l.draw(screen, cam, self.t)
        ents = [(p.y, 0, p) for p in self.props]
        ents += [(c.y, 1, c) for c in self.pistas if not self.engine.inventory.has_item(c.id) and not c.oculta
                 and (not c.sutil or abs(c.x - self.player_x) < 260)]
        ents += [((s.y_orden if s.y_orden is not None else s.y), 0, s) for s in self.escondites if s.img_c]
        ents += [(n.y, 2, n) for n in self.npcs]
        ents.append((self.player_y, 3, None))
        ents.sort(key=lambda e: (e[0], e[1]))
        for _, tipo, obj in ents:
            if tipo == 0:
                if -400 < obj.x - cam < ANCHO + 400:
                    obj.draw(screen, cam)
            elif tipo == 1:
                screen.blit(obj.img, obj.img.get_rect(midbottom=(obj.x - cam, obj.y)))
            elif tipo == 2:
                obj.draw(screen, cam, self)
            else:
                self.dibujar_jugador(screen, cam)
        self.render_extra(screen, cam)
        self._dibujar_indicadores(screen, cam)
        self.draw_map_icon(screen)

    def render_extra(self, screen, cam):
        pass

    def _dibujar_portal(self, screen, po, cam):
        cerca = self.focus is not None and self.focus[1] is po
        img = po.img_abierta if (cerca and po.img_abierta) else po.img
        if img and po.img_pos:
            screen.blit(img, (po.img_pos[0] - img.get_width() // 2 - cam, po.img_pos[1] - img.get_height()))
        elif po.flecha and not img:
            z = po.zona
            a = 90 + int(60 * math.sin(self.t * 0.08))
            s = pygame.Surface((46, 46), pygame.SRCALPHA)
            pygame.draw.polygon(s, (255, 226, 120, a), [(23, 4), (44, 26), (30, 26), (30, 42), (16, 42), (16, 26), (2, 26)])
            if po.flecha_dir:
                s = pygame.transform.rotate(s, {"arriba": 0, "izq": 90, "der": -90, "abajo": 180}.get(po.flecha_dir, 0))
            elif po.zona.width >= 100 and po.destino:
                esq = -1 if z.centerx < self.world_w / 2 else 1
                if esq < 0:
                    s = pygame.transform.rotate(s, 90)
                else:
                    s = pygame.transform.rotate(s, -90)
            screen.blit(s, (z.centerx - 23 - cam, z.centery - 23))

    def _dibujar_indicadores(self, screen, cam):
        ic = self.engine.icons
        bob = math.sin(self.t * 0.1) * 4
        self.prompt = ""
        for c in self.pistas:
            if c.oculta or self.engine.inventory.has_item(c.id):
                continue
            d = abs(c.x - self.player_x)
            if d < 460 and not c.sutil:
                sx, sy = c.x - cam, c.y - c.img.get_height() // 2
                ic.destello(screen, sx + 16, sy - 16, self.t + c.x, 13)
                ic.destello(screen, sx - 18, sy + 6, self.t * 1.3 + c.x, 8)
                signo = ic.signo("!", (200, 40, 40)) if c.data["importante"] else ic.signo("?", (30, 60, 150))
                screen.blit(signo, (sx - 19, c.y - c.img.get_height() - 52 + bob))
            if self.focus and self.focus[1] is c:
                sx = c.x - cam
                screen.blit(ic.lupa(40), (sx + 22, c.y - c.img.get_height() - 30))
                self.prompt = "Inspeccionar: " + c.data["nombre"]
        for n in self.npcs:
            if self.focus and self.focus[1] is n:
                self.prompt = "Hablar con " + n.name
            if abs(n.x - self.player_x) < 420 or (self.focus and self.focus[1] is n):
                k = self.persp(n.y)
                top = n.y - n.altura_dibujada
                signo = ic.signo("!", (200, 40, 40)) if n.tiene_novedad() else ic.burbuja()
                screen.blit(signo, (n.x - cam - signo.get_width() // 2, top - 54 + bob))
        if self.focus and self.focus[0] == "escondite":
            esc = self.focus[1]
            z = esc.rect_visual or esc.zona
            screen.blit(ic.lupa(40), (z.centerx - cam - 20, max(6, z.top - 46) + bob))
            self.prompt = "Registrar: " + self.focus[1].nombre
        if self.focus and self.focus[0] in ("portal", "accion"):
            self.prompt = self.focus[1].etiqueta
            if self.focus[0] == "portal" and self.focus[1].bloqueo and self.focus[1].bloqueo(self):
                screen.blit(ic.candado(), (self.focus[1].zona.centerx - cam - 15, self.focus[1].zona.top - 40 + bob))
        if self.prompt:
            fuente = self.engine.font_med
            w = fuente.size(self.prompt)[0] + 100
            r = pygame.Rect(ANCHO // 2 - w // 2, ALTO - 62, w, 46)
            draw_panel(screen, r, alpha=225, radius=12, width=2)
            screen.blit(ic.tecla("E"), (r.x + 12, r.y + 4))
            draw_text(screen, fuente, self.prompt, (255, 236, 150), (r.x + 62, r.y + 11))


# ---------------------------------------------------------------------------
#  FONDOS GENERADOS EN CÓDIGO (pasillo de ascensores y archivo)
# ---------------------------------------------------------------------------
def fondo_pasillo(w):
    s = pygame.Surface((w, ALTO))
    top = 450
    for y in range(top):
        t = y / top
        pygame.draw.line(s, (int(lerp(172, 206, t)), int(lerp(166, 198, t)), int(lerp(150, 180, t))), (0, y), (w, y))
    pygame.draw.rect(s, (48, 54, 66), (0, 0, w, 46))
    for x in range(60, w, 320):
        pygame.draw.rect(s, (225, 225, 212), (x, 12, 170, 18), border_radius=3)
        pygame.draw.rect(s, (255, 255, 236), (x + 6, 16, 158, 10), border_radius=2)
    for x in range(0, w, 200):
        pygame.draw.line(s, (146, 140, 124), (x, 60), (x, top - 100), 2)
    pygame.draw.rect(s, (66, 88, 108), (0, top - 100, w, 100))
    pygame.draw.rect(s, (214, 209, 194), (0, top - 106, w, 8))
    pygame.draw.rect(s, (36, 44, 54), (0, top - 14, w, 14))
    y, fila = top, 0
    while y < ALTO:
        h = int(26 + (y - top) / 5)
        for x in range(-55 * (fila % 2), w, 110):
            base = (156, 164, 166) if ((x // 110) + fila) % 2 == 0 else (140, 148, 152)
            pygame.draw.rect(s, base, (x, y, 110, h))
            pygame.draw.rect(s, (108, 116, 122), (x, y, 110, h), 1)
        y += h
        fila += 1
    pygame.draw.rect(s, (56, 64, 92), (0, 548, w, 92))
    pygame.draw.rect(s, (200, 168, 88), (0, 548, w, 4))
    pygame.draw.rect(s, (200, 168, 88), (0, 636, w, 4))
    sombra = pygame.Surface((w, 60), pygame.SRCALPHA)
    for i in range(60):
        pygame.draw.line(sombra, (0, 0, 0, int(70 * (1 - i / 60))), (0, i), (w, i))
    s.blit(sombra, (0, top))
    return s


def fondo_archivo(w):
    import random
    rnd = random.Random(7)
    s = pygame.Surface((w, ALTO))
    top = 440
    s.fill((38, 44, 56))
    pygame.draw.rect(s, (28, 32, 42), (0, 0, w, 40))
    for x in range(20, w, 200):
        pygame.draw.rect(s, (72, 58, 44), (x, 60, 180, 372))
        pygame.draw.rect(s, (40, 30, 22), (x, 60, 180, 372), 3)
        for fila in range(5):
            y = 68 + fila * 72
            pygame.draw.rect(s, (30, 24, 18), (x + 6, y + 62, 168, 6))
            bx = x + 10
            while bx < x + 166:
                bw = rnd.randint(12, 26)
                bh = rnd.randint(38, 58)
                col = rnd.choice([(176, 150, 98), (150, 128, 84), (110, 120, 140), (130, 70, 60), (200, 190, 160)])
                pygame.draw.rect(s, col, (bx, y + 62 - bh, bw, bh))
                pygame.draw.rect(s, (30, 24, 18), (bx, y + 62 - bh, bw, bh), 1)
                bx += bw + 2
    pygame.draw.rect(s, (22, 26, 34), (0, top - 12, w, 12))
    y, fila = top, 0
    while y < ALTO:
        h = int(22 + (y - top) / 6)
        for x in range(-90 * (fila % 2), w, 180):
            tono = rnd.randint(-10, 10)
            pygame.draw.rect(s, (112 + tono, 82 + tono, 56 + tono // 2), (x, y, 180, h))
            pygame.draw.rect(s, (62, 44, 30), (x, y, 180, h), 1)
        y += h
        fila += 1
    sombra = pygame.Surface((w, ALTO), pygame.SRCALPHA)
    sombra.fill((0, 0, 20, 70))
    s.blit(sombra, (0, 0))
    return s


# ---------------------------------------------------------------------------
#  CINEMÁTICA Y MAPA (conservadas)
# ---------------------------------------------------------------------------
class CinematicScene(Scene):
    def __init__(self, engine):
        super().__init__(engine)
        self.steps = [
            {"img": "cinematica_1", "speaker": "Narrador", "text": "En la universidad de ciencias, la noche parecía tranquila...", "avatar": "narrador"},
            {"img": "cinematica_2", "speaker": "Narrador", "text": "Hasta que encontraron al decano en su despacho. La causa oficial: un infarto.", "avatar": "narrador"},
            {"img": "cinematica_3", "speaker": "Patrick Jane", "text": "Patrick Jane observó la taza. Algo no encajaba.", "avatar": "patrick_cafe"},
            {"img": "cinematica_4", "speaker": "Patrick Jane", "text": "Una sonrisa de confusión. Un parpadeo asimétrico. No era un infarto.", "avatar": "patrick_jane"},
            {"img": "cinematica_5", "speaker": "Teresa Lisbon", "text": "Teresa Lisbon analizó las muestras, aunque dudaba de los métodos de Jane.", "avatar": "lisbon_pensando"},
            {"img": "cinematica_6", "speaker": "Narrador", "text": f"{TOTAL_PISTAS} pistas, ninguna a la vista. Una verdad. Cada detalle importa.", "avatar": "narrador"},
            {"img": "cinematica_7", "speaker": "Narrador", "text": "Biblioteca, laboratorio, hospital y el edificio principal: cada lugar oculta una parte del misterio.", "avatar": "narrador"},
            {"img": "cinematica_8", "speaker": "Narrador", "text": "El Dr. Derivada. Una mente brillante... y una sonrisa demasiado fría.", "avatar": "narrador"}
        ]
        self.current_index = 0
        self.full_text = ""
        self.displayed_text = ""
        self.text_index = 0
        self.anim_timer = 0.0
        self.bg = None
        self.load_current_step()

    def on_enter(self):
        self.current_index = 0
        self.load_current_step()

    def load_current_step(self):
        if self.current_index < len(self.steps):
            step = self.steps[self.current_index]
            self.bg = self.engine.assets.load_image(step["img"], (ANCHO, ALTO), folder_hint="cinematicas")
            if not self.bg:
                self.bg = self.engine.assets.load_image("portada", (ANCHO, ALTO))
            self.speaker = step["speaker"]
            self.full_text = step["text"]
            self.avatar_name = step["avatar"]
            self.displayed_text = ""
            self.text_index = 0
            self.anim_timer = 0.0
        else:
            self.terminar()

    def terminar(self):
        self.engine.empezar_investigacion()

    def handle_input(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.terminar()
            elif event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_e):
                if self.text_index < len(self.full_text):
                    self.displayed_text = self.full_text
                    self.text_index = len(self.full_text)
                else:
                    self.current_index += 1
                    self.load_current_step()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            pygame.event.post(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0, unicode=" "))

    def update(self):
        if self.text_index < len(self.full_text):
            self.anim_timer += self.engine.velocidad_texto() * 0.5
            while self.anim_timer >= 1 and self.text_index < len(self.full_text):
                self.anim_timer -= 1
                self.text_index += 1
                self.displayed_text = self.full_text[:self.text_index]

    def render(self, screen):
        screen.fill((0, 0, 0))
        if self.bg:
            screen.blit(self.bg, (0, 0))
        box_rect = pygame.Rect(50, ALTO - 165, ANCHO - 100, 145)
        draw_panel(screen, box_rect, (15, 15, 25), (220, 190, 130), 235, 12, 3)
        avatar = self.engine.assets.load_portrait(self.avatar_name, (110, 110)) or \
            self.engine.assets.load_portrait("narrador", (110, 110))
        if avatar:
            screen.blit(avatar, (box_rect.x + 20, box_rect.y + 17))
        draw_text(screen, self.engine.font_med, self.speaker, (250, 210, 110), (box_rect.x + 145, box_rect.y + 14))
        for i, l in enumerate(wrap_text(self.engine.font_med, self.displayed_text, box_rect.width - 190)[:3]):
            screen.blit(self.engine.font_med.render(l, True, (255, 255, 255)), (box_rect.x + 145, box_rect.y + 52 + i * 28))
        draw_text(screen, self.engine.font_small, "[Espacio] continuar   [Esc] saltar", (180, 180, 190),
                  (box_rect.right - 20, box_rect.bottom - 24), right=True)


class MapScene(Scene):
    mostrar_contador = True

    def __init__(self, engine):
        super().__init__(engine)
        self.bg = self.engine.assets.load_image("mapa_mundo", (ANCHO, ALTO))     # mapa actualizado
        self.nuevo = self.bg is not None
        if not self.bg:
            self.bg = self.engine.assets.load_image("mapa", (ANCHO, ALTO))
        if not self.bg:
            self.bg = self.engine.assets.load_image("mapa.jpeg", (ANCHO, ALTO))
        sx, sy = ANCHO / MAPA_BASE[0], ALTO / MAPA_BASE[1]
        conv = lambda t: pygame.Rect(int(t[0] * sx), int(t[1] * sy), int(t[2] * sx), int(t[3] * sy))
        self.zonas = {k: (conv(z["label"]), conv(z["edificio"]), z["destino"]) for k, z in MAPA_ZONAS.items()}
        self.hover = None
        self.rect_interro = pygame.Rect(ANCHO - 270, ALTO - 58, 240, 42)
        self.rect_volver = pygame.Rect(ANCHO - 420, ALTO - 58, 130, 42)

    def zona_en(self, pos):
        for k, (lab, edi, _d) in self.zonas.items():
            if lab.collidepoint(pos) or edi.collidepoint(pos):
                return k
        return None

    def ir_zona(self, k):
        self.engine.sfx("click")
        self.engine.change_scene(self.zonas[k][2])

    def volver(self):
        e = self.engine
        e.change_scene(e.escena_previa if e.escena_previa not in ("mapa", "menu", None) else "oficina")

    def handle_input(self, event):
        e = self.engine
        if event.type == pygame.MOUSEMOTION:
            self.hover = self.zona_en(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            k = self.zona_en(event.pos)
            if k:
                self.ir_zona(k)
            elif self.rect_interro.collidepoint(event.pos):
                e.sfx("click")
                e.ir_a_interrogatorio()
            elif self.rect_volver.collidepoint(event.pos):
                self.volver()
        elif event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_1, pygame.K_KP1):
                e.change_scene("biblioteca")
            elif event.key in (pygame.K_2, pygame.K_KP2):
                e.change_scene("laboratorio")
            elif event.key in (pygame.K_3, pygame.K_KP3):
                e.change_scene("hospital")
            elif event.key in (pygame.K_4, pygame.K_KP4):
                e.change_scene("oficina")
            elif event.key in (pygame.K_5, pygame.K_KP5):
                e.ir_a_interrogatorio()
            elif event.key in (pygame.K_6, pygame.K_KP6):
                e.change_scene("universidad")
            elif event.key in (pygame.K_7, pygame.K_KP7):
                e.change_scene("archivo")
            elif event.key in (pygame.K_8, pygame.K_KP8):
                e.change_scene("despacho_decano")
            elif event.key in (pygame.K_o, pygame.K_m):
                self.volver()

    def _conteo(self, tecla):
        e = self.engine
        for t, _n, escenas in ZONAS_MAPA:
            if t == tecla:
                total = sum(1 for c in CLUES if c["escena"] in escenas)
                hechas = sum(1 for c in CLUES if c["escena"] in escenas and e.inventory.has_item(c["id"]))
                return hechas, total
        return 0, 0

    def render(self, screen):
        screen.fill((0, 0, 0))
        e = self.engine
        if self.bg:
            screen.blit(self.bg, (0, 0))
        else:
            screen.blit(e.font_med.render("No se pudo cargar 'mapa'. Revisa la carpeta fondos.", True, (255, 100, 100)), (50, 50))
        if self.nuevo:
            for k, (lab, edi, _d) in self.zonas.items():
                hechas, total = self._conteo(k)
                if k != "4" and total:       # contador real (tapa el "(0/5)" dibujado en la imagen)
                    col = self.bg.get_at((lab.x + 6, lab.bottom - 6))[:3]
                    pygame.draw.rect(screen, col, (lab.x + 4, lab.y + int(lab.h * 0.5), lab.w - 8, int(lab.h * 0.45)))
                    txt = f"({hechas}/{total})"
                    c = (120, 235, 150) if hechas == total else (140, 200, 255)
                    surf = e.font_small.render(txt, True, c)
                    screen.blit(surf, (lab.centerx - surf.get_width() // 2, lab.y + int(lab.h * 0.56)))
                if self.hover == k:
                    pygame.draw.rect(screen, (255, 226, 120), lab.inflate(6, 6), 3, border_radius=6)
                    pygame.draw.rect(screen, (255, 226, 120), edi, 2, border_radius=6)
            bloq = e.inventory.count() < INTERROGATORIO_ABIERTO_DESDE
            for r, txt, ok in ((self.rect_interro, "[5] Interrogatorio" + (" 🔒" if False else (" (bloqueado)" if bloq else "")), not bloq),
                               (self.rect_volver, "[O] Volver", True)):
                over = r.collidepoint(pygame.mouse.get_pos())
                draw_panel(screen, r, (60, 52, 30) if (over and ok) else (20, 20, 30), (250, 214, 120) if ok else (110, 100, 80), 235, 8, 2)
                draw_text(screen, e.font_small, txt, (255, 236, 160) if ok else (150, 150, 150), (r.centerx, r.y + 11), center=True)
            return
        partes = []
        for tecla, nombre, escenas in ZONAS_MAPA:
            total = sum(1 for c in CLUES if c["escena"] in escenas)
            hechas = sum(1 for c in CLUES if c["escena"] in escenas and e.inventory.has_item(c["id"]))
            partes.append(f"[{tecla}] {nombre} {hechas}/{total}")
        partes.append("[5] Interrogatorio" + ("" if e.inventory.count() >= INTERROGATORIO_ABIERTO_DESDE else " (bloqueado)"))
        partes.append("[O] Volver")
        box_info = pygame.Rect(30, ALTO - 70, ANCHO - 60, 50)
        draw_panel(screen, box_info, (20, 20, 30), (200, 180, 120), 235, 8, 2)
        txt = "   ".join(partes)
        screen.blit(self.engine.font_small.render(txt, True, (255, 230, 150)), (box_info.x + 16, box_info.y + 15))


# ---------------------------------------------------------------------------
#  ESCENARIOS EXPLORABLES
# ---------------------------------------------------------------------------
class OfficeScene(ExplorableScene):
    PADRE = "mapa"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_oficial", stretch=1.5)
        super().__init__(engine, "oficina", bg, w, floor=(445, 705), margen=(60, 60), smin=0.82)

    def build(self):
        e = self.engine
        self.spawn_default = (300, 610)
        pass  # (quitada a peticion) self.add_prop("mob_planta", 1180, 500, k=1.3)
        self.add_prop("mob_archivador_a", 1330, 500, k=1.3)
        self.add_prop("mob_archivador_b", 1420, 500, k=1.3)
        pass  # (quitado por exceso de objetos) self.add_prop("escena_marcador_3", 700, 650, k=1.2, bloquea=False, decor=True)
        pass  # (quitado por exceso de objetos) self.add_prop("escena_cinta_poste", 520, 615, k=1.2, bloquea=False, decor=True)
        self.add_cartel("CBI · ASCENSORES", 1745, 150, 220)
        # Ascensor integrado en la pared lisa del fondo (antes: sprite con parche de pared en x=1790)
        # a = Prop(e, "ascensor_cerrado", 0, 0, 1.2).img ; b = Prop(e, "ascensor_abierto", 0, 0, 1.2).img
        self.add_ascensor(1745, 442, "pasillo_ascensores", "Subir al pasillo de ascensores", (400, 610),
                          "Piso 11 · Pasillo de ascensores")
        # escondites (las pistas ya no estan a la vista)
        self.add_cont("papelera", 1500, 478, 85, "Papelera", clue="pista_oficina_sobre", bloquea=False)   # escondida junto a los archivadores
        self.marcar_sutil("pista_oficina_sobre")
        pass  # (quitado por exceso de objetos) self.add_cont("caja_archivo", 520, 565, 62, "Caja de archivo", vacio="Solo facturas de papelería de hace dos años.")
        pass  # (quitado a peticion) self.add_cont("armario", 1030, 505, 150, "Armario", vacio="Material de oficina. Ni rastro de sobres.")
        pass  # (quitado por exceso de objetos) self.add_cont("planta", 250, 520, 140, "Maceta", vacio="Tierra, una colilla y ninguna pista.")
        self.add_npc(WalkingNPC(e, "Teresa Lisbon", e.lisbon, 900, 1380, 590, target_h=280,
                                portrait="lisbon_seria", pose="idle", rol="lisbon", speed=0.9))

    def al_entrar(self):
        e = self.engine
        pistas = e.inventory.count()
        if not e.progreso["tutorial"]:
            e.progreso["tutorial"] = True
            e.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "Bienvenido a la oficina principal, {nombre}.", "avatar": "patrick_jane"},
                {"speaker": "Patrick Jane", "text": "Muévete con WASD o las flechas. [E] interactúa, [Z] abre el cuaderno de pistas y [M] el mapa.", "avatar": "patrick_cafe"},
                {"speaker": "Teresa Lisbon", "text": f"Hay {TOTAL_PISTAS} pistas repartidas por el campus, y ninguna está a la vista: revisa papeleras, cajones y armarios.", "avatar": "lisbon_seria"},
                {"speaker": "Patrick Jane", "text": "Los ascensores del fondo conducen al resto del edificio. ¡Investiga con atención!", "avatar": "patrick_jane"},
            ])
        elif pistas >= PISTAS_MINIMAS:
            e.toast("Pruebas suficientes", "Ya puedes condenar al culpable")


class HallScene(ExplorableScene):
    """Pasillo de ascensores: conecta la oficina, el archivo, la sala de investigación y el interrogatorio."""
    PADRE = "oficina"

    def __init__(self, engine):
        w = 2700
        super().__init__(engine, "pasillo_ascensores", fondo_pasillo(w), w, floor=(455, 705), margen=(60, 60), smin=0.84)

    def build(self):
        e = self.engine
        self.spawn_default = (400, 610)
        base = 458

        def bloqueo_interrogatorio(scene):
            if e.inventory.count() >= INTERROGATORIO_ABIERTO_DESDE:
                return None
            return [{"speaker": "Teresa Lisbon", "text": f"La sala está precintada, {{nombre}}. Necesitamos al menos {PISTAS_MINIMAS} pistas "
                     f"({e.inventory.count()}/{PISTAS_MINIMAS}) para presionar al sospechoso.", "avatar": "lisbon_seria"}]

        el_a, el_b = Prop(e, "ascensor_cerrado", 0, 0, 1.2).img, Prop(e, "ascensor_abierto", 0, 0, 1.2).img
        self.add_cartel("ASCENSOR A · OFICINA", 390, 95, 260)
        self.add_ascensor(390, base, "oficina", "Bajar a la oficina CBI", (1745, 620), "Piso 10 · Oficina CBI")
        self.add_cartel("ASCENSOR B · ARCHIVO", 760, 95, 270)
        self.add_ascensor(760, base, "archivo", "Bajar al archivo del sótano", (330, 620), "Sótano · Archivo")
        pd = Prop(e, "puerta_doble_cerrada", 0, 0, 1.4).img
        pda = Prop(e, "puerta_doble_abierta", 0, 0, 1.4).img
        self.add_cartel("SALA DE INVESTIGACIÓN", 1330, 118, 300, (70, 50, 30))
        self.add_portal((1230, base, 200, 250), "sala_investigacion", "Entrar a la sala de investigación",
                        spawn=(200, 650), img=pd, img_abierta=pda, img_pos=(1330, base))
        pre = Prop(e, "puerta_precintada", 0, 0, 1.4).img
        cer = Prop(e, "puerta_cerrada", 0, 0, 1.4).img
        abierta = Prop(e, "puerta_abierta", 0, 0, 1.4).img
        self.puerta_cerrada, self.puerta_precintada = cer, pre
        self.add_cartel("INTERROGATORIOS", 1980, 118, 250, (80, 30, 30))
        self.portal_interro = self.add_portal((1890, base, 180, 250), "interrogatorio", "Entrar a la sala de interrogatorios",
                                              spawn=(200, 650), bloqueo=bloqueo_interrogatorio,
                                              img=pre, img_abierta=abierta, img_pos=(1980, base))
        sal = Prop(e, "puerta_salida", 0, 0, 1.4).img
        self.add_cartel("SALIDA · MAPA", 2500, 118, 220, (20, 90, 50))
        self.add_portal((2410, base, 180, 250), "mapa", "Salir del edificio (mapa)", img=sal, img_pos=(2500, base))
        # mobiliario y escenografía con colisión
        self.add_prop("mob_planta", 1020, 492, k=1.2)
        self.add_prop("mob_archivador_a", 1640, 492, k=1.3)
        pass  # (quitado por exceso de objetos) self.add_prop("mob_archivador_b", 1730, 492, k=1.3)
        pass  # (quitado por exceso de objetos) self.add_prop("mob_planta", 2280, 492, k=1.2)
        pass  # (quitado por exceso de objetos) self.add_prop("cuerda_barrera", 1700, 560, k=1.2, bloquea=False, decor=True)
        self.add_prop("flecha_suelo_brillo", 1330, 600, k=0.8, bloquea=False, decor=True)
        self.add_prop("pista_huellas_b", 1560, 655, k=1.0, bloquea=False, decor=True)
        self.add_luz("luz_aplique_pared", 1120, 150, 150, 70)
        self.add_luz("luz_aplique_pared", 2190, 150, 150, 70)
        # (a peticion) se quita la caja electrica del pasillo: solo queda la del sotano. Los cables cortados se guardan en el armario de mantenimiento
        self.add_hot("Botonera del ascensor", (840, 458, 90, 50), clue="pista_pasillo_cables", area=(850, 300, 55, 90))
        pass  # (quitada a peticion) self.add_cont("caja_electrica", 2150, 530, 125, "Caja de conexiones del ascensor", clue="pista_pasillo_cables", bloquea=False)
        self.marcar_sutil("pista_pasillo_cables")
        self.marcar_sutil("pista_pasillo_huellas")
        self.add_cont("papelera", 1120, 645, 85, "Papelera", vacio="Vasos de café y un ticket de aparcamiento.")
        self.add_npc(WalkingNPC(e, "Teresa Lisbon", e.lisbon, 1530, 1530, 640, target_h=280,
                                portrait="lisbon_pensando", pose="libreta", rol="lisbon"))

    def al_entrar(self):
        if self.engine.inventory.count() >= INTERROGATORIO_ABIERTO_DESDE:
            self.portal_interro.img = self.puerta_cerrada
        else:
            self.portal_interro.img = self.puerta_precintada
        if "hall" not in self.engine.visitadas:
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "El pasillo de ascensores. Aquí empieza y termina todo el edificio.", "avatar": "patrick_jane"},
                {"speaker": "Teresa Lisbon", "text": "Investigación a la derecha, archivo en el ascensor B. Y esa puerta precintada no se abre sin pruebas.", "avatar": "lisbon_seria"},
            ])
            self.engine.visitadas.add("hall")


class InvestigationScene(ExplorableScene):
    PADRE = "pasillo_ascensores"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_investigacion_nueva", alternos=["esena_investigacion"], zoom=1.3)   # Ronda 9c: fondo ampliado
        super().__init__(engine, "sala_investigacion", bg, w, floor=(485, 708), margen=(60, 60), smin=0.92)

    def build_objetos(self):
        """Sala de investigacion (fondo ampliado x1.3): laboratorio con los objetos de la hoja nueva (Ronda 9c).
        Se quitaron el escritorio y el tablero de corcho. Las pistas siguen en elementos pintados del fondo."""
        e = self.engine
        self.spawn_default = (300, 640)
        self.add_portal((10, 490, 170, 215), "pasillo_ascensores", "Salir al pasillo de ascensores", spawn=(1330, 640))
        pass  # (quitado Ronda 9c) self.add_cont("s_escritorio", 370, 655, 150, "Escritorio", vacio="...")
        pass  # (quitado Ronda 9c) self.add_cont("s_tablero", 920, 665, 135, "Tablero de corcho", vacio="...", bloquea=False)
        pass  # (quitado Ronda 9c) self.add_cont("s_cajas_b", 1290, 660, 95, "Cajas de evidencias", vacio="...")
        # --- laboratorio ---
        self.add_cont("lab_estante", 470, 550, 185, "Estante metálico", vacio="Rejillas vacías y polvo. Alguien retiró todo hace tiempo.")
        yb = 565
        self.add_cont("lab_banco", 980, yb, 230, "Banco de laboratorio", vacio="Instrumentos limpios y calibrados. Aquí solo se analiza; no se esconde nada.",
                      y_orden=yb - 140)
        self.add_prop("ob_lab_microscopio", 912, yb - 115, altura=92, bloquea=False)
        self.add_prop("ob_lab_computadora", 985, yb - 115, altura=84, bloquea=False)
        self.add_prop("ob_lab_tubos", 1052, yb - 115, altura=78, bloquea=False)
        yv = 555
        self.add_cont("lab_vitrina", 1500, yv, 185, "Vitrina de laboratorio", vacio="Material de vidrio bajo llave. Nada fuera de su sitio.", y_orden=yv - 190)
        self.add_prop("ob_lab_centrifuga", 1445, yv - 181, altura=64, bloquea=False)
        self.add_prop("ob_lab_petri", 1550, yv - 181, altura=44, bloquea=False)
        for _x, _y, _w in ((470, 550, 240), (980, yb, 190), (1500, yv, 225)):      # no se puede pasar por detras de los muebles
            self.obstacles.append(pygame.Rect(_x - _w // 2, 485, _w, _y - 485))
        # Ronda 9c: pistas escondidas en elementos pintados del fondo (antes estaban en muebles muy evidentes)
        self.add_hot("Caja de empalmes", (620, 495, 170, 55), clue="evidencia_adn", area=(676, 126, 48, 58))
        self.add_hot("Cartel de advertencia", (1660, 495, 170, 55), clue="pista_investigacion_tablero", area=(1700, 290, 44, 52))
        self.add_hot("Planilla de turnos", (790, 495, 120, 55), vacio="Turnos tachados y firmas de guardias. Nada que ver con el caso.", area=(810, 290, 40, 50))
        self.add_hot("Rejilla de ventilación", (1130, 495, 140, 55), vacio="Aire frío y polvo. Nadie ha tocado esta rejilla en años.", area=(986, 130, 60, 46))
        self.add_prop("ob_s_extintor", 1900, 520, altura=100, bloquea=False, decor=True)
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 1740, 2100, 660, target_h=290,
                                portrait="kim_cho", pose="tablilla", rol="cho", speed=1.0))

    def build(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        e = self.engine
        self.spawn_default = (200, 650)
        self.add_portal((40, 585, 150, 123), "pasillo_ascensores", "Salir al pasillo de ascensores", spawn=(1330, 640))
        self.add_cartel("SALA DE INVESTIGACIÓN", 560, 120, 300, (70, 50, 30))
        self.add_luz("luz_lampara_techo", 1050, 0, 260, 95, parpadeo=True)
        pass  # (quitado por exceso de objetos) self.add_prop("escena_cinta_poste", 760, 668, k=1.2, bloquea=False, decor=True)
        pass  # (quitado por exceso de objetos) self.add_prop("escena_marcador_1", 930, 690, k=1.1, bloquea=False, decor=True)
        pass  # (quitado por exceso de objetos) self.add_prop("escena_marcador_2", 1010, 698, k=1.1, bloquea=False, decor=True)
        self.add_cont("corcho", 360, 612, 150, "Tablero de corcho", clue="pista_investigacion_tablero", bloquea=False)
        self.add_cont("escritorio", 1180, 645, 120, "Escritorio", clue="evidencia_adn")
        pass  # (quitado por exceso de objetos) self.add_cont("archivador", 800, 640, 170, "Archivador", vacio="Expedientes antiguos sin relación con el caso.")
        pass  # (quitado por exceso de objetos) self.add_cont("papelera", 2000, 655, 85, "Papelera", vacio="Solo envoltorios de comida rápida.")
        self.add_cont("armario", 2600, 630, 150, "Armario", vacio="Chalecos y linternas. Nada escondido.")
        pass  # (quitado por exceso de objetos) self.add_cont("caja", 1700, 655, 70, "Caja de evidencias", vacio="Bolsas de evidencia vacías y etiquetadas.")
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 1360, 1640, 660, target_h=290,
                                portrait="kim_cho", pose="tablilla", rol="cho", speed=1.0))


class ArchiveScene(ExplorableScene):
    PADRE = "pasillo_ascensores"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_sotano")
        self.nuevo = bg is not None      # fondo nuevo del sotano; si falta, se usa el generado en codigo
        if self.nuevo:
            super().__init__(engine, "archivo", bg, w, floor=(472, 712), margen=(60, 60), smin=0.84)
        else:
            w = 2500
            super().__init__(engine, "archivo", fondo_archivo(w), w, floor=(450, 705), margen=(60, 60), smin=0.84)

    def build_objetos(self):
        """Sotano con fondo nuevo (vacio): objetos recortados de la hoja (casilleros, estanterias, tablero...)."""
        e = self.engine
        self.spawn_default = (330, 620)
        self.add_portal((180, 470, 270, 120), "pasillo_ascensores", "Subir las escaleras al pasillo",
                        spawn=(760, 620), banner="Piso 11 · Pasillo de ascensores", sfx="puerta", flecha_dir="arriba")
        self.add_prop("ob_s_extintor", 490, 505, altura=80, bloquea=False, decor=True)
        self.add_cont("s_lockers", 680, 490, 235, "Casilleros", vacio="Ropa de trabajo y un candado oxidado. Ninguna pista.")
        self.add_cont("s_estanteria_a", 960, 490, 245, "Estantería de carpetas", clue="pista_archivo_expediente")
        self.add_cont("s_estanteria_b", 1330, 490, 215, "Estantería de cajas", vacio="Cajas selladas con fecha de 2009.")
        self.add_prop("ob_s_tablero", 1570, 305, altura=110, bloquea=False, decor=True)
        self.add_cont("s_escritorio", 1570, 508, 190, "Mesa de trabajo", vacio="Una lámpara encendida y notas sin sentido. Alguien trabajó aquí hace poco.")
        self.add_cont("s_papelera", 1790, 602, 90, "Papelera", vacio="Papeles triturados y un vaso roto. Nada útil.", bloquea=False)
        self.add_cont("caja_electrica_n", 1985, 492, 400, "Caja de fusibles", clue="pista_archivo_tarjeta", bloquea=False,
                      puzzle="fusibles")   # movida a la izquierda para que se vea entera; pegada a la pared, a la derecha de la puerta
        self.add_cont("s_baul", 1960, 650, 65, "Baúl militar", vacio="Material de oficina viejo.", falsa="falsa_llave")
        pass  # (quitada Ronda 9c a peticion) self.add_cont("s_puerta", 1817, 478, 300, "Puerta 104", vacio="Puerta 104: un trastero vacío, cerrado desde hace años. Nada que ver con el caso.",                       bloquea=False, zona=(1740, 520, 160, 120))     # animacion de apertura sobre la puerta pintada del fondo
        self.add_cont("s_caja_carton", 1110, 655, 62, "Caja de cartón", vacio="Facturas y carpetas sin rotular. Nada útil.")
        self.add_cont("s_comoda", 1250, 648, 100, "Cómoda de cajones", vacio="Cinta, clavos y un martillo. Nada fuera de lugar.")
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 960, 1240, 660, target_h=290,
                                portrait="kim_cho", pose="linterna", rol="cho", speed=1.0))

    def build_nuevo(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        e = self.engine
        self.spawn_default = (330, 620)
        self.add_portal((180, 470, 270, 120), "pasillo_ascensores", "Subir las escaleras al pasillo",
                        spawn=(760, 620), banner="Piso 11 · Pasillo de ascensores", sfx="puerta", flecha_dir="arriba")
        self.add_hot("Casilleros", (490, 470, 290, 60), area=(480, 200, 300, 270),
                     vacio="Ropa de trabajo y un candado oxidado. Ninguna pista.")
        self.add_hot("Estantería de carpetas", (800, 470, 290, 60), area=(800, 160, 290, 310), clue="pista_archivo_expediente")
        self.add_hot("Baúl verde", (1125, 470, 100, 50), area=(1120, 400, 110, 70), vacio="Uniformes viejos y naftalina.")
        self.add_hot("Mesa de trabajo", (1270, 470, 350, 60), area=(1265, 290, 360, 180),
                     vacio="Una lámpara encendida y notas sin sentido. Alguien trabajó aquí hace poco.")
        self.add_hot("Cajas apiladas", (1620, 470, 80, 50), area=(1620, 350, 75, 120), vacio="Material de oficina viejo.")
        self.add_hot("Papelera", (1910, 470, 80, 50), area=(1910, 385, 75, 85), clue="pista_archivo_tarjeta")
        self.add_hot("Cajas del rincón", (60, 470, 100, 50), area=(0, 350, 140, 120), vacio="Cajas selladas con fecha de 2009.")
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 1420, 1700, 650, target_h=290,
                                portrait="kim_cho", pose="linterna", rol="cho", speed=1.0))

    def build(self):
        if self.nuevo:
            self.build_nuevo()
            return
        e = self.engine
        self.spawn_default = (260, 620)
        el_b = Prop(e, "ascensor_abierto", 0, 0, 1.2).img
        self.add_portal((90, 450, 190, 255), "pasillo_ascensores", "Subir al pasillo de ascensores",
                        spawn=(760, 620), banner="Piso 11 · Pasillo de ascensores", sfx="ascensor",
                        img=el_b, img_pos=(190, 456))
        self.add_cartel("ARCHIVO · SÓTANO", 380, 135, 240)
        # filas de archivadores (colisiones) dejando pasillos libres
        for x in (560, 650, 1250, 1340, 1430, 1900, 1990):
            self.add_prop("mob_archivador_a" if (x // 90) % 2 else "mob_archivador_b", x, 500, k=1.3)
        for x, y in ((820, 590), (1620, 590), (2260, 580)):
            self.add_prop("mob_casillero", x, y, k=1.1)
        self.add_prop("mob_cajas_palet", 1100, 560, k=1.2)
        self.add_prop("mob_rack_servidores", 2350, 510, k=1.2)
        self.add_prop("escena_cinta_poste", 1500, 670, k=1.1, bloquea=False, decor=True)
        for x in (700, 1450, 2150):
            self.add_luz("luz_lampara_techo", x, 0, 280, 80)
        self.add_luz("luz_linterna_haz", 1640, 380, 300, 100)
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 1420, 1700, 650, target_h=290,
                                portrait="kim_cho", pose="linterna", rol="cho", speed=1.0))


class InterrogationScene(ExplorableScene):
    PADRE = "pasillo_ascensores"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esenario_interrogatorio_cbi")
        self.nuevo = bg is not None      # sala C.B.I. nueva; si falta, se usa el fondo anterior
        if self.nuevo:
            super().__init__(engine, "interrogatorio", bg, w, floor=(535, 712), margen=(60, 60), smin=0.92)
        else:
            bg, w = crear_fondo_ajustado(engine, "esenario_interrogatorio", stretch=1.9)
            super().__init__(engine, "interrogatorio", bg, w, floor=(480, 708), margen=(60, 60), smin=0.9)

    def build_nuevo(self):
        e = self.engine
        self.spawn_default = (210, 680)
        self.add_portal((20, 540, 190, 170), "pasillo_ascensores", "Salir al pasillo de ascensores",
                        spawn=(1980, 640), flecha_dir="izq")
        pass  # (quitado Ronda 9c: el fondo nuevo esta vacio; mesa y sillas ahora son objetos aparte) self.obstacles.append(pygame.Rect(455, 575, 415, 60))     # mesa
        pass  # (quitado Ronda 9c) self.obstacles.append(pygame.Rect(340, 565, 130, 55))     # silla izquierda
        pass  # (quitado Ronda 9c) self.obstacles.append(pygame.Rect(850, 565, 140, 55))     # silla derecha
        # Ronda 9c: fondo nuevo de la sala con sus objetos aparte (cada uno con su colision para que Patrick no los atraviese)
        self.add_prop("ob_i_silla", 450, 640, altura=150, prof=26, col=0.55)
        self.add_prop("ob_i_silla", 830, 640, altura=150, prof=26, col=0.55, flip=True)
        self.add_prop("ob_i_mesa", 640, 655, altura=175, prof=48, col=0.9)
        self.add_prop("ob_i_archivador", 1165, 585, altura=185, prof=30, col=0.9)
        self.add_accion((470, 662, 340, 50), "Acusar al culpable", self.acusar)
        self.add_npc(WalkingNPC(e, "Teresa Lisbon", e.lisbon, 250, 250, 610, target_h=280,
                                portrait="lisbon_seria", pose="brazos", rol="lisbon"))
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 880, 1030, 620, target_h=290,
                                portrait="kim_cho", pose="quieto", rol="cho", speed=1.0))

    def build(self):
        if self.nuevo:
            self.build_nuevo()
            return
        e = self.engine
        self.spawn_default = (200, 650)
        mw = self.world_w
        self.add_portal((40, 480, 150, 228), "pasillo_ascensores", "Salir al pasillo de ascensores", spawn=(1980, 640))
        self.obstacles.append(pygame.Rect(int(mw * 0.30), 500, int(mw * 0.42), 70))
        self.add_luz("luz_foco_techo", int(mw * 0.52), 0, 300, 70)
        self.add_luz("luz_lampara_techo", int(mw * 0.50), 0, 340, 100, parpadeo=True)
        self.add_accion((int(mw * 0.30), 560, int(mw * 0.42), 148), "Acusar al culpable", self.acusar)
        self.add_npc(WalkingNPC(e, "Teresa Lisbon", e.lisbon, 330, 330, 650, target_h=280,
                                portrait="lisbon_seria", pose="brazos", rol="lisbon"))
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, mw - 470, mw - 190, 650, target_h=290,
                                portrait="kim_cho", pose="quieto", rol="cho", speed=1.0))

    def acusar(self):
        # Ronda 9b: se puede acusar desde el principio; el resultado depende de las pruebas reunidas
        self.engine.abrir_overlay(AccusationOverlayFicha(self.engine, self._tras_acusacion))
        return
        if self.engine.inventory.count() < PISTAS_MINIMAS:
            self.engine.dialogue.load_sequence([{"speaker": "Teresa Lisbon",
                                                 "text": "Todavía no tenemos pruebas suficientes, {nombre}.", "avatar": "lisbon_seria"}])
            return
        self.engine.sfx("puerta")
        self.engine.change_scene("resuelto")

    def _tras_acusacion(self, ok):
        if ok:       # culpable acusado con pruebas suficientes: gana
            self.engine.sfx("puerta")
            e_ = self.engine
            e_.abrir_overlay(PersecucionOverlay(e_, lambda ok_: e_.change_scene("resuelto")))      # Ronda 9c: persecucion final

    def al_entrar(self):
        self.engine.dialogue.load_sequence([
            {"speaker": "Patrick Jane", "text": "La sala de interrogatorios. Siéntate frente a la mesa cuando quieras acusar, {nombre}.", "avatar": "patrick_picaro"},
            {"speaker": "Teresa Lisbon", "text": f"Llevamos {self.engine.inventory.count()}/{TOTAL_PISTAS} pistas. Puedes acusar a quien quieras, pero cada pista descarta sospechosos y necesitas al menos {PISTAS_MINIMAS} pruebas para condenar. Si te equivocas, o acusas sin pruebas, pierdes. Acércate a la mesa y pulsa [E].", "avatar": "lisbon_seria"},
        ])


class LibraryScene(ExplorableScene):
    PADRE = "oficina"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_biblioteca")
        super().__init__(engine, "biblioteca", bg, w, floor=(522, 705), margen=(60, 60), smin=0.85)

    def build_objetos(self):
        """Biblioteca con fondo nuevo (vacio): objetos recortados de la hoja, cada uno con su colision."""
        e = self.engine
        self.spawn_default = (200, 640)
        self.add_portal((40, 520, 140, 185), "oficina", "Volver a la oficina", spawn=(1300, 620))
        self.add_luz("luz_ventana", 1080, 120, 300, 55)
        # alfombras (sin colision)
        self.add_prop("ob_b_alfombra_grande", 1100, 700, altura=190, bloquea=False, decor=True)
        self.add_prop("ob_b_alfombra_larga", 330, 705, altura=90, bloquea=False, decor=True)
        self.add_prop("ob_b_alfombra_b", 1960, 700, altura=105, bloquea=False, decor=True)
        # zona de lectura izquierda
        self.add_cont("b_sillon_a", 190, 615, 150, "Sillón de lectura", vacio="Entre los cojines, solo migas y un marcapáginas.")
        self.add_cont("b_mesa_lectura", 320, 645, 125, "Mesita con lámpara", clue="evidencia_taza")
        self.add_cont("b_sillon_b", 450, 615, 150, "Sillón de lectura", vacio="Entre los cojines, solo monedas sueltas.")
        self.add_prop("ob_b_atizadores", 140, 560, altura=95, bloquea=False)
        self.add_prop("ob_b_pantalla_chimenea", 60, 585, altura=75, bloquea=False)
        self.add_prop("ob_b_puf_a", 650, 670, altura=70)
        self.add_cont("b_libros_banco", 860, 600, 85, "Libros de aspecto antiguo", clue="evidencia_notas_matematicas", bloquea=False,
                      puzzle="criptex")
        # centro: escritorio del bibliotecario
        self.add_cont("b_escritorio", 1100, 620, 240, "Escritorio del bibliotecario", vacio="Fichas de préstamo. Ninguna sospechosa.", falsa="falsa_reloj")
        self.add_cont("b_libro", 760, 690, 55, "Libro sobre el suelo", vacio="Una novela de misterio con el final arrancado. Casi graciosa.", bloquea=False)
        self.add_cont("b_alfombra", 1260, 700, 70, "Alfombra enrollada", vacio="Solo polvo debajo de la alfombra. Nada escondido.", bloquea=False)
        # derecha
        self.add_cont("b_globo", 1420, 585, 150, "Globo terráqueo", vacio="Gira sin ruido. Ningún país tiene un doble fondo.")
        self.add_prop("ob_b_puf_b", 1330, 672, altura=70)
        self.add_cont("b_reloj", 1570, 552, 255, "Reloj de pie", vacio="Marca las seis y diez. El péndulo no esconde nada.")
        self.add_cont("b_busto", 1710, 568, 150, "Busto de mármol", vacio="Un busto de mármol. Pesa una tonelada y no oculta nada.")
        self.add_cont("b_sillon_c", 1880, 615, 150, "Sillón de lectura", vacio="Entre los cojines, solo monedas sueltas.")
        self.add_prop("ob_b_lampara", 2030, 600, altura=110)
        self.add_hot("Chimenea", (60, 500, 80, 50), area=(0, 420, 100, 140), vacio="Cenizas frías. Alguien quemó papeles, pero ya no queda nada legible.")
        self.add_hot("Escalera", (430, 545, 170, 50), area=(410, 320, 190, 220), vacio="Solo polvo en los peldaños.")
        if e.gato.frames:
            gato = self.add_npc(WalkingNPC(
                e, "Gato", e.gato, 650, 1000, 690,
                ["Miau.", "Miau, miau. (Parece que le gustas.)", "Se frota contra tu pierna y ronronea."],
                target_h=46, portrait="gato_retrato", pose="idle", speed=0.5))
            gato.frame_ticks = 10
        nieves = self.add_npc(WalkingNPC(
            e, "Nathalia", e.nieves, 900, 1700, 650,
            ["¡Hola {nombre}! Estoy patrullando y buscando más pistas por aquí.",
             "La hora de la muerte en el informe no coincide con la autopsia.",
             "Acércate a las notas y a la taza y pulsa [E] para llevarlas al inventario."],
            target_h=280, portrait="secundario_nieves", pose="idle", speed=2.2))
        nieves.frame_ticks = 8

    def build(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        e = self.engine
        self.spawn_default = (200, 620)
        self.add_portal((40, 470, 140, 235), "oficina", "Volver a la oficina", spawn=(1300, 620))
        self.obstacles.append(pygame.Rect(930, 480, 330, 40))
        self.add_luz("luz_ventana", 1110, 120, 300, 55)
        # Plantas retiradas por peticion (no se veian bien):
        # self.add_prop("mob_planta", 420, 520, k=1.2)
        # self.add_prop("mob_planta", 1900, 520, k=1.2)
        nieves = self.add_npc(WalkingNPC(
            e, "Nathalia", e.nieves, 800, 1600, 600,
            ["¡Hola {nombre}! Estoy patrullando y buscando más pistas por aquí.",
             "La hora de la muerte en el informe no coincide con la autopsia.",
             "Acércate a las notas y a la taza y pulsa [E] para llevarlas al inventario."],
            target_h=280, portrait="secundario_nieves", pose="idle", speed=2.2))
        nieves.frame_ticks = 8       # paso acorde a la velocidad: ya no "patina" al caminar
        self.add_hot("Mesita con lámpara", (1450, 540, 170, 60), area=(1465, 440, 140, 110), clue="evidencia_taza")
        self.add_hot("Sillones de lectura", (620, 540, 250, 55), area=(610, 440, 260, 110),
                     vacio="Entre los cojines, solo migas y un marcapáginas.")
        self.add_cont("libro_hueco", 1030, 512, 60, "Libro de aspecto antiguo", clue="evidencia_notas_matematicas", bloquea=False)
        self.add_hot("Chimenea", (60, 500, 80, 50), area=(0, 420, 100, 140), vacio="Cenizas frías. Alguien quemó papeles, pero ya no queda nada legible.")
        self.add_hot("Mesa de lectura", (120, 550, 260, 60), area=(110, 470, 270, 100), vacio="Libros de historia y una lupa olvidada.")
        self.add_hot("Escalera", (430, 545, 170, 50), area=(410, 320, 190, 220), vacio="Solo polvo en los peldaños.")
        self.add_hot("Escritorio del bibliotecario", (910, 600, 330, 60), area=(908, 490, 332, 110), vacio="Fichas de préstamo. Ninguna sospechosa.")
        self.add_hot("Busto de mármol", (1340, 515, 90, 50), area=(1360, 440, 45, 75), vacio="Un busto de mármol. Pesa una tonelada y no oculta nada.")
        self.add_hot("Sillones de la derecha", (1700, 550, 280, 50), area=(1715, 470, 270, 85), vacio="Entre los cojines, solo monedas sueltas.")


class LabScene(ExplorableScene):
    PADRE = "oficina"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_laboratorio", espejo=1)
        super().__init__(engine, "laboratorio", bg, w, floor=(492, 705), margen=(60, 60), smin=0.85)

    def build_objetos(self):
        """Laboratorio con fondo nuevo (vacio): objetos recortados de la hoja del laboratorio."""
        e = self.engine
        self.spawn_default = (200, 630)
        self.add_portal((20, 490, 150, 215), "oficina", "Volver a la oficina", spawn=(1300, 620))
        self.add_cont("l_tanque", 340, 520, 235, "Tanque de contención", vacio="Una silueta flotando en líquido azul. Mejor no mirarla mucho.")
        self.add_cont("l_mesa_quimica", 640, 520, 165, "Mesa de química", vacio="Probetas ordenadas y un mechero apagado. Aquí no hay nada oculto.", falsa="falsa_huella")
        self.add_cont("l_escritorio_pc", 930, 525, 170, "Estación de análisis", vacio="Una red neuronal dibujada en pantalla. Nada que podamos usar.")
        self.add_cont("l_mesa_incubadora", 1210, 525, 175, "Incubadora", vacio="Girada a mano hace poco, pero vacía.")
        self.add_cont("l_brazo_robot", 1470, 522, 170, "Brazo robótico", vacio="Apagado. Ningún cajón, ningún doble fondo.")
        self.add_cont("l_carro", 790, 672, 120, "Carro de instrumental", clue="evidencia_tubo_ensayo", bloquea=False, puzzle="engranajes")
        self.marcar_sutil("evidencia_tubo_ensayo")      # escondida en la bandeja inferior del carro: sin destellos
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 930, 1210, 650, target_h=290,
                                portrait="kim_cho", pose="linterna", rol="cho", speed=1.0))

    def build(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        e = self.engine
        self.spawn_default = (200, 620)
        self.add_portal((40, 470, 140, 235), "oficina", "Volver a la oficina", spawn=(1300, 620))
        self.add_luz("luz_linterna_haz", 1080, 380, 300, 90)
        self.add_prop("mob_cajas_palet", 520, 560, k=1.2)
        self.add_cont("caja", 790, 575, 70, "Caja de reactivos", vacio="Reactivos sellados. Ninguno nos interesa.")
        self.add_cont("frasco", 900, 455, 62, "Frasco ámbar", clue="evidencia_tubo_ensayo", bloquea=False)
        self.add_cont("balanza", 700, 455, 75, "Balanza de precisión", vacio="Calibrada ayer. Sin residuos en el plato.", bloquea=False)
        self.add_cont("centrifuga", 1230, 455, 70, "Centrífuga", vacio="Girada a mano hace poco, pero vacía.", bloquea=False)
        self.add_cont("baul", 1180, 615, 70, "Baúl metálico", vacio="Matraces vacíos y guantes viejos.")
        pass  # (quitado por exceso de objetos) self.add_cont("papelera", 330, 625, 85, "Papelera", vacio="Papel de filtro usado.")
        self.add_cont("armario", 1500, 520, 150, "Armario", vacio="Bata de laboratorio y gafas de protección.")
        pass  # (quitado por exceso de objetos) self.add_cont("caja_archivo", 1020, 545, 62, "Caja de archivo", vacio="Informes de seguridad de 2015.")
        self.add_npc(WalkingNPC(e, "Kim Cho", e.cho, 910, 1190, 640, target_h=290,
                                portrait="kim_cho", pose="linterna", rol="cho", speed=1.0))

    def al_entrar(self):
        if "lab" not in self.engine.visitadas:
            self.engine.visitadas.add("lab")
            self.engine.dialogue.load_sequence([
                {"speaker": "Kim Cho", "text": "Laboratorio asegurado, Jane. Todo lo que encuentres lo analizo aquí mismo.", "avatar": "kim_cho"}])


class HospitalScene(ExplorableScene):
    PADRE = "oficina"

    def __init__(self, engine):
        # Ronda 9b: la habitacion nueva (esena_hospital_102) es la primera sala del hospital, donde esta el medico
        bg, w = crear_fondo_ajustado(engine, "esena_hospital_102", alternos=["esena_hospital", "pasillo_hospital"])
        super().__init__(engine, "hospital", bg, w, floor=(505, 712), margen=(60, 60), smin=0.85)

    def build(self):
        e = self.engine
        self.spawn_default = (160, 630)
        self.add_portal((1090, 520, 160, 120), "pasillo_hospital", "Entrar al pasillo del hospital", spawn=(160, 620), flecha_dir="arriba")
        self.add_muro_diagonal(250, 497, 0, 600, "izq")       # paredes inclinadas pintadas en el fondo
        self.add_muro_diagonal(1085, 497, 1280, 585, "der")
        self.add_cont("h_cama", 345, 600, 178, "Cama de hospital", vacio="Sábanas arrugadas: alguien durmió aquí hace poco. Nada oculto.")
        self.add_cont("h_gabinete", 520, 572, 125, "Gabinete médico", vacio="Gasas, guantes y un termómetro. Nada de interés.", falsa="falsa_carta")
        self.add_cont("h_botiquin", 645, 345, 105, "Botiquín de pared", vacio="Vendas, suero y analgésicos. Nada que ver con el caso.",
                      bloquea=False, zona=(580, 520, 130, 100))
        self.add_cont("h_persianas", 955, 352, 122, "Persianas", vacio="Las persianas dejan pasar la luz. Nada escondido tras ellas.",
                      bloquea=False, zona=(890, 520, 130, 100))
        self.add_cont("h_carrito", 840, 645, 125, "Carrito médico", vacio="Instrumental limpio y ordenado. Nada fuera de lugar.", bloquea=False)
        self.add_npc(WalkingNPC(
            e, "Médico", e.medico, 380, 1000, 690,
            ["¡Hola {nombre}! Bienvenido a la entrada del hospital.",
             "Los informes médicos oficiales dicen que fue un infarto...",
             "Cruza la puerta de la derecha, acércate bien y presiona [E] para entrar al pasillo."],
            target_h=275, portrait="medico_frente", pose="idle", speed=1.1))

    def al_entrar(self):
        if "hospital" not in self.engine.visitadas:
            self.engine.visitadas.add("hospital")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "Hemos llegado al hospital. Investiga la sala de entrada.", "avatar": "patrick_jane"},
                {"speaker": "Patrick Jane", "text": "La puerta de la derecha lleva al pasillo.", "avatar": "patrick_jane"}])


class HospitalCorridorScene(ExplorableScene):
    PADRE = "hospital"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "pasillo_hospital", alternos=["esena_hospital"])
        super().__init__(engine, "pasillo_hospital", bg, w, floor=(470, 705), margen=(60, 60), smin=0.85)

    def build(self):
        self.spawn_default = (160, 620)
        self.add_portal((40, 470, 120, 235), "hospital", "Volver a la entrada del hospital", spawn="fin")
        # pediatría es la primera sala (como estaba); la habitación privada se alcanza desde el fondo de pediatría
        self.add_portal((self.world_w - 300, 470, 240, 235), "esena_hospital_2", "Entrar a pediatría", spawn=(160, 620))

    def spawn_al_volver(self):
        return "fin"

    def al_entrar(self):
        if "pasillo_h" not in self.engine.visitadas:
            self.engine.visitadas.add("pasillo_h")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "Estamos en el pasillo del hospital. Avanza hasta el fondo para llegar a pediatría.", "avatar": "patrick_jane"}])


class HospitalInteriorScene(ExplorableScene):
    PADRE = "pasillo_hospital"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_hospital_2")
        super().__init__(engine, "esena_hospital_2", bg, w, floor=(458, 705), margen=(60, 60), smin=0.85)

    def build_objetos(self):
        """Pediatria con fondo nuevo (vacio): objetos recortados de la hoja infantil."""
        self.spawn_default = (160, 620)
        self.add_portal((40, 440, 120, 265), "pasillo_hospital", "Volver al pasillo", spawn="fin")
        self.add_portal((self.world_w - 300, 440, 240, 265), "esena_hospital_3", "Entrar a la habitación privada", spawn=(1770, 650))
        self.add_muro_diagonal(454, 463, 40, 660, "izq")
        self.add_muro_diagonal(1969, 481, 2205, 717, "der")
        self.add_prop("ob_p_alfombra_puzzle", 1450, 700, altura=150, bloquea=False, decor=True)
        self.add_prop("ob_p_colchoneta_cojines", 540, 700, altura=105, bloquea=False, decor=True)
        self.add_prop("ob_p_cuadro", 1020, 330, altura=105, bloquea=False, decor=True)
        self.add_cont("p_librero_verde", 600, 528, 185, "Librería", vacio="Cuentos infantiles con las esquinas dobladas.")
        self.add_cont("p_estante_lila", 810, 528, 165, "Estantería de juguetes", vacio="Cubos de colores y un osito. Nada más.")
        self.add_cont("p_cama_barco", 1030, 612, 215, "Cama con forma de barco", vacio="Sábanas limpias. Quien dormía aquí no dejó nada.")
        self.add_cont("p_mesita_monitor", 1260, 560, 150, "Mesita con monitor", vacio="Un monitor apagado y cajones sin llave. Vacíos.")
        self.add_cont("p_estante_blanco", 1510, 528, 165, "Estante de cubos", vacio="Juguetes de madera. Ni rastro de papeles.")
        self.add_cont("p_carro", 1770, 562, 190, "Carrito de monitor", clue="pista_hospital_informe", bloquea=False, puzzle="llaves")
        self.add_prop("ob_p_oso", 1450, 672, altura=95, bloquea=False)
        self.add_prop("ob_p_camion", 1560, 690, altura=45, bloquea=False, decor=True)
        self.add_prop("ob_p_taburete", 1160, 668, altura=80, bloquea=False)
        e = self.engine
        if e.enfermera.frames:
            enf = self.add_npc(WalkingNPC(
                e, "Enfermera Clara", e.enfermera, 700, 1150, 690,
                ["Perdone, esta planta es solo para personal... ah, usted es el consultor.",
                 "El carrito del monitor lo revisan cada noche. Esa noche alguien lo movió.",
                 "Tiene una cerradura de tres llaves: primero la estrella, después el triángulo y por último el círculo.",
                 "Yo solo hago mi ronda. Pero hay un informe que no debería estar ahí."],
                target_h=275, portrait="secundario_enfermera", pose="idle", speed=1.4))
            enf.frame_ticks = 9

    def build_habitacion_102(self):
        """Primera habitacion del hospital (fondo nuevo, una sola pantalla) con los objetos animados de la hoja nueva."""
        e = self.engine
        self.spawn_default = (160, 630)
        self.add_portal((10, 560, 150, 152), "pasillo_hospital", "Volver al pasillo", spawn="fin", flecha_dir="izq")
        self.add_portal((1090, 520, 160, 120), "esena_hospital_3", "Entrar a la habitación privada", spawn=(1770, 650), flecha_dir="arriba")
        self.add_muro_diagonal(250, 497, 0, 600, "izq")       # paredes inclinadas pintadas en el fondo
        self.add_muro_diagonal(1085, 497, 1280, 585, "der")
        self.add_cont("h_cama", 345, 600, 178, "Cama de hospital", vacio="Sábanas arrugadas: alguien durmió aquí hace poco. Nada oculto.")
        self.add_cont("h_gabinete", 520, 572, 125, "Gabinete médico", vacio="Gasas, guantes y un termómetro. Nada de interés.", falsa="falsa_carta")
        self.add_cont("h_botiquin", 645, 345, 105, "Botiquín de pared", vacio="Vendas, suero y analgésicos. Nada que ver con el caso.",
                      bloquea=False, zona=(580, 520, 130, 100))
        self.add_cont("h_persianas", 955, 352, 122, "Persianas", vacio="Las persianas dejan pasar la luz. Nada escondido tras ellas.",
                      bloquea=False, zona=(890, 520, 130, 100))
        self.add_cont("h_carrito", 840, 645, 125, "Carrito médico", clue="pista_hospital_informe", bloquea=False, puzzle="llaves")
        if e.enfermera.frames:
            enf = self.add_npc(WalkingNPC(
                e, "Enfermera Clara", e.enfermera, 420, 760, 690,
                ["Perdone, esta planta es solo para personal... ah, usted es el consultor.",
                 "El carrito del monitor lo revisan cada noche. Esa noche alguien lo movió.",
                 "Si va a abrir el carrito, recuerde el orden de la cerradura: primero la estrella, después el triángulo y por último el círculo.",
                 "Yo solo hago mi ronda. Pero hay un informe que no debería estar ahí."],
                target_h=275, portrait="secundario_enfermera", pose="idle", speed=1.4))
            enf.frame_ticks = 9

    def build(self):
        self.build_objetos()       # pediatria como estaba (Ronda 9b: la habitacion 102 nueva es ahora la entrada del hospital)
        return
        self.build_habitacion_102()       # (version de la ronda 9, ya no se usa aqui: ahora vive en HospitalScene)
        return
        self.spawn_default = (160, 620)
        self.add_portal((40, 440, 120, 265), "pasillo_hospital", "Volver al pasillo", spawn="fin")
        self.add_portal((self.world_w - 300, 440, 240, 265), "esena_hospital_3", "Entrar a la habitación privada", spawn=(160, 620))
        self.add_hot("Carrito de monitor", (790, 500, 130, 60), area=(790, 357, 125, 145), clue="pista_hospital_informe")
        self.add_hot("Estantería de juguetes", (450, 500, 250, 50), area=(450, 330, 250, 170), vacio="Cubos de colores y un osito. Nada más.")
        self.add_hot("Cama con forma de barco", (920, 640, 330, 60), area=(920, 330, 330, 310), vacio="Sábanas limpias. Quien dormía aquí no dejó nada.")
        self.add_hot("Estante de cubos", (1520, 490, 260, 50), area=(1520, 310, 260, 180), vacio="Juguetes de madera. Ni rastro de papeles.")
        self.add_hot("Librería", (60, 520, 190, 60), area=(30, 450, 190, 150), vacio="Cuentos infantiles con las esquinas dobladas.")

    def spawn_al_volver(self):
        return "fin"

    def al_entrar(self):
        if "h2" not in self.engine.visitadas:
            self.engine.visitadas.add("h2")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "Pediatría. Un lugar demasiado alegre para guardar un secreto tan oscuro.", "avatar": "patrick_jane"}])


class HospitalRoomScene3(ExplorableScene):
    PADRE = "esena_hospital_2"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_hospital_3")
        super().__init__(engine, "esena_hospital_3", bg, w, floor=(468, 705), margen=(60, 60), smin=0.85)

    def build_objetos(self):
        """Habitacion privada 104 con fondo nuevo (vacio): objetos recortados de la hoja del hospital."""
        self.spawn_default = (1770, 650)
        self._puerta = self.add_portal((1760, 560, 190, 150), "pasillo_hospital", "Salir al pasillo", spawn=(1750, 640))
        # paredes inclinadas y panel de cristal pintados en el fondo: colision para que no se atraviesen
        self.add_muro_diagonal(300, 458, 40, 650, "izq")
        self.add_muro_diagonal(1690, 470, 1990, 712, "der")
        for i in range(7):
            self.obstacles.append(pygame.Rect(1345 + i * 22, 505 + i * 22, 46, 24))
        self.add_prop("ob_h_cabecera", 730, 398, altura=62, bloquea=False, decor=True)
        self.add_prop("ob_h_tv", 1030, 340, altura=108, bloquea=False, decor=True)
        self.add_cont("h_mesita_micro", 430, 545, 150, "Mesita con microondas", vacio="Un monitor viejo y un cajón vacío.")
        self.add_cont("h_suero", 570, 585, 300, "Soporte de suero", vacio="Las bolsas están vacías. Alguien las cambió hace poco.")
        self.add_cont("h_cama", 740, 612, 250, "Cama de hospital", vacio="Sábanas limpias. Quien dormía aquí no dejó nada.")
        self.add_cont("h_rack_monitor", 920, 590, 280, "Monitor de constantes", vacio="La pantalla marca una línea plana. Está desconectado.")
        self.add_cont("h_carro_bandeja", 1110, 620, 175, "Carrito con bandeja", clue="pista_hospital_vidrio", bloquea=False)
        self.add_cont("h_escritorio", 1610, 552, 205, "Escritorio de la enfermera", vacio="Un monitor apagado y una taza vacía. Ningún papel.")
        self.add_prop("ob_h_papelera", 360, 610, altura=62, bloquea=False)

    def build(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        self.spawn_default = (160, 620)
        self.add_portal((40, 445, 120, 260), "esena_hospital_2", "Volver a pediatría", spawn="fin")
        self.add_hot("Bajo la cama", (740, 640, 350, 60), area=(735, 330, 350, 310), clue="pista_hospital_vidrio")
        self.add_hot("Mesita izquierda", (600, 550, 140, 50), area=(615, 400, 120, 150), vacio="Un retrato y una pastillera vacía.")
        self.add_hot("Mesita derecha", (1085, 550, 140, 50), area=(1085, 400, 130, 150), vacio="La lámpara funciona. El cajón está vacío.")
        self.add_hot("Sillón", (1390, 630, 250, 50), area=(1385, 400, 255, 230), vacio="Entre los cojines, una moneda y nada más.")
        self.add_hot("Librero", (315, 555, 230, 50), area=(315, 180, 225, 375), vacio="Tratados de matemáticas con dedicatoria del decano.")
        self.add_hot("Maceta", (60, 650, 150, 50), area=(30, 450, 190, 250), vacio="Un helecho bien cuidado. Tierra limpia.")

    def spawn_al_volver(self):
        return "fin"

    def al_entrar(self):
        p = getattr(self, "_puerta", None)
        if p is not None:       # la puerta devuelve a donde vinimos: pasillo (primera habitación) o pediatría
            if self.engine.escena_previa == "esena_hospital_2":
                p.destino, p.etiqueta, p.spawn = "esena_hospital_2", "Volver a pediatría", "fin"
            else:
                p.destino, p.etiqueta, p.spawn = "esena_hospital_2", "Volver a pediatría", "fin"
        if "h3" not in self.engine.visitadas:
            self.engine.visitadas.add("h3")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "La habitación privada del decano. Examina cada rincón.", "avatar": "patrick_jane"}])


# ---------------------------------------------------------------------------
#  UNIVERSIDAD Y DESPACHO DEL DECANO (escenarios nuevos)
# ---------------------------------------------------------------------------
class UniversityScene(ExplorableScene):
    """Fachada de la universidad: entrada al edificio, cancha y vuelta al mapa."""
    PADRE = "mapa"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_universidad")
        super().__init__(engine, "universidad", bg, w, floor=(560, 712), margen=(60, 60), smin=0.86)

    def build(self):
        self.spawn_default = (860, 650)
        self.add_portal((700, 560, 320, 110), "universidad_pasillo", "Entrar al edificio de la universidad",
                        spawn=(300, 650), sfx="puerta", flecha_dir="arriba")
        self.add_portal((1560, 560, 150, 150), "universidad_cancha", "Ir a la cancha", spawn=(240, 640), flecha_dir="der")
        self.add_cartel("CANCHA  →", 1560, 500, 200, (30, 90, 60))      # indica la entrada a la cancha
        self.add_portal((30, 560, 130, 150), "mapa", "Volver al mapa", flecha_dir="izq")
        self.add_hot("Papelera", (470, 548, 70, 40), area=(475, 465, 60, 85), vacio="Vasos de café vacíos.")
        self.add_hot("Papelera", (1195, 548, 70, 40), area=(1198, 465, 55, 85), clue="pista_universidad_papelera")
        self.add_hot("Banco", (110, 545, 230, 40), area=(100, 490, 230, 60), vacio="Una chicle pegado y poco más.")
        self.add_hot("Banco", (1350, 545, 200, 40), area=(1350, 470, 200, 80), vacio="Solo hojas secas bajo el banco.")
        self.add_hot("Base del letrero", (60, 545, 330, 40), area=(60, 345, 340, 200), vacio="El letrero es de piedra maciza. Nada oculto.")

    def al_entrar(self):
        if "uni" not in self.engine.visitadas:
            self.engine.visitadas.add("uni")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "La universidad. Un lugar donde todo el mundo sabe algo y nadie dice nada.", "avatar": "patrick_jane"},
                {"speaker": "Teresa Lisbon", "text": "Entra al edificio por las escaleras. La cancha queda a la derecha, {nombre}.", "avatar": "lisbon_seria"}])


class UniversityHallScene(ExplorableScene):
    PADRE = "universidad"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_universidad_pasillo")
        super().__init__(engine, "universidad_pasillo", bg, w, floor=(580, 712), margen=(60, 60), smin=0.85)

    def build_pasillo_uni(self):
        """Pasillo con fondo nuevo (vacio): bancos, plantas, tablones... como objetos aparte con su colision."""
        e = self.engine
        self.spawn_default = (300, 650)
        self.obstacles.append(pygame.Rect(1800, 560, 225, 75))          # casilleros pintados del fondo (derecha)
        self.add_portal((30, 600, 170, 112), "universidad", "Salir al patio de la universidad", spawn=(860, 600), flecha_dir="izq")
        self.add_portal((1380, 520, 130, 100), "despacho_decano", "Entrar al despacho del decano",
                        spawn=(260, 650), sfx="puerta", flecha_dir="arriba")
        # pared (sin colision)
        self.add_prop("ob_u_banner", 478, 340, altura=205, bloquea=False, decor=True)        # sobre los casilleros (Ronda 9b)
        pass  # (quitado Ronda 9c) self.add_prop("ob_u_tablon_1", 690, 392, altura=88, bloquea=False, decor=True)
        self.add_prop("ob_u_tablon_2", 1625, 405, altura=112, bloquea=False, decor=True)
        self.add_prop("ob_u_aulas", 1010, 178, altura=30, bloquea=False, decor=True)
        self.add_prop("ob_u_placa101", 1405, 262, altura=22, bloquea=False, decor=True)
        # suelo (con colision)
        self.add_prop("ob_u_planta_1", 70, 625, altura=170)
        self.add_prop("ob_u_banco_1", 260, 672, altura=150)          # Ronda 9c: banco mas grande (antes altura=105)
        pass  # (quitado Ronda 9c) self.add_cont("u_casilleros", 482, 552, 212, "Casillero con candado", clue="pista_universidad_pasillo_apuntes", zona=(395, 580, 190, 80))
        pass  # (quitada Ronda 9c) self.add_prop("ob_u_planta_2", 1120, 602, altura=150)
        # Ronda 9c: los casilleros con animacion son los pintados en la pared derecha del fondo
        self.casillero_der = self.add_hot("Casillero con candado", (1815, 640, 190, 72), clue="pista_universidad_pasillo_apuntes",
                                          area=(1906, 196, 52, 402))
        self._casillero_t = None
        self.add_prop("ob_u_planta_3", 1560, 618, altura=150)
        self.add_cont("papelera", 1930, 692, 90, "Papelera", vacio="Papel de caramelo y apuntes tachados sin valor.", falsa="falsa_labios")
        _e = self.engine
        if _e.profesor.frames:
            self.add_npc(WalkingNPC(
                _e, "Profesor Ortega", _e.profesor, 900, 1250, 660,
                ["Ah, el detective. Disculpe el desorden, entrego notas esta semana.",
                 "El Dr. Derivada era muy... puntual. Siempre cerraba su despacho a las once y cuarenta.",
                 "Si busca apuntes, mire los casilleros. Los alumnos dejan de todo."],
                target_h=270, portrait="secundario_profesor", pose="idle", speed=1.2))

    def render_extra(self, screen, cam):
        """Animacion de apertura del casillero pintado (3.ª puerta de la pared derecha): la puerta gira y deja ver el interior."""
        es = getattr(self, "casillero_der", None)
        if es is None or self.bg is None:
            return
        abierto = es.revisado or (es.clue and self.engine.inventory.has_item(es.clue))
        if abierto and self._casillero_t is None:
            self._casillero_t = self.t
        if self._casillero_t is None:
            return
        p = min(1.0, (self.t - self._casillero_t) / 16.0)
        x0, y0, w0, h0 = 1907, 197, 50, 400
        sx = x0 - cam
        if sx > ANCHO or sx + w0 < 0:
            return
        pygame.draw.rect(screen, (26, 34, 52), (sx, y0, w0, h0))                    # interior oscuro
        pygame.draw.rect(screen, (60, 78, 108), (sx + 2, y0 + 120, w0 - 4, 4))       # baldas
        pygame.draw.rect(screen, (60, 78, 108), (sx + 2, y0 + 260, w0 - 4, 4))
        pygame.draw.rect(screen, (150, 120, 70), (sx + 8, y0 + 96, 28, 24))          # apuntes guardados
        if p < 1.0 or True:
            ancho = max(6, int(w0 * (1.0 - 0.8 * p)))
            puerta = self.bg.subsurface((x0, y0, w0, h0)).copy()
            puerta = pygame.transform.smoothscale(puerta, (ancho, h0))
            screen.blit(puerta, (sx, y0))

    def build(self):
        self.build_pasillo_uni()       # fondo nuevo + objetos aparte. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        self.spawn_default = (300, 650)
        self.obstacles += [pygame.Rect(130, 575, 340, 40), pygame.Rect(30, 595, 95, 25),
                           pygame.Rect(1695, 550, 90, 25), pygame.Rect(1800, 500, 223, 140)]
        self.add_portal((30, 600, 170, 112), "universidad", "Salir al patio de la universidad", spawn=(860, 600), flecha_dir="izq")
        self.add_portal((1380, 520, 130, 100), "despacho_decano", "Entrar al despacho del decano",
                        spawn=(260, 650), sfx="puerta", flecha_dir="arriba")
        self.add_hot("Casilleros", (1700, 640, 320, 72), area=(1805, 190, 218, 450), vacio="Candados cerrados y pegatinas de equipos. Nada fuera de sitio.")
        self.add_cont("locker", 700, 545, 210, "Casillero con candado", clue="pista_universidad_pasillo_apuntes")
        self.add_hot("Bajo el banco", (130, 615, 340, 60), area=(125, 440, 345, 170), vacio="Un paraguas olvidado. Nada más.")
        self.add_hot("Tablón de anuncios", (1520, 500, 200, 60), area=(1520, 180, 195, 220), vacio="Becas y horarios. Un anuncio es de esta semana, pero no dice nada útil.")
        self.add_hot("Papelera", (1690, 560, 100, 50), area=(1695, 450, 90, 115), vacio="Papel de caramelo y apuntes tachados sin valor.")
        _e = self.engine
        if _e.profesor.frames:
            self.add_npc(WalkingNPC(
                _e, "Profesor Ortega", _e.profesor, 900, 1250, 660,
                ["Ah, el detective. Disculpe el desorden, entrego notas esta semana.",
                 "El Dr. Derivada era muy... puntual. Siempre cerraba su despacho a las once y cuarenta.",
                 "Si busca apuntes, mire los casilleros. Los alumnos dejan de todo."],
                target_h=270, portrait="secundario_profesor", pose="idle", speed=1.2))


class UniversityCourtScene(ExplorableScene):
    PADRE = "universidad"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_universidad_cancha")
        super().__init__(engine, "universidad_cancha", bg, w, floor=(505, 712), margen=(60, 60), smin=0.86)

    def al_entrar(self):
        if "cancha" not in self.engine.visitadas:
            self.engine.visitadas.add("cancha")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "La cancha de baloncesto. Alguien dejó una bolsa del equipo cerca de las gradas.", "avatar": "patrick_picaro"}])

    def _hablar_rival(self, scene, npc):
        e = self.engine
        av = "baloncestista_retrato"
        if e.inventory.has_item("pista_cancha_guante"):
            e.dialogue.load_sequence([{"speaker": "Capitán Rivas", "text": "Un trato es un trato, detective. Ya tienes lo que sabía. ¿Otro uno contra uno por pura diversión?", "avatar": av}],
                                     on_end=lambda: e.abrir_overlay(Basket1v1Overlay(e, lambda ok: None)))
            return
        if not getattr(self, "_reto_visto", False):
            self._reto_visto = True
            seq = [{"speaker": "Capitán Rivas", "text": "Así que tú eres el famoso Patrick Jane. Dicen que lees la mente de la gente.", "avatar": av},
                   {"speaker": "Patrick Jane", "text": "Y tú tienes cara de saber algo que no me quieres contar.", "avatar": "patrick_picaro"},
                   {"speaker": "Capitán Rivas", "text": "Quizá. Te propongo un trato: uno contra uno, a cinco puntos. Si me ganas, te cuento lo que vi anoche en esta cancha.", "avatar": av}]
        else:
            seq = [{"speaker": "Capitán Rivas", "text": "¿Revancha? Uno contra uno, a cinco. Cuando quieras.", "avatar": av}]
        e.dialogue.load_sequence(seq, on_end=lambda: e.abrir_overlay(Basket1v1Overlay(e, self._fin_reto)))

    def _fin_reto(self, ok):
        e = self.engine
        av = "baloncestista_retrato"
        if not ok:
            e.dialogue.load_sequence([{"speaker": "Capitán Rivas", "text": "¡Canasta limpia! Otra vez será, detective. Habla conmigo si quieres la revancha.", "avatar": av}])
            return
        seq = [{"speaker": "Capitán Rivas", "text": "Está bien, me ganaste. Anoche vi a alguien meter un guante de látex en la bolsa del equipo. Tomo esto: lo guardé para ti.", "avatar": av}]
        e.dialogue.load_sequence(seq, on_end=self._dar_guante)

    def _dar_guante(self):
        for c in self.pistas:
            if c.id == "pista_cancha_guante":
                self.inspeccionar(c)
                return

    def build(self):
        self.spawn_default = (240, 640)
        pass  # (anterior, canastas pintadas en el fondo viejo) self.obstacles += [pygame.Rect(20, 500, 100, 50), pygame.Rect(1965, 500, 100, 50)]
        # Ronda 9c: fondo de cancha nuevo (sin canastas) + canastas como objetos aparte con colision en la base
        self.add_prop("bk_canasta_izq", 270, 612, altura=380, bloquea=False)
        self.add_prop("bk_canasta_der", self.world_w - 270, 612, altura=380, bloquea=False)
        self.obstacles += [pygame.Rect(150, 572, 145, 40), pygame.Rect(self.world_w - 295, 572, 145, 40)]
        self.add_portal((60, 560, 120, 150), "universidad", "Volver al patio de la universidad", spawn=(1560, 640), flecha_dir="izq")
        pass  # (quitado a peticion) self.add_cont("papelera", 560, 575, 85, "Papelera", vacio="Botellas de agua vacías.")
        pass  # (quitado a peticion) self.add_cont("caja", 1500, 585, 70, "Caja de balones", vacio="Balones pinchados. Ninguna pista.")
        pass  # (quitado a peticion; la pista del guante ahora es el premio del reto) self.add_cont("baul", 1000, 550, 70, "Bolsa del equipo", clue="pista_cancha_guante")
        for c in self.pistas:
            if c.id == "pista_cancha_guante":
                c.oculta = True        # no esta en el suelo: la entrega el baloncestista si le ganas
        e = self.engine
        if e.baloncestista.frames:
            rival = self.add_npc(WalkingNPC(
                e, "Capitán Rivas", e.baloncestista, 1000, 1000, 640,
                ["¿Eres el detective? Yo juego baloncesto, no a los misterios.", "Te reto a un uno contra uno."],
                target_h=300, portrait="baloncestista_retrato", pose="idle", speed=0.0))
            rival.al_hablar = self._hablar_rival
            rival.idle_ticks = 14         # animacion afk (Ronda 9c; antes 5 al driblar)
            rival.flip_idle = True        # mira hacia donde entra Patrick (el afk mira a la derecha)
        pass  # (quitado por exceso de objetos) self.add_cont("caja_archivo", 1700, 625, 62, "Caja de marcadores", vacio="Cuadernos de anotaciones de partidos.")
        pass  # (quitado por exceso de objetos) self.add_cont("papelera", 1250, 645, 85, "Papelera", vacio="Cinta adhesiva usada.")


class DeanOfficeScene(ExplorableScene):
    PADRE = "universidad_pasillo"

    def __init__(self, engine):
        bg, w = crear_fondo_ajustado(engine, "esena_despacho_decano")
        super().__init__(engine, "despacho_decano", bg, w, floor=(470, 712), margen=(60, 60), smin=0.88)

    def build_objetos(self):
        """Despacho con fondo nuevo (vacio): objetos recortados de la hoja del despacho, cada uno con su colision."""
        e = self.engine
        self.spawn_default = (260, 650)
        self.obstacles += [pygame.Rect(0, 440, 190, 50), pygame.Rect(1480, 440, 220, 78)]
        self.add_portal((20, 495, 170, 200), "universidad_pasillo", "Salir al pasillo de la universidad",
                        spawn=(1440, 620), sfx="puerta", flecha_dir="izq")
        # pared (sin colision), alineados sobre los muebles
        self.add_prop("ob_d_cartel", 95, 190, altura=55, bloquea=False, decor=True)
        self.add_prop("ob_d_mapa", 265, 176, altura=85, bloquea=False, decor=True)
        self.add_prop("ob_d_retrato_a", 510, 176, altura=85, bloquea=False, decor=True)      # cuadros centrados sobre la libreria central (eje 560)
        self.add_prop("ob_d_retrato_b", 610, 176, altura=85, bloquea=False, decor=True)
        self.add_prop("ob_d_diploma_a", 820, 164, altura=55, bloquea=False, decor=True)      # diplomas centrados sobre la libreria pequena (eje 870), mismo nivel
        self.add_prop("ob_d_diploma_b", 920, 164, altura=50, bloquea=False, decor=True)
        # muebles pegados a la pared del fondo (a escala de Patrick)
        self.add_cont("d_reloj", 265, 480, 300, "Reloj de pie", vacio="Marca las 23:48. Está parado desde hace días.")
        self.add_cont("d_librero_grande", 560, 462, 280, "Librería central", vacio="Tomos de cálculo. Ninguno parece abierto en meses.", bloquea=False)
        self.add_cont("d_librero_peq", 850, 455, 260, "Librería", vacio="Libros de historia universitaria.")
        self.add_prop("ob_d_sillon", 1050, 560, altura=190, bloquea=False)
        self.add_prop("ob_d_escritorio_completo", 1050, 630, altura=210, prof=70, col=0.9)
        # el globo terraqueo va encima de la mesa (junto a la lampara), con su animacion de abrir; se dibuja delante del escritorio
        self.add_cont("globo", 1000, 494, 82, "Globo terráqueo", clue="pista_despacho_agenda", bloquea=False,
                      y_orden=700, zona=(930, 638, 260, 60))
        self.add_cont("caja_fuerte", 1610, 592, 118, "Caja fuerte", clue="pista_despacho_carta", puzzle="caja_fuerte")   # la carta ahora esta en la caja fuerte
        self.add_cont("d_planta", 1440, 560, 165, "Maceta", vacio="Tierra húmeda. Nadie la tocó.")
        d = self.add_npc(WalkingNPC(
            e, "Dr. Derivada", e.derivada, 600, 900, 665,
            ["Vaya, el señor Jane. Qué... inesperado. Revisaba unos papeles del decano.",
             "Las matemáticas son simples, {nombre}: todo tiene solución. Salvo los curiosos.",
             "¿Pruebas? Aquí solo hay libros y polvo. Siga buscando, detective."],
            target_h=285, portrait="doctor_serio", pose="idle", speed=1.8))
        d.frame_ticks = 8

    def build(self):
        self.build_objetos()       # fondo nuevo + objetos recortados. Lo que sigue es la version anterior (respaldo, ya no se ejecuta)
        return
        e = self.engine
        self.spawn_default = (260, 650)
        self.obstacles.append(pygame.Rect(850, 500, 550, 140))      # escritorio del decano
        self.add_portal((20, 495, 170, 200), "universidad_pasillo", "Salir al pasillo de la universidad",
                        spawn=(1440, 620), sfx="puerta", flecha_dir="izq")
        self.add_hot("Escritorio del decano", (870, 645, 500, 60), area=(850, 400, 550, 240), vacio="Papeles en orden y un bolígrafo sin tinta.")
        self.add_hot("Librería central", (500, 480, 200, 50), area=(490, 190, 210, 290), vacio="Tomos de cálculo. Ninguno parece abierto en meses.")
        self.add_cont("globo", 1150, 660, 140, "Globo terráqueo", clue="pista_despacho_agenda")
        self.add_hot("Librería izquierda", (300, 480, 190, 50), area=(300, 190, 190, 290), clue="pista_despacho_carta")
        self.add_hot("Librería", (700, 480, 100, 50), area=(690, 220, 110, 250), vacio="Libros de historia universitaria.")
        self.add_hot("Reloj de pie", (800, 480, 100, 50), area=(815, 205, 65, 200), vacio="Marca las 23:48. Está parado desde hace días.")
        self.add_hot("Librería derecha", (1500, 500, 170, 100), area=(1510, 130, 170, 400), vacio="Anuarios y diplomas enmarcados.")
        self.add_hot("Maceta", (250, 490, 90, 50), area=(260, 365, 70, 125), vacio="Tierra húmeda. Nadie la tocó.")
        d = self.add_npc(WalkingNPC(
            e, "Dr. Derivada", e.derivada, 400, 780, 650,
            ["Vaya, el señor Jane. Qué... inesperado. Revisaba unos papeles del decano.",
             "Las matemáticas son simples, {nombre}: todo tiene solución. Salvo los curiosos.",
             "¿Pruebas? Aquí solo hay libros y polvo. Siga buscando, detective."],
            target_h=285, portrait="doctor_serio", pose="idle", speed=1.8))
        d.frame_ticks = 8

    def al_entrar(self):
        if "decano" not in self.engine.visitadas:
            self.engine.visitadas.add("decano")
            self.engine.dialogue.load_sequence([
                {"speaker": "Patrick Jane", "text": "El despacho del decano. Y no estamos solos: el Dr. Derivada ya estaba aquí.", "avatar": "patrick_picaro"},
                {"speaker": "Teresa Lisbon (radio)", "text": "No lo acuses sin pruebas, {nombre}. Registra el despacho con cuidado.", "avatar": "lisbon_seria"}])


# ---------------------------------------------------------------------------
#  RESOLUCIÓN DEL CASO
# ---------------------------------------------------------------------------
class ResolutionScene(Scene):
    mostrar_contador = True

    def __init__(self, engine):
        super().__init__(engine)
        self.bg = (self.engine.assets.load_image("esenario_interrogatorio_cbi", (ANCHO, ALTO))
                   or self.engine.assets.load_image("esenario_interrogatorio", (ANCHO, ALTO)))
        self.final_img = self.engine.assets.load_image("caso_resuelto", (470, 470))
        self.fase = "dialogo"
        self.t = 0

    def _secuencia(self):
        e = self.engine
        n = e.inventory.count()
        seq = [
            {"speaker": "Patrick Jane", "text": "Todas las piezas encajan, {nombre}. Que pase el Dr. Derivada.", "avatar": "patrick_jane"},
            {"speaker": "Dr. Derivada", "text": "Esto es absurdo. Un asesor sin placa acusándome en mi propia universidad.", "avatar": "doctor_serio"},
        ]
        clave = ["evidencia_taza", "evidencia_adn", "pista_archivo_tarjeta", "pista_hospital_informe",
                 "pista_investigacion_tablero", "evidencia_tubo_ensayo", "pista_pasillo_cables"]
        usadas = [CLUES_POR_ID[i] for i in clave if e.inventory.has_item(i)][:4]
        for k, c in enumerate(usadas):
            if k % 2 == 0:
                seq.append({"speaker": "Teresa Lisbon", "text": c["dato_lisbon"], "avatar": "lisbon_seria"})
            else:
                seq.append({"speaker": "Kim Cho", "text": c["dato_cho"], "avatar": "kim_cho"})
        seq += [
            {"speaker": "Dr. Derivada", "text": "Brillante, Sr. Jane. Una mente como la suya merecía un rival como yo... "
             "pero en las matemáticas, tarde o temprano, todo deriva hacia el error.", "avatar": "dr_riendo"},
            {"speaker": "Teresa Lisbon", "text": "Queda detenido, doctor. Tiene derecho a guardar silencio.", "avatar": "lisbon_pensando"},
        ]
        if n >= TOTAL_PISTAS:
            seq.append({"speaker": "Patrick Jane", "text": "Ni una pista sin resolver. Caso cerrado, {nombre}.", "avatar": "patrick_picaro"})
        else:
            seq.append({"speaker": "Patrick Jane", "text": f"Faltaron {TOTAL_PISTAS - n} piezas, pero las que teníamos bastaron. Buen trabajo, {{nombre}}.",
                        "avatar": "patrick_jane"})
        return seq

    def on_enter(self):
        self.engine.take_spawn()
        self.fase = "dialogo"
        self.engine.dialogue.load_sequence(self._secuencia(), on_end=self._terminar)

    def _terminar(self):
        # Ronda 9: la cinematica del Dr. Derivada se ve al final del juego (solo si ganas)
        self.cine_i = 0
        self.cine_t = 0
        self.cine_imgs = [self.engine.assets.load_image(f"cine_derivada_{i}", (780, 646)) for i in range(1, 7)]
        if any(self.cine_imgs):
            self.fase = "cine"
            return
        self._cerrar_caso()

    def _cine_avanzar(self):
        self.cine_i += 1
        self.cine_t = 0
        if self.cine_i >= len(self.cine_imgs):
            self._cerrar_caso()

    def _cerrar_caso(self):
        self.fase = "final"
        self.engine.progreso["caso_resuelto"] = True
        self.engine.sfx("pista")
        self.engine.guardar()

    def handle_input(self, event):
        if self.fase == "cine":
            if (event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_RIGHT, pygame.K_ESCAPE)) \
                    or event.type == pygame.MOUSEBUTTONDOWN:
                if self.cine_t > 12:
                    self._cine_avanzar()
            return
        if self.fase == "final" and event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE, pygame.K_ESCAPE):
            self.engine.change_scene("menu")
        elif self.fase == "final" and event.type == pygame.MOUSEBUTTONDOWN:
            self.engine.change_scene("menu")

    def update(self):
        self.t += 1
        if self.fase == "cine":
            self.cine_t += 1
            if self.cine_t > 420:          # ~7 s por vineta si no tocas nada
                self._cine_avanzar()

    def _render_cine(self, screen):
        e = self.engine
        screen.fill((0, 0, 0))
        img = self.cine_imgs[min(self.cine_i, len(self.cine_imgs) - 1)]
        if img:
            img.set_alpha(min(255, self.cine_t * 14))      # aparece con fundido
            screen.blit(img, ((ANCHO - img.get_width()) // 2, (ALTO - img.get_height()) // 2 - 10))
        draw_text(screen, e.font_small, f"{self.cine_i + 1}/{len(self.cine_imgs)}", (150, 150, 160), (ANCHO - 30, ALTO - 30), right=True)
        if (self.t // 30) % 2 == 0:
            draw_text(screen, e.font_small, "[Clic / Enter] Continuar", (200, 200, 210), (ANCHO // 2, ALTO - 30), center=True)

    def render(self, screen):
        e = self.engine
        if self.fase == "cine":
            self._render_cine(screen)
            return
        screen.fill((0, 0, 0))
        if self.bg:
            screen.blit(self.bg, (0, 0))
        if self.fase == "dialogo":
            y = 650
            dd = e.dialogue.current_dialogue
            if dd and dd["speaker"].startswith("Patrick") and e.patrick_habla.tiene("habla"):
                e.patrick_habla.draw(screen, "habla", 1 + (self.t // 7) % 4, 420, y, ALTURA_JUGADOR, 0.95)
            else:
                e.patrick.draw(screen, "idle", 0, 420, y, ALTURA_JUGADOR, 0.95)
            e.lisbon.draw(screen, "brazos", 0, 700, y, 280, 0.95)
            e.cho.draw(screen, "quieto", 0, 960, y, 290, 0.95)
            d = e.dialogue.current_dialogue
            hab = bool(d and d["speaker"].startswith("Dr."))
            est = ("burla" if d["avatar"] == "dr_riendo" else "habla") if hab else "idle"
            e.derivada.draw(screen, est, self.t // 8, 1140, y, 285, 0.95)
            if d and d["speaker"].startswith("Dr."):
                av = e.assets.load_portrait(d["avatar"], (260, 260))
                if av:
                    pygame.draw.rect(screen, (220, 190, 130), (ANCHO - 330, 70, 270, 270), 3, border_radius=8)
                    screen.blit(av, (ANCHO - 325, 75))
        else:
            sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
            sombra.fill((0, 0, 0, 190))
            screen.blit(sombra, (0, 0))
            if self.final_img:
                screen.blit(self.final_img, (110, 125))
            n = e.inventory.count()
            rango = "Mentalista consumado" if n >= TOTAL_PISTAS else ("Investigador brillante" if n >= 10 else "Detective competente")
            draw_text(screen, e.font_title, "CASO RESUELTO", (250, 214, 120), (650, 150))
            draw_text(screen, e.font_big, f"Detective: {e.player_name}", (255, 255, 255), (650, 260))
            draw_text(screen, e.font_big, f"Pistas: {n}/{TOTAL_PISTAS}", (255, 255, 255), (650, 310))
            draw_text(screen, e.font_big, f"Rango: {rango}", (255, 230, 150), (650, 360))
            if (self.t // 30) % 2 == 0:
                draw_text(screen, e.font_med, "[Enter] Volver al menú principal", (200, 200, 210), (650, 470))


# ---------------------------------------------------------------------------
#  MENÚ PRINCIPAL, OPCIONES Y AYUDA
# ---------------------------------------------------------------------------
def validar_nombre(texto):
    """Devuelve (nombre_valido, error). Vacío -> nombre por defecto."""
    limpio = " ".join(texto.split())
    limpio = "".join(ch for ch in limpio if ch.isalnum() or ch in " -_.'")
    limpio = limpio[:16].strip()
    if not limpio:
        return NOMBRE_DEFECTO, None
    if len(limpio) < 2:
        return None, "El nombre debe tener al menos 2 caracteres."
    return limpio, None


class MenuScene(Scene):
    def __init__(self, engine):
        super().__init__(engine)
        self.bg = self.engine.assets.load_image("portada_inicio", (ANCHO, ALTO))
        if not self.bg:
            self.bg = self.engine.assets.load_image("portada", (ANCHO, ALTO))
        self.idle = [self.engine.assets.load_sprite(f"patrick_idle_{i}", "sprites") for i in range(1, 13)]
        self.idle = [s for s in self.idle if s]
        self.sel = 0
        self.editando = False
        self.buffer = ""
        self.reemplazar = False
        self.mensaje = ""
        self.t = 0
        self.rects = []

    def filas(self):
        e = self.engine
        return [
            ("continuar", "CONTINUAR PARTIDA", e.progreso["partida"]),
            ("nueva", "NUEVA PARTIDA", True),
            ("nombre", "", True),
            ("opciones", "OPCIONES", True),
            ("ayuda", "CONTROLES / AYUDA", True),
            ("salir", "SALIR", True),
        ]

    def on_enter(self):
        self.engine.take_spawn()
        self.editando = False
        self.mensaje = ""
        self.sel = 0 if self.engine.progreso["partida"] else 1
        self.engine.pantalla_menu = True

    # --- nombre ---
    def empezar_edicion(self):
        self.editando = True
        self.buffer = self.engine.player_name
        self.reemplazar = True     # la primera letra escrita sustituye el nombre actual
        self.mensaje = "Escribe tu nombre y pulsa [Enter]."
        try:
            pygame.key.start_text_input()
        except Exception:
            pass

    def confirmar_nombre(self):
        nombre, error = validar_nombre(self.buffer)
        if error:
            self.mensaje = error
            self.engine.sfx("error")
            return False
        self.engine.player_name = nombre
        self.engine.guardar()
        self.editando = False
        self.mensaje = f"Nombre guardado: {nombre}"
        self.engine.sfx("click")
        return True

    def activar(self, ident):
        e = self.engine
        e.sfx("click")
        if ident == "continuar":
            e.continuar()
        elif ident == "nueva":
            e.nueva_partida()
        elif ident == "nombre":
            self.empezar_edicion()
        elif ident == "opciones":
            e.abrir_opciones("menu")
        elif ident == "ayuda":
            e.abrir_ayuda("menu")
        elif ident == "salir":
            e.salir = True

    def handle_input(self, event):
        filas = self.filas()
        if self.editando:
            if event.type == pygame.TEXTINPUT:
                if self.reemplazar:
                    self.buffer, self.reemplazar = "", False
                if len(self.buffer) < 16:
                    self.buffer += event.text
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_BACKSPACE:
                    self.buffer = "" if self.reemplazar else self.buffer[:-1]
                    self.reemplazar = False
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.confirmar_nombre()
                elif event.key == pygame.K_ESCAPE:
                    self.editando = False
                    self.mensaje = ""
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if not any(r.collidepoint(event.pos) for _, r in self.rects if _ == "nombre"):
                    self.confirmar_nombre()
            return
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % len(filas)
                while not filas[self.sel][2]:
                    self.sel = (self.sel + 1) % len(filas)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % len(filas)
                while not filas[self.sel][2]:
                    self.sel = (self.sel - 1) % len(filas)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                if filas[self.sel][2]:
                    self.activar(filas[self.sel][0])
        elif event.type == pygame.MOUSEMOTION:
            for i, (ident, r) in enumerate(self.rects):
                if r.collidepoint(event.pos) and filas[i][2]:
                    self.sel = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (ident, r) in enumerate(self.rects):
                if r.collidepoint(event.pos) and filas[i][2]:
                    self.sel = i
                    self.activar(ident)

    def update(self):
        self.t += 1

    def render(self, screen):
        e = self.engine
        screen.fill((10, 10, 16))
        if self.bg:
            screen.blit(self.bg, (0, 0))
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((6, 8, 14, 150))
        screen.blit(velo, (0, 0))
        # Patrick animado (hoja de reposo)
        if self.idle:
            fr = self.idle[(self.t // 8) % len(self.idle)]
            h = 520
            img = e.assets.scaled(fr, (int(fr.get_width() * h / fr.get_height()), h))
            screen.blit(img, img.get_rect(midbottom=(260, ALTO - 30)))
        self.rects = []
        x, y0, w, h, sep = ANCHO // 2 + 40, 200, 480, 62, 78
        for i, (ident, texto, ok) in enumerate(self.filas()):
            r = pygame.Rect(x, y0 + i * sep, w, h)
            self.rects.append((ident, r))
            sel = (i == self.sel)
            col = (60, 52, 30) if sel else (22, 24, 34)
            borde = (250, 214, 120) if sel else (110, 100, 80)
            if not ok:
                col, borde = (22, 22, 28), (70, 70, 70)
            draw_panel(screen, r, col, borde, 235, 10, 3 if sel else 2)
            if ident == "nombre":
                etiqueta = "NOMBRE:"
                draw_text(screen, e.font_med, etiqueta, (230, 220, 190), (r.x + 18, r.y + 20))
                campo = pygame.Rect(r.x + 130, r.y + 11, w - 150, 40)
                pygame.draw.rect(screen, (245, 245, 235) if self.editando else (200, 200, 195), campo, border_radius=6)
                pygame.draw.rect(screen, (30, 30, 30), campo, 2, border_radius=6)
                txt = (self.buffer if self.editando else e.player_name)
                if self.editando and (self.t // 25) % 2 == 0:
                    txt += "|"
                screen.blit(e.font_med.render(txt, True, (20, 20, 20)), (campo.x + 10, campo.y + 8))
            else:
                color = (255, 236, 160) if sel and ok else ((235, 235, 225) if ok else (110, 110, 110))
                draw_text(screen, e.font_big, texto, color, (r.centerx, r.y + 12), center=True)
        if self.mensaje:
            draw_text(screen, e.font_small, self.mensaje, (255, 210, 140), (x, y0 + 6 * sep + 4))
        draw_text(screen, e.font_tiny, "↑↓ / ratón: elegir   Enter: aceptar   F11: pantalla completa", (190, 190, 200), (ANCHO // 2 + 40, ALTO - 34))


class OptionsScene(Scene):
    def __init__(self, engine):
        super().__init__(engine)
        self.bg = self.engine.assets.load_image("portada_inicio", (ANCHO, ALTO))
        self.sel = 0
        self.rects = []

    def filas(self):
        f = [("musica", "Volumen de la música"), ("sfx", "Volumen de efectos"), ("texto", "Velocidad del texto"),
             ("pantalla", "Pantalla completa"), ("ayuda", "Controles y ayuda")]
        if self.engine.opciones_volver != "menu":
            f.append(("menu", "Guardar y salir al menú"))
        f.append(("volver", "Volver"))
        return f

    def on_enter(self):
        self.engine.take_spawn()
        self.sel = 0

    def cambiar(self, ident, d):
        e = self.engine
        o = e.options
        if ident == "musica":
            o["musica"] = round(clamp(o["musica"] + 0.1 * d, 0.0, 1.0), 2)
        elif ident == "sfx":
            o["sfx"] = round(clamp(o["sfx"] + 0.1 * d, 0.0, 1.0), 2)
            e.sfx("click")
        elif ident == "texto":
            o["velocidad_texto"] = (o["velocidad_texto"] + d) % len(VELOCIDADES_TEXTO)
        elif ident == "pantalla":
            o["pantalla_completa"] = not o["pantalla_completa"]
        e.aplicar_opciones()
        e.guardar()

    def activar(self, ident):
        e = self.engine
        if ident in ("musica", "sfx", "texto", "pantalla"):
            self.cambiar(ident, 1)
        elif ident == "ayuda":
            e.abrir_ayuda("opciones")
        elif ident == "menu":
            e.guardar()
            e.change_scene("menu")
        elif ident == "volver":
            e.cerrar_opciones()

    def handle_input(self, event):
        filas = self.filas()
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                self.engine.cerrar_opciones()
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.sel = (self.sel + 1) % len(filas)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.sel = (self.sel - 1) % len(filas)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
                self.cambiar(filas[self.sel][0], -1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self.cambiar(filas[self.sel][0], 1)
            elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                self.activar(filas[self.sel][0])
        elif event.type == pygame.MOUSEMOTION:
            for i, (ident, r) in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.sel = i
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, (ident, r) in enumerate(self.rects):
                if r.collidepoint(event.pos):
                    self.sel = i
                    if ident in ("musica", "sfx"):
                        barra = pygame.Rect(r.x + 330, r.y + 20, 220, 22)
                        if barra.inflate(20, 20).collidepoint(event.pos):
                            self.engine.options[ident] = round(clamp((event.pos[0] - barra.x) / barra.width, 0, 1), 2)
                            self.engine.aplicar_opciones()
                            self.engine.guardar()
                            return
                    self.activar(ident)

    def render(self, screen):
        e = self.engine
        screen.fill((10, 10, 16))
        if self.bg:
            screen.blit(self.bg, (0, 0))
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((6, 8, 14, 200))
        screen.blit(velo, (0, 0))
        draw_text(screen, e.font_title, "OPCIONES", (250, 214, 120), (ANCHO // 2, 40), center=True)
        self.rects = []
        x, y0, w, h, sep = 300, 150, 680, 58, 70
        for i, (ident, texto) in enumerate(self.filas()):
            r = pygame.Rect(x, y0 + i * sep, w, h)
            self.rects.append((ident, r))
            sel = i == self.sel
            draw_panel(screen, r, (60, 52, 30) if sel else (22, 24, 34), (250, 214, 120) if sel else (110, 100, 80), 235, 10, 3 if sel else 2)
            draw_text(screen, e.font_med, texto, (255, 236, 160) if sel else (235, 235, 225), (r.x + 20, r.y + 17))
            o = e.options
            if ident in ("musica", "sfx"):
                barra = pygame.Rect(r.x + 330, r.y + 20, 220, 22)
                pygame.draw.rect(screen, (50, 50, 60), barra, border_radius=6)
                pygame.draw.rect(screen, (250, 214, 120), (barra.x, barra.y, int(barra.width * o[ident]), barra.height), border_radius=6)
                pygame.draw.rect(screen, (230, 230, 230), barra, 2, border_radius=6)
                draw_text(screen, e.font_small, f"{int(o[ident] * 100)}%", (255, 255, 255), (barra.right + 14, r.y + 18))
            elif ident == "texto":
                draw_text(screen, e.font_med, "< " + VELOCIDADES_TEXTO[o["velocidad_texto"]][0] + " >", (255, 255, 255), (r.x + 330, r.y + 17))
            elif ident == "pantalla":
                draw_text(screen, e.font_med, "< " + ("Sí" if o["pantalla_completa"] else "No") + " >", (255, 255, 255), (r.x + 330, r.y + 17))
        draw_text(screen, e.font_tiny, "↑↓ elegir   ←→ cambiar   Enter aceptar   Esc volver", (190, 190, 200), (ANCHO // 2, ALTO - 40), center=True)


class HelpScene(Scene):
    LINEAS = [
        ("Movimiento", "WASD o flechas  ·  Shift para correr"),
        ("Interactuar", "[E]  inspeccionar pistas, hablar con aliados, usar puertas y ascensores"),
        ("Cuaderno de pistas", "[Z] o [Tab]  muestra las pistas descubiertas y su análisis"),
        ("Mapa", "[M] o el icono del mapa  ·  [1]-[5] viajan a cada zona"),
        ("Volver", "[O] regresa a la escena anterior  ·  [Esc] abre las opciones"),
        ("Diálogos", "[E], [Espacio] o clic para avanzar el texto"),
        ("Pantalla", "[F11] alterna pantalla completa"),
        ("Objetivo", f"Reúne al menos {PISTAS_MINIMAS} de las {TOTAL_PISTAS} pistas: cada pista descarta sospechosos. Acusar a un inocente, o al culpable sin pruebas, es perder"),
        ("Aliados", "Lisbon coordina y orienta; Cho analiza las pruebas y aporta datos forenses"),
    ]

    def __init__(self, engine):
        super().__init__(engine)
        self.bg = self.engine.assets.load_image("portada_inicio", (ANCHO, ALTO))

    def on_enter(self):
        self.engine.take_spawn()

    def handle_input(self, event):
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_ESCAPE, pygame.K_RETURN, pygame.K_SPACE, pygame.K_e):
            self.engine.cerrar_ayuda()
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self.engine.cerrar_ayuda()

    def render(self, screen):
        e = self.engine
        screen.fill((10, 10, 16))
        if self.bg:
            screen.blit(self.bg, (0, 0))
        velo = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        velo.fill((6, 8, 14, 215))
        screen.blit(velo, (0, 0))
        draw_text(screen, e.font_title, "CONTROLES Y AYUDA", (250, 214, 120), (ANCHO // 2, 30), center=True)
        y = 140
        for titulo, texto in self.LINEAS:
            draw_text(screen, e.font_med, titulo, (250, 214, 120), (120, y))
            for j, l in enumerate(wrap_text(e.font_small, texto, 800)):
                screen.blit(e.font_small.render(l, True, (235, 235, 230)), (360, y + 3 + j * 22))
            y += 58
        draw_text(screen, e.font_small, "[Esc] volver", (190, 190, 200), (ANCHO // 2, ALTO - 40), center=True)


# ---------------------------------------------------------------------------
#  MOTOR DEL JUEGO
# ---------------------------------------------------------------------------
class GameEngine:
    def __init__(self):
        pygame.init()
        pygame.font.init()
        self.save = SaveSystem()
        self.data = self.save.load()
        self.options = self.data["opciones"]
        self.progreso = self.data["progreso"]
        self.player_name = self.data["nombre"] or NOMBRE_DEFECTO
        self._fullscreen = bool(self.options["pantalla_completa"])
        _es_android = ("ANDROID_ARGUMENT" in os.environ) or hasattr(sys, "getandroidapilevel")
        flags = pygame.SCALED | (pygame.FULLSCREEN if (self._fullscreen or _es_android) else 0)
        try:
            self.screen = pygame.display.set_mode((ANCHO, ALTO), flags, vsync=1) if _es_android else pygame.display.set_mode((ANCHO, ALTO), flags)
        except Exception:
            self.screen = pygame.display.set_mode((ANCHO, ALTO), flags)
        pygame.display.set_caption("El Mentalista: Deriva Fatal")
        self.clock = pygame.time.Clock()
        self.font_tiny = pygame.font.SysFont("Arial", 15)
        self.font_small = pygame.font.SysFont("Arial", 18)
        self.font_med = pygame.font.SysFont("Arial", 22, bold=True)
        self.font_big = pygame.font.SysFont("Arial", 32, bold=True)
        self.font_title = pygame.font.SysFont("Arial", 66, bold=True)
        self.assets = AssetManager()
        self.icons = UIIcons(self)
        self.audio = AudioManager()
        self.aplicar_opciones()
        self.inventory = InventorySystem()
        self.inventory.items = [p for p in self.progreso.get("pistas", []) if p in CLUES_POR_ID]
        self.dialogue = DialogueEngine(self)
        self.overlay = None               # acertijo o minijuego modal abierto sobre la escena
        self.npc_dialogue = None          # compatibilidad con el prototipo (ya no se usa)
        self.npc_dialogue_until = 0
        self.visitadas = set()
        self.spawn = None
        self.escena_previa = None
        self.opciones_volver = "menu"
        self.ayuda_volver = "menu"
        self.pantalla_menu = True
        self.salir = False
        self.toasts = []
        self.notebook_open = False
        self.nb_sel = 0
        self.salida_len, self.salida_t, self.salida_args = 22, 0, None      # disolucion de salida (ascensores)
        self.fade_t = 0
        self.fade_len = 18
        self.fade_banner = None
        self._thumbs = {}
        # --- controles tactiles (Android o "python main.py --touch") ---
        self.touch = ("ANDROID_ARGUMENT" in os.environ) or hasattr(sys, "getandroidapilevel") or ("--touch" in sys.argv)
        self._hud_txt = {}
        self.touch_dir = [0.0, 0.0]
        self.touch_run = False
        self._dedos = {}
        self._touch_surf = None
        self._crear_sprites()

        self.scene_factories = {
            "menu": MenuScene, "opciones": OptionsScene, "ayuda": HelpScene,
            "cinematica": CinematicScene, "mapa": MapScene,
            "oficina": OfficeScene, "pasillo_ascensores": HallScene, "sala_investigacion": InvestigationScene,
            "archivo": ArchiveScene, "interrogatorio": InterrogationScene,
            "biblioteca": LibraryScene, "laboratorio": LabScene,
            "hospital": HospitalScene, "pasillo_hospital": HospitalCorridorScene,
            "esena_hospital_2": HospitalInteriorScene, "esena_hospital_3": HospitalRoomScene3,
            "resuelto": ResolutionScene,
            "universidad": UniversityScene, "universidad_pasillo": UniversityHallScene,
            "universidad_cancha": UniversityCourtScene, "despacho_decano": DeanOfficeScene,
        }
        self.aliases = {"library": "biblioteca", "lab": "laboratorio"}
        self.scenes = {}
        self.current_scene_key = "menu"
        self.current_scene = self.get_scene("menu")
        self.current_scene.on_enter()

    # --- recursos ---
    def _crear_sprites(self):
        a = self.assets
        # si existen los sprites nuevos, no se cargan los antiguos (arranque mas rapido)
        _nuevos_p = a.find_path("patrick_n_quieto_4", "sprites") is not None
        _nuevos_n = a.find_path("nieves_n_quieto", "sprites") is not None
        self.patrick = SpriteSet(a, {
            "idle": ["quieto_frente"],
            "idle_espalda": ["caminar_espalda_1"],
            "idle_lado": ["caminar_perfil_2"],
            "frente": ["caminar_frente_1", "caminar_frente_2", "caminar_frente_3"],
            "espalda": [f"caminar_espalda_{i}" for i in range(1, 8)],
            "der": ["caminar_perfil_1", "caminar_perfil_2", "caminar_perfil_3", "caminar_perfil_4", "caminar_perfil_8"],
            "correr": [f"patrick_correr_{i}" for i in range(1, 8)],
        } if not _nuevos_p else {}, "sprites", ref=("idle", 0))
        self.lisbon = SpriteSet(a, {
            "idle": ["lisbon_s_frente_1"],
            "frente": [f"lisbon_s_frente_{i}" for i in range(1, 5)],
            "espalda": [f"lisbon_s_espalda_{i}" for i in range(1, 5)],
            "der": [f"lisbon_s_der_{i}" for i in range(1, 5)],
            "izq": [f"lisbon_s_izq_{i}" for i in range(1, 5)],
            "libreta": ["lisbon_s_libreta"], "senala": ["lisbon_s_senala"], "brazos": ["lisbon_s_brazos"],
        }, "sprites", ref=("idle", 0))
        self.cho = SpriteSet(a, {
            "idle": ["cho_quieto"], "quieto": ["cho_quieto"], "agachado": ["cho_agachado"],
            "tablilla": ["cho_tablilla"], "linterna": ["cho_linterna"], "camina": ["cho_camina"],
        }, "sprites", ref=("quieto", 0))
        self.medico = SpriteSet(a, {
            "idle": ["medico_s_frente_1"],
            "frente": [f"medico_s_frente_{i}" for i in range(1, 5)],
            "espalda": [f"medico_s_espalda_{i}" for i in range(1, 5)],
            "der": [f"medico_s_der_{i}" for i in range(1, 5)],
            "izq": [f"medico_s_izq_{i}" for i in range(1, 5)],
        }, "sprites", ref=("idle", 0))
        self.nieves = SpriteSet(a, {
            "idle": ["nieves_quieto"],
            "der": ["nieves_caminar_3", "nieves_caminar_4", "nieves_caminar_5", "nieves_perfil_3"],
        } if not _nuevos_n else {}, "sprites", ref=("idle", 0))
        # --- sprites nuevos (lienzo fijo: cada frame conserva su ancla, el paso no salta) ---
        habla = SpriteSet(a, {"idle": ["patrick_hablar_1"], "habla": [f"patrick_hablar_{i}" for i in range(1, 7)]},
                          "sprites", ref=("idle", 0), fijo=True)
        self.patrick_habla = habla
        nuevo = SpriteSet(a, {"idle": ["nieves_n_quieto"], "der": [f"nieves_n_der_{i}" for i in range(1, 7)]},
                          "sprites", ref=("idle", 0), fijo=True)
        if nuevo.frames:
            self.nieves = nuevo
        # --- Patrick con los sprites nuevos (lienzo fijo; el viejo queda guardado en self.patrick_antiguo) ---
        self.patrick_antiguo = self.patrick
        _pn = [f"patrick_n_der_{i}" for i in range(1, 5)]
        _pn2 = [f"patrick_n2_der_{i}" for i in range(1, 13)]       # nuevo ciclo de caminar (12 fotogramas)
        self.patrick_anim_k = 1.0
        patrick_nuevo = SpriteSet(a, {
            "idle": ["patrick_n_quieto_4"],
            "idle_lado": ["patrick_n_quieto_1"],
            "idle_espalda": ["patrick_n_espalda_2"],
            "frente": _pn,
            "espalda": ["patrick_n_espalda_1", "patrick_n_espalda_2", "patrick_n_espalda_3", "patrick_n_espalda_2"],
            "der": _pn,
            "der_nuevo": _pn2,
            "correr": [f"patrick_n_correr_{i}" for i in range(1, 5)],
        }, "sprites", ref=("idle", 0), fijo=True)
        if patrick_nuevo.frames.get("idle") and patrick_nuevo.frames.get("der") and patrick_nuevo.frames.get("correr"):
            self.patrick = patrick_nuevo
            if len(patrick_nuevo.frames.get("der_nuevo", [])) == 12:
                patrick_nuevo.frames["frente"] = patrick_nuevo.frames["der"] = patrick_nuevo.frames["der_nuevo"]
                self.patrick_anim_k = 2.0
        self.derivada = SpriteSet(a, {
            "idle": ["derivada_quieto"],
            "izq": [f"derivada_c_izq_{i}" for i in range(1, 9)],
            "der": [f"derivada_c_der_{i}" for i in range(1, 9)],
            "habla": [f"derivada_hablar_{i}" for i in range(1, 10)],
            "burla": [f"derivada_burla_{i}" for i in range(1, 10)],
        }, "sprites", ref=("idle", 0), fijo=True)
        # --- personajes con sprites nuevos (lienzo fijo). Los anteriores quedan en self.*_antiguo ---
        def _n(pref, est, cant):
            return [f"{pref}_{est}_{i}" for i in range(1, cant + 1)]
        self.cho_antiguo, self.lisbon_antiguo = self.cho, self.lisbon
        self.derivada_antiguo, self.nieves_antiguo = self.derivada, self.nieves
        _cho = SpriteSet(a, {
            "idle": _n("cho_n", "quieto", 1), "quieto": _n("cho_n", "quieto", 1),
            "agachado": _n("cho_n", "quieto", 1), "tablilla": ["cho_n_habla_1"], "linterna": ["cho_n_habla_4"],
            "camina": _n("cho_n", "der", 6), "der": _n("cho_n", "der", 6),
            "habla": _n("cho_n", "habla", 6), "enojado": _n("cho_n", "enojado", 4),
            "nervioso": _n("cho_n", "nervioso", 4),
        }, "sprites", ref=("quieto", 0), fijo=True)
        if _cho.tiene("quieto") and _cho.tiene("der"):
            self.cho = _cho
        _lis = SpriteSet(a, {
            "idle": _n("lisbon_n", "quieto", 1), "frente": _n("lisbon_n", "quieto", 1),
            "espalda": _n("lisbon_n", "quieto", 1), "der": _n("lisbon_n", "der", 6),
            "libreta": _n("lisbon_n", "libreta", 1), "senala": _n("lisbon_n", "senala", 1),
            "brazos": _n("lisbon_n", "brazos", 1), "habla": _n("lisbon_n", "habla", 5),
            "enojada": _n("lisbon_n", "enojada", 4),
        }, "sprites", ref=("idle", 0), fijo=True)
        if _lis.tiene("idle") and _lis.tiene("der"):
            self.lisbon = _lis
        _der = SpriteSet(a, {
            "idle": _n("derivada_n", "quieto", 1), "der": _n("derivada_n", "der", 5),
            "habla": _n("derivada_n", "habla", 5), "burla": _n("derivada_n", "burla", 3),
            "enojado": _n("derivada_n", "enojado", 5), "nervioso": _n("derivada_n", "nervioso", 4),
        }, "sprites", ref=("idle", 0), fijo=True)
        if _der.tiene("idle") and _der.tiene("der"):
            self.derivada = _der
        _niv = SpriteSet(a, {
            "idle": _n("nieves_x", "quieto", 1), "der": _n("nieves_x", "der", 8),
            "habla": _n("nieves_x", "habla", 4), "enojada": _n("nieves_x", "enojada", 4),
            "nerviosa": _n("nieves_x", "nerviosa", 4),
        }, "sprites", ref=("idle", 0), fijo=True)
        if _niv.tiene("idle") and _niv.tiene("der"):
            self.nieves = _niv
        # nuevos personajes: profesor (universidad) y enfermera (hospital)
        self.profesor = SpriteSet(a, {
            "idle": _n("profesor_n", "quieto", 1), "der": _n("profesor_n", "der", 8),
            "habla": _n("profesor_n", "habla", 7), "enojado": _n("profesor_n", "enojado", 1),
            "nervioso": _n("profesor_n", "nervioso", 1),
        }, "sprites", ref=("idle", 0), fijo=True)
        self.medico_antiguo = self.medico
        _med = SpriteSet(a, {
            "idle": _n("medico_n", "quieto", 1), "der": _n("medico_n", "der", 8),
            "habla": _n("medico_n", "habla", 7), "nervioso": _n("medico_n", "nervioso", 4),
        }, "sprites", ref=("idle", 0), fijo=True)
        if _med.tiene("idle") and _med.tiene("der"):
            self.medico = _med
        self.gato = SpriteSet(a, {
            "idle": [f"gato_sentado_{i}" for i in (1, 2, 1, 6)],
            "habla": [f"gato_sentado_{i}" for i in (3, 4)],
            "izq": [f"gato_camina_{i}" for i in (1, 2, 3)],
            "der": [f"gato_camina_{i}" for i in (4, 5, 6)],
        }, "sprites", ref=("idle", 0), fijo=True)
        self.baloncestista = SpriteSet(a, {"idle": [f"bk_riv_afk_{i}" for i in range(1, 9)], "habla": ["bk_riv_afk_3"]}, "sprites", ref=("idle", 0), fijo=True)      # Ronda 9c: animacion afk nueva
        pass  # (anterior, driblando) SpriteSet(a, {"idle": [f"bask_riv_dr_{i}" for i in range(1, 13)], "habla": ["bask_pie_s"]}, "sprites", ref=("idle", 0), fijo=True)
        self.enfermera = SpriteSet(a, {
            "idle": _n("enfermera_n", "quieto", 1), "der": _n("enfermera_n", "der", 8),
            "habla": _n("enfermera_n", "habla", 6), "enojada": _n("enfermera_n", "enojada", 4),
            "nerviosa": _n("enfermera_n", "nerviosa", 4),
        }, "sprites", ref=("idle", 0), fijo=True)

    def get_scene(self, key):
        key = self.aliases.get(key, key)
        if key not in self.scenes:
            self.scenes[key] = self.scene_factories[key](self)
        return self.scenes[key]

    # --- utilidades de estado ---
    def fmt(self, texto):
        return texto.replace("{nombre}", self.player_name)

    def sfx(self, nombre):
        self.audio.play(nombre)

    def velocidad_texto(self):
        return VELOCIDADES_TEXTO[self.options["velocidad_texto"]][1]

    def aplicar_opciones(self):
        self.audio.set_volumes(self.options["musica"], self.options["sfx"])
        quiere = bool(self.options["pantalla_completa"])
        if quiere != self._fullscreen:
            try:
                pygame.display.toggle_fullscreen()
            except Exception:
                pass
            self._fullscreen = quiere

    def bloqueado(self):
        return self.dialogue.is_active or self.notebook_open or self.fade_t > self.fade_len or self.salida_t > 0 or self.overlay is not None

    def abrir_overlay(self, ov):
        self.overlay = ov
        self.touch_dir = [0.0, 0.0]
        self.sfx("click")

    def dar_falsa(self, fid):
        """Pista falsa: se descarta, no cuenta para las pistas reales."""
        d = FALSAS[fid]
        lista = self.progreso.setdefault("falsas", [])
        nueva = fid not in lista
        if nueva:
            lista.append(fid)
            self.guardar()
        self.toast("Pista falsa descartada", f"{d['nombre']}  ·  {len(lista)}/{len(FALSAS)}")
        seq = [{"speaker": "Patrick Jane", "text": d["jane"], "avatar": "patrick_jane",
                "imagen": {"falsa_reloj": "fp_reloj", "falsa_labios": "fp_labios"}.get(fid, fid)}]
        quien, av, txt = d["aliado"]
        seq.append({"speaker": quien, "text": txt, "avatar": av})
        self.dialogue.load_sequence(seq)

    def take_spawn(self):
        s, self.spawn = self.spawn, None
        return s

    def visitar(self, clave):
        self.progreso["escena"] = clave
        self.progreso["partida"] = True

    def toast(self, titulo, sub=""):
        self.toasts.append({"t": 0, "titulo": titulo, "sub": sub})
        self.toasts = self.toasts[-3:]

    def guardar(self):
        self.progreso["pistas"] = list(self.inventory.items)
        self.data = {"nombre": self.player_name, "opciones": self.options, "progreso": self.progreso}
        self.save.save(self.data)

    # --- flujo de partida ---
    def change_scene(self, scene_key, spawn=None, banner=None):
        scene_key = self.aliases.get(scene_key, scene_key)
        if scene_key not in self.scene_factories:
            return
        self.escena_previa = self.current_scene_key
        self.spawn = spawn
        self.current_scene_key = scene_key
        self.current_scene = self.get_scene(scene_key)
        self.dialogue.queue = []
        self.dialogue.is_active = False
        self.dialogue.current_dialogue = None
        self.dialogue.on_end = None
        self.notebook_open = False
        if banner:
            self.fade_len, self.fade_t, self.fade_banner = 30, 30 + 45, banner
        else:
            self.fade_len, self.fade_t, self.fade_banner = 18, 18, None
        self.pantalla_menu = scene_key in ("menu", "opciones", "ayuda")
        self.current_scene.on_enter()

    def nueva_partida(self):
        self.inventory.clear()
        self.visitadas.clear()
        self.progreso.clear()          # borra falsas, derrotas y retos
        self.scenes.clear()            # las escenas se reconstruyen como al principio
        self.toasts = []
        self.progreso.update({"partida": True, "pistas": [], "escena": "oficina", "caso_resuelto": False, "tutorial": False})
        self.guardar()
        self.change_scene("cinematica")

    def continuar(self):
        escena = self.progreso.get("escena", "oficina")
        if escena not in self.scene_factories or escena in ("menu", "cinematica", "resuelto", "opciones", "ayuda", "mapa"):
            escena = "oficina"
        self.change_scene(escena)

    def empezar_investigacion(self):
        self.progreso["partida"] = True
        self.change_scene("oficina")

    def ir_a_interrogatorio(self):
        if self.inventory.count() >= INTERROGATORIO_ABIERTO_DESDE:
            self.change_scene("interrogatorio")
        else:
            self.dialogue.load_sequence([{"speaker": "Teresa Lisbon (radio)", "text": f"Aún no, {{nombre}}. Solo tenemos {self.inventory.count()}/{PISTAS_MINIMAS} "
                                          "pistas necesarias para presionar al sospechoso.", "avatar": "lisbon_seria"}])

    def abrir_opciones(self, volver):
        self.opciones_volver = volver
        self.change_scene("opciones", spawn="mantener")

    def cerrar_opciones(self):
        destino = self.opciones_volver or "menu"
        self.change_scene(destino, spawn="mantener")

    def abrir_ayuda(self, volver):
        self.ayuda_volver = volver
        self.change_scene("ayuda", spawn="mantener")

    def cerrar_ayuda(self):
        self.change_scene(self.ayuda_volver or "menu", spawn="mantener")

    # --- aliados y reacciones ---
    def reaccion_aliado(self, d, scene):
        ally = d["ally"]
        presente = any(n.rol == ally for n in scene.npcs)
        nombre = "Teresa Lisbon" if ally == "lisbon" else "Kim Cho"
        return {"speaker": nombre + ("" if presente else " (radio)"), "text": d["reaccion"],
                "avatar": "lisbon_seria" if ally == "lisbon" else "kim_cho"}

    def _encontradas(self):
        return [c for c in CLUES if self.inventory.has_item(c["id"])]

    def dialogo_npc(self, npc):
        if npc.rol == "lisbon":
            return [self._lisbon(npc)]
        if npc.rol == "cho":
            return [self._cho(npc)]
        texto = npc.lines[npc.line_index % len(npc.lines)] if npc.lines else "..."
        avatar = npc.portrait
        if avatar == "secundario_nieves":        # Ronda 9c: Nathalia cambia de expresion segun la linea
            avatar = ["nathalia_habla", "nathalia_nerviosa", "nathalia_habla", "nathalia_enojada"][npc.line_index % 4]
        npc.line_index += 1
        return [{"speaker": npc.name, "text": texto, "avatar": avatar}]

    def _faltantes(self):
        falt = [c for c in CLUES if not self.inventory.has_item(c["id"])]
        lugares = []
        for c in falt:
            nombre = LUGARES.get(c["escena"], c["escena"])
            if nombre not in lugares:
                lugares.append(nombre)
        return falt, lugares

    def _lisbon(self, npc):
        n = self.inventory.count()
        found = self._encontradas()
        k = npc.talk_count
        if n == 0:
            texto = "{nombre}, empieza por el mapa: biblioteca, laboratorio, hospital y este mismo edificio. Yo coordino desde aquí."
        elif k % 2 == 0:
            texto = found[(k // 2) % n]["dato_lisbon"]
        else:
            falt, lugares = self._faltantes()
            if not falt:
                texto = "Lo tenemos todo. Ve a la sala de interrogatorios y acusa al culpable, {nombre}."
            elif n >= PISTAS_MINIMAS:
                texto = f"Ya hay pruebas para condenar, pero cada pista descarta sospechosos. Aún nos falta revisar: {', '.join(lugares[:2])}."
            else:
                texto = f"Llevamos {n}/{PISTAS_MINIMAS} pruebas para poder condenar a alguien. Todavía queda por revisar: {', '.join(lugares[:2])}."
        return {"speaker": "Teresa Lisbon", "text": texto, "avatar": "lisbon_pensando" if k % 2 else "lisbon_seria"}

    def _cho(self, npc):
        n = self.inventory.count()
        found = self._encontradas()
        k = npc.talk_count
        if n == 0:
            texto = "Sin evidencia no hay laboratorio que valga. Tráeme algo que analizar, Jane."
        elif k % 3 == 2:
            texto = f"Llevo {n}/{TOTAL_PISTAS} muestras analizadas. Cada una nos acerca al mismo nombre."
        else:
            texto = found[k % n]["dato_cho"]
        return {"speaker": "Kim Cho", "text": texto, "avatar": "kim_cho"}

    # --- cuaderno de pistas ---
    def imagen_pista(self, c, lado):
        k = (c["id"], lado)
        if k in self._thumbs:
            return self._thumbs[k]
        img = None
        if c.get("inv"):
            base = self.assets.load_image(c["inv"], None)
            if base:
                f = min(lado / base.get_width(), lado / base.get_height())
                img = pygame.transform.smoothscale(base, (max(1, int(base.get_width() * f)), max(1, int(base.get_height() * f))))
        if img is None:
            img = self.icons.icono_pista(c["icono"], int(lado * 0.7))
        self._thumbs[k] = img
        return img

    def _evento_cuaderno(self, event):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_z, pygame.K_TAB, pygame.K_ESCAPE, pygame.K_e):
                self.notebook_open = False
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self.nb_sel = (self.nb_sel + 1) % len(CLUES)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self.nb_sel = (self.nb_sel - 1) % len(CLUES)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.touch and not pygame.Rect(80, 40, 1120, 640).collidepoint(event.pos):
                self.notebook_open = False      # tocar fuera del cuaderno lo cierra
                return
            for i in range(len(CLUES)):
                if pygame.Rect(110, 128 + i * FILA_CUADERNO, 420, FILA_CUADERNO - 2).collidepoint(event.pos):
                    self.nb_sel = i

    def dibujar_cuaderno(self, screen):
        sombra = pygame.Surface((ANCHO, ALTO), pygame.SRCALPHA)
        sombra.fill((0, 0, 0, 170))
        screen.blit(sombra, (0, 0))
        draw_panel(screen, (80, 40, 1120, 640), (28, 24, 20), (220, 190, 130), 245, 14, 3)
        draw_text(screen, self.font_big, f"Cuaderno de {self.player_name}", (250, 214, 120), (110, 60))
        n = self.inventory.count()
        draw_text(screen, self.font_med, f"Pistas {n}/{TOTAL_PISTAS}", (255, 255, 255), (1170, 70), right=True)
        for i, c in enumerate(CLUES):
            r = pygame.Rect(110, 128 + i * FILA_CUADERNO, 420, FILA_CUADERNO - 2)
            hallada = self.inventory.has_item(c["id"])
            if i == self.nb_sel:
                pygame.draw.rect(screen, (80, 68, 36), r, border_radius=6)
            pygame.draw.rect(screen, (90, 80, 60), r, 1, border_radius=6)
            txt = c["nombre"] if hallada else "??? · " + LUGARES[c["escena"]]
            if self.font_small.size(txt)[0] > 380:
                while self.font_small.size(txt + "…")[0] > 380:
                    txt = txt[:-1]
                txt += "…"
            screen.blit(self.font_small.render(txt, True, (240, 235, 220) if hallada else (120, 120, 120)), (r.x + 36, r.y + (r.h - 20) // 2))
            pygame.draw.circle(screen, (110, 220, 130) if hallada else (80, 80, 80), (r.x + 16, r.centery), 7)
        c = CLUES[self.nb_sel]
        x = 570
        if self.inventory.has_item(c["id"]):
            img = self.imagen_pista(c, 190)
            marco = pygame.Rect(x, 120, 200, 200)
            pygame.draw.rect(screen, (240, 232, 210), marco, border_radius=6)
            pygame.draw.rect(screen, (90, 70, 40), marco, 3, border_radius=6)
            screen.blit(img, img.get_rect(center=marco.center))
            draw_text(screen, self.font_med, c["nombre"], (255, 236, 160), (x + 220, 125))
            draw_text(screen, self.font_small, "Lugar: " + LUGARES[c["escena"]], (190, 190, 200), (x + 220, 160))
            y = 340
            for etiqueta, texto, col in (("Jane", c["jane"], (240, 225, 180)), ("Lisbon", c["dato_lisbon"], (200, 215, 245)),
                                         ("Cho", c["dato_cho"], (200, 240, 215))):
                draw_text(screen, self.font_small, etiqueta + ":", col, (x, y))
                for j, l in enumerate(wrap_text(self.font_small, self.fmt(texto), 540)[:3]):
                    screen.blit(self.font_small.render(l, True, (235, 235, 230)), (x + 70, y + j * 22))
                y += 86
        else:
            draw_text(screen, self.font_big, "Pista sin descubrir", (140, 140, 140), (x, 140))
            draw_text(screen, self.font_small, "Lugar: " + LUGARES[c["escena"]], (190, 190, 200), (x, 200))
            draw_text(screen, self.font_small, "Explora el escenario: busca destellos y signos ? / ! en el suelo.", (170, 170, 170), (x, 240))
        draw_text(screen, self.font_tiny, "↑↓ elegir   [Z] / [Esc] cerrar", (180, 180, 190), (ANCHO // 2, 650), center=True)

    # --- HUD / diálogo / avisos ---
    def objetivo(self):
        n = self.inventory.count()
        if self.progreso.get("caso_resuelto"):
            return "Caso resuelto"
        if n < PISTAS_MINIMAS:
            return f"Reúne {PISTAS_MINIMAS - n} pruebas más para poder condenar"
        if n < TOTAL_PISTAS:
            return "Acusa al culpable o sigue descartando sospechosos"
        return "Acusa al culpable en la sala de interrogatorios"

    def dibujar_hud(self, screen):
        sc = self.current_scene
        n = self.inventory.count()
        r = pygame.Rect(ANCHO - 330, 12, 316, 66)
        draw_panel(screen, r, (16, 16, 24), (200, 180, 120), 215, 8, 2)
        draw_text(screen, self.font_med, f"Pistas: {n}/{TOTAL_PISTAS}", (255, 220, 100), (r.x + 14, r.y + 6))
        barra = pygame.Rect(r.x + 14, r.y + 36, 288, 8)
        pygame.draw.rect(screen, (50, 50, 60), barra, border_radius=4)
        pygame.draw.rect(screen, (250, 214, 120), (barra.x, barra.y, int(barra.width * n / TOTAL_PISTAS), 8), border_radius=4)
        corte = barra.x + int(barra.width * PISTAS_MINIMAS / TOTAL_PISTAS)
        pygame.draw.line(screen, (255, 255, 255), (corte, barra.y - 3), (corte, barra.bottom + 3), 2)
        txt = self.objetivo()
        recortado = self._hud_txt.get(txt)
        if recortado is None:
            recortado = txt
            while self.font_tiny.size(recortado)[0] > 288:
                recortado = recortado[:-2]
            self._hud_txt[txt] = recortado
        screen.blit(_texto_render(self.font_tiny, recortado, (210, 210, 220)), (r.x + 14, r.y + 47))
        if sc.permite_hud:
            nombre = LUGARES.get(self.current_scene_key, "")
            draw_panel(screen, (14, 12, 420, 40), (16, 16, 24), (200, 180, 120), 215, 8, 2)
            draw_text(screen, self.font_med, nombre, (255, 236, 160), (28, 20))
            draw_text(screen, self.font_tiny, "[Z] Cuaderno   [M] Mapa   [O] Volver   [Esc] Opciones", (230, 230, 230), (80, ALTO - 24) if False else (28, 56))

    def dibujar_dialogo(self, screen):
        d = self.dialogue.current_dialogue
        if not (self.dialogue.is_active and d):
            return
        box = pygame.Rect(40, ALTO - 190, ANCHO - 80, 160)
        draw_panel(screen, box, (20, 20, 30), (220, 190, 130), 240, 12, 3)
        if d.get("imagen"):       # vista de un documento (como lo ve Patrick)
            doc = self.assets.load_sprite(d["imagen"], None)
            if doc:
                alto = 400
                im = self.assets.scaled(doc, (int(doc.get_width() * alto / doc.get_height()), alto), False)
                r = im.get_rect(midtop=(ANCHO // 2, 24))
                pygame.draw.rect(screen, (20, 20, 30), r.inflate(16, 16), border_radius=8)
                screen.blit(im, r)
        av = self.assets.load_portrait(d.get("avatar", "secundario_asistente"), (112, 112))
        if av:
            screen.blit(av, (box.x + 18, box.y + 22))
            pygame.draw.rect(screen, (220, 190, 130), (box.x + 18, box.y + 22, 112, 112), 2)
        draw_text(screen, self.font_med, d["speaker"], (250, 210, 100), (box.x + 150, box.y + 14))
        for i, l in enumerate(wrap_text(self.font_med, self.dialogue.texto_visible(), box.width - 190)[:3]):
            screen.blit(self.font_med.render(l, True, (255, 255, 255)), (box.x + 150, box.y + 52 + i * 30))
        if self.dialogue.chars >= len(d["text"]) and (pygame.time.get_ticks() // 400) % 2 == 0:
            screen.blit(self.icons.tecla("E"), (box.right - 56, box.bottom - 48))

    def dibujar_toasts(self, screen):
        y = 92
        for t in self.toasts:
            a = min(1.0, t["t"] / 12) * min(1.0, (200 - t["t"]) / 20)
            w = max(self.font_med.size(t["titulo"])[0], self.font_small.size(t["sub"])[0]) + 60
            r = pygame.Rect(ANCHO // 2 - w // 2, int(y - 20 * (1 - min(1.0, t["t"] / 12))), w, 58)
            if a > 0.5:
                draw_panel(screen, r, (30, 60, 40), (120, 230, 150), int(240 * a), 10, 2)
                draw_text(screen, self.font_med, t["titulo"], (255, 255, 255), (r.centerx, r.y + 6), center=True)
                draw_text(screen, self.font_small, t["sub"], (190, 240, 200), (r.centerx, r.y + 32), center=True)
            y += 66

    def _bloques_pixel(self, screen, prog):
        if getattr(self, "_fade_thr", None) is None:
            import random as _r
            _g = _r.Random(7)
            self._fade_thr = [_g.random() for _ in range(27 * 15)]
        for i, th in enumerate(self._fade_thr):
            if th < prog:
                pygame.draw.rect(screen, (0, 0, 0), ((i % 27) * 48, (i // 27) * 48, 48, 48))

    def dibujar_fade(self, screen):
        if self.salida_t > 0:         # salida: los bloques se van oscureciendo
            self._bloques_pixel(screen, 1.0 - self.salida_t / float(self.salida_len))
            return
        if self.fade_t <= 0:
            return
        if self.fade_t > self.fade_len:
            alpha = 255
        else:
            alpha = int(255 * self.fade_t / self.fade_len)
        if self.fade_banner:
            # transiciones de ascensor/escalera: desvanecido pixelado (bloques que desaparecen al azar)
            prog = 1.0 if self.fade_t > self.fade_len else self.fade_t / float(self.fade_len)
            self._bloques_pixel(screen, prog)
        else:
            velo = pygame.Surface((ANCHO, ALTO))
            velo.fill((0, 0, 0))
            velo.set_alpha(alpha)
            screen.blit(velo, (0, 0))
        if self.fade_banner and self.fade_t > self.fade_len // 2:
            draw_text(screen, self.font_big, self.fade_banner, (255, 236, 160), (ANCHO // 2, ALTO // 2 - 20), center=True, shadow=False)

    # --- controles tactiles ---
    JOY_C, JOY_R = (170, ALTO - 150), 120
    BOTONES_TOUCH = {   # tecla -> (centro, radio, etiqueta)
        pygame.K_e: ((ANCHO - 120, ALTO - 150), 62, "E"),
        pygame.K_z: ((ANCHO - 120, ALTO - 290), 40, "Z"),
        pygame.K_m: ((ANCHO - 245, ALTO - 270), 40, "M"),
        pygame.K_ESCAPE: ((ANCHO - 375, 36), 24, "II"),
    }
    RUN_TOUCH = ((ANCHO - 255, ALTO - 120), 44, "▶▶")

    def _touch_activo(self):
        return self.current_scene.permite_hud and not self.dialogue.is_active and not self.notebook_open and self.overlay is None

    def _touch_en_control(self, pos):
        if math.hypot(pos[0] - self.JOY_C[0], pos[1] - self.JOY_C[1]) < self.JOY_R + 40:
            return True
        for c, r, _t in list(self.BOTONES_TOUCH.values()) + [self.RUN_TOUCH]:
            if math.hypot(pos[0] - c[0], pos[1] - c[1]) < r + 12:
                return True
        return False

    def _touch_joy(self, pos):
        dx, dy = pos[0] - self.JOY_C[0], pos[1] - self.JOY_C[1]
        d = math.hypot(dx, dy)
        if d < 18:
            self.touch_dir = [0.0, 0.0]
        else:
            f = min(1.0, d / self.JOY_R)
            self.touch_dir = [dx / d * f, dy / d * f]

    def _touch_evento(self, event):
        """Dedos -> joystick virtual y botones (E, Z, M, Esc, correr). Devuelve True si el evento se consume."""
        t = event.type
        if t == pygame.FINGERUP:
            m = self._dedos.pop(event.finger_id, None)
            if m == "joy":
                self.touch_dir = [0.0, 0.0]
            elif m == "run":
                self.touch_run = False
            return m is not None
        if t in (pygame.FINGERDOWN, pygame.FINGERMOTION):
            pos = (event.x * ANCHO, event.y * ALTO)
            if not self._touch_activo():
                return False
            if t == pygame.FINGERMOTION:
                if self._dedos.get(event.finger_id) == "joy":
                    self._touch_joy(pos)
                    return True
                return False
            if math.hypot(pos[0] - self.JOY_C[0], pos[1] - self.JOY_C[1]) < self.JOY_R + 40:
                self._dedos[event.finger_id] = "joy"
                self._touch_joy(pos)
                return True
            c, r, _t = self.RUN_TOUCH
            if math.hypot(pos[0] - c[0], pos[1] - c[1]) < r + 12:
                self._dedos[event.finger_id] = "run"
                self.touch_run = True
                return True
            for tecla, (c, r, _t) in self.BOTONES_TOUCH.items():
                if math.hypot(pos[0] - c[0], pos[1] - c[1]) < r + 12:
                    self.procesar_evento(pygame.event.Event(pygame.KEYDOWN, key=tecla, mod=0, unicode=""))
                    return True
            return False
        if t in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION):
            # el toque tambien genera "clic": si cae sobre un control, no debe interactuar con el escenario
            return self._touch_activo() and self._touch_en_control(event.pos)
        return False

    def dibujar_touch(self, screen):
        # dibujo directo (sin superficie intermedia por fotograma)
        c = self.JOY_C
        base = getattr(self, "_joy_base", None)
        if base is None:
            base = pygame.Surface((self.JOY_R * 2, self.JOY_R * 2), pygame.SRCALPHA)
            pygame.draw.circle(base, (20, 20, 30, 110), (self.JOY_R, self.JOY_R), self.JOY_R)
            pygame.draw.circle(base, (250, 214, 120, 160), (self.JOY_R, self.JOY_R), self.JOY_R, 3)
            self._joy_base = base
        screen.blit(base, (c[0] - self.JOY_R, c[1] - self.JOY_R))
        kx, ky = c[0] + self.touch_dir[0] * self.JOY_R * 0.7, c[1] + self.touch_dir[1] * self.JOY_R * 0.7
        pygame.draw.circle(screen, (250, 214, 120), (int(kx), int(ky)), 38)
        pygame.draw.circle(screen, (60, 50, 20), (int(kx), int(ky)), 38, 3)
        for centro, r, txt in list(self.BOTONES_TOUCH.values()) + [self.RUN_TOUCH]:
            activo = txt == "▶▶" and self.touch_run
            pygame.draw.circle(screen, (250, 214, 120) if activo else (30, 30, 42), centro, r)
            pygame.draw.circle(screen, (250, 214, 120), centro, r, 3)
            draw_text(screen, self.font_med if r < 50 else self.font_big, txt if txt != "▶▶" else ">>",
                      (20, 20, 20) if activo else (255, 236, 160), (centro[0], centro[1] - (11 if r < 50 else 17)),
                      shadow=False, center=True)

    # --- bucle principal ---
    def procesar_evento(self, event):
        if self.fade_t > self.fade_len:
            return
        if self.overlay is not None:
            self.overlay.handle(event)
            return
        if self.touch and self._touch_evento(event):
            return
        if self.notebook_open:
            self._evento_cuaderno(event)
            return
        if self.dialogue.is_active:
            if (event.type == pygame.KEYDOWN and event.key in (pygame.K_e, pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER)) \
                    or (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1):
                self.dialogue.avanzar()
                self.sfx("click")
            return
        sc = self.current_scene
        if event.type == pygame.KEYDOWN:
            en_juego = sc.permite_hud or getattr(sc, "mostrar_contador", False)
            if en_juego and event.key == pygame.K_ESCAPE and self.current_scene_key != "resuelto":
                self.abrir_opciones(self.current_scene_key)
                return
            if sc.permite_hud and event.key in (pygame.K_z, pygame.K_TAB):
                self.notebook_open = True
                self.sfx("click")
                return
        sc.handle_input(event)

    def update(self):
        self.dialogue.update(self.velocidad_texto())
        if self.overlay is not None:
            self.overlay.update()
            if self.overlay.terminado:
                ov, self.overlay = self.overlay, None
                if ov.al_cerrar:
                    ov.al_cerrar(ov.ok)
        self.current_scene.update()
        for t in self.toasts:
            t["t"] += 1
        self.toasts = [t for t in self.toasts if t["t"] < 200]
        if self.salida_t > 0:
            self.salida_t -= 1
            if self.salida_t == 0 and self.salida_args:
                d_, sp_, bn_ = self.salida_args
                self.salida_args = None
                self.change_scene(d_, spawn=sp_, banner=bn_)
        if self.fade_t > 0:
            self.fade_t -= 1

    def render(self):
        self.current_scene.render(self.screen)
        sc = self.current_scene
        if (sc.permite_hud or getattr(sc, "mostrar_contador", False)) and self.current_scene_key != "resuelto":
            self.dibujar_hud(self.screen)
        elif self.current_scene_key == "resuelto":
            pass
        if self.touch and self.current_scene.permite_hud and not self.dialogue.is_active and not self.notebook_open and self.overlay is None:
            self.dibujar_touch(self.screen)
        self.dibujar_dialogo(self.screen)
        if self.overlay is not None:
            self.overlay.draw(self.screen)
        if self.notebook_open:
            self.dibujar_cuaderno(self.screen)
        self.dibujar_toasts(self.screen)
        self.dibujar_fade(self.screen)

    def run(self):
        running = True
        while running and not self.salir:
            self.clock.tick(FPS)
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
                    self.options["pantalla_completa"] = not self.options["pantalla_completa"]
                    self.aplicar_opciones()
                    self.guardar()
                else:
                    self.procesar_evento(event)
            self.update()
            self.render()
            if "--diag" in sys.argv and self.assets.diag:
                try:
                    ext = pygame.image.get_extended()
                except Exception:
                    ext = "?"
                for i, l in enumerate(["DIAG ext=%s cwd=%s" % (ext, os.getcwd())[:110]] + self.assets.diag):
                    draw_text(self.screen, self.font_small, l, (255, 80, 80), (10, 8 + i * 18))
            pygame.display.flip()
        if self.progreso.get("partida"):
            self.guardar()
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    game = GameEngine()
    game.run()
