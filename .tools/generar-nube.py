"""Genera la app de la nube: login + las pantallas de tienda y coordinación
   + sincronización. Reutiliza los datos ya generados en docs/momentos/."""
import base64
import json
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")


def extraer(ruta):
    h = open(ruta, encoding="utf-8").read()
    m = re.search(r"const D = (\{.*?\});\n", h, re.S)
    if not m:
        raise SystemExit(f"no encuentro los datos en {ruta}")
    return json.loads(m.group(1))


# Los turnos REALES, sacados de PlantillasHorarios.xlsx (carpeta de siempre).
# Cuadran con el documento: tienda 20,33 h/semana · coord. 31,25 y 21,0.
#
# Horas de cada tramo: 11-14,30=3,5 · 9,30-14,30=5 · 10,30-15=4,5 · 17-21,30=4,5
#   9-15=6 · 7-14,30=7,5 · 8-15=7 · 10-15=5 · 7-13,30=6,5 · 9-12=3 · 7-13=6 · 8-10=2

# Los tres turnos de tienda (lunes=0 ... domingo=6)
TURNOS_TIENDA = {
    "A": {"nombre": "Mañanas y sábado",
          "dias": {1: 3.5, 2: 3.5, 3: 5, 4: 3.5, 5: 4.5}},            # 20,0 h
    "B": {"nombre": "Lunes mañana y tardes",
          "dias": {0: 3.5, 1: 4.5, 2: 4.5, 3: 4.5, 4: 4.5}},          # 21,5 h
    "C": {"nombre": "Domingo entero y tardes",
          "dias": {0: 4.5, 5: 4.5, 6: 10.5}},                          # 19,5 h
}
TIENDA_ANCLA = "2026-10-19"          # la semana que se dictó...
TIENDA_SEMANA_ANCLA = 3              # ...era la semana 3 del ciclo
TIENDA_SEMANAS = {
    1: {1: "A", 2: "B", 3: "C"},
    2: {1: "B", 2: "C", 3: "A"},
    3: {1: "C", 2: "A", 3: "B"},
}

# Las cuatro semanas de coordinación, tal cual la hoja
COORD_SEMANAS = {
    1: {1: {0: 7.5, 3: 7.5, 4: 7.5, 5: 7, 6: 6},
        2: {2: 6.5, 3: 3}},
    2: {1: {0: 7.5, 2: 6.5, 3: 7.5, 5: 5, 6: 6},
        2: {3: 3, 4: 7.5, 5: 7, 6: 7}},
    3: {1: {0: 7.5, 2: 6.5, 3: 7.5},
        2: {3: 3, 4: 7.5, 5: 7, 6: 6}},
    4: {1: {2: 6.5, 3: 7.5, 4: 7.5, 5: 7, 6: 7},
        2: {0: 6.5, 3: 3, 4: 6, 5: 5, 6: 6}},
}

# Las cuatro semanas de la oficina (hoja «Turnos Gerencia»)
OFICINA_SEMANAS = {
    1: {0: 7.5, 1: 7.5, 2: 7.5, 3: 7.5, 4: 7.5, 6: 7},
    2: {0: 7.5, 1: 7.5, 2: 7.5, 3: 7.5, 4: 7.5},
    3: {0: 7.5, 1: 7.5, 2: 7.5, 3: 7.5, 4: 7.5, 5: 2, 6: 7},
    4: {0: 7.5, 1: 7.5, 2: 7.5, 3: 7.5},
}
AUSENCIAS = [
    {"puesto": "coordinacion", "numero": 2, "desde": "2026-10-19",
     "hasta": "2026-10-25", "cubre": "Jefa"},
    # Navidad: Coordinadora 2 de vacaciones del 28/12/2026 al 4/1/2027 (los dos días incluidos)
    {"puesto": "coordinacion", "numero": 2, "desde": "2026-12-28",
     "hasta": "2027-01-04", "cubre": ""},
]

# El lunes 26/10/2026 empieza la semana 1 de coordinación y oficina.
CICLO_ANCLA = "2026-10-26"

OP = extraer("docs/momentos/tienda.html")
CO = extraer("docs/momentos/coordinacion.html")

# ============================================================== GERENCIA
# La gerencia no recorre una lista: elige de una bandeja. Pero la bandeja
# tiene un orden, que es el de las fechas.
GER_ENTRADA = [
    {"t": "En la tienda hasta las 9:00",
     "n": "Ayudando a coordinación y/o haciendo tareas de coordinación y tienda · "
          "en verano se entra a las 8:00, así que es una hora"},
]

# Los miércoles: adelantar los pedidos
GER_MIERCOLES = [
    {"t": "Digasa · preparar o adelantar el pedido"},
    {"t": "Cofresa · preparar o adelantar el pedido"},
]

# Frutas Tito: los lunes y los viernes
GER_FRUTAS = [
    {"t": "Frutas Tito · precios y etiquetas",
     "partes": ["Precios", "Etiquetas"]},
]

GER_HOY = [
    {"t": "Mirar los bancos"},
    {"t": "Hacer la caja", "n": "Del día o de días anteriores · se acumula",
     "partes": ["Caja del día", "Cajas pendientes de días anteriores"]},
    {"t": "Dar entrada a todo el género que llega"},
    {"t": "Actualizar precios"},
    {"t": "Sacar etiquetas de precios", "n": "Por género nuevo o por actualización"},
]

GER_LUNES = [
    {"t": "Cofresa · antes de las 11:00", "hora": "11:00",
     "partes": ["Preparar el pedido", "Validar el pedido", "Transmitir (DiTrans)"]},
    {"t": "Digasa · contar y pedir al comercial",
     "partes": ["Contar leche", "Contar refrescos", "Contar cervezas",
                "Pedir al comercial por WhatsApp"]},
    {"t": "La oferta manual del comercial",
     "partes": ["Estudiarla", "Preparar el pedido", "Pedir al comercial por WhatsApp"]},
    {"t": "Digasa · el pedido de planta", "n": "Empieza hoy y acaba el martes",
     "partes": ["Mirar el stock del almacén", "Mirar el stock de la tienda",
                "Ir haciendo el pedido con la pistola", "Validar en la pistola",
                "Cargar en «pedidos planta»", "Dejarlo pendiente hasta el martes"]},
]

GER_MARTES = [
    {"t": "Cerrar el pedido de planta",
     "partes": ["Revisar", "Validar", "Transmitir a la central (DiTrans)"]},
    {"t": "Hacer los talones"},
    {"t": "Organizar los papeles"},
]

GER_MES = [
    {"t": "Relación de horas a la asesoría laboral",
     "n": "2 últimos días del mes y 3 primeros del siguiente · domingos, festivos y vacaciones",
     "cuando": "horas"},
    {"t": "Asesoría fiscal: ventas, comisiones de datáfonos y de bancos",
     "n": "10 primeros días del mes", "cuando": "asesoria"},
    {"t": "Transferencia de la hipoteca",
     "n": "El último día hábil antes del 17", "cuando": "hipoteca"},
    {"t": "Extracto bancario y cotejo",
     "n": "Del 20 al 30, en martes o miércoles", "cuando": "extracto",
     "partes": ["Sacar el extracto en Excel",
                "Comprobar que los cargos e ingresos son facturas o ventas",
                "Cotejar los dos documentos",
                "Apuntar desde qué día va el siguiente"]},
]

GER_OFERTAS = [
    {"t": "Preparar las ofertas", "n": "Jueves o viernes antes del «hasta»",
     "partes": ["Dar de alta las ofertas nuevas", "Sacar las etiquetas",
                "Organizar los stoppers", "Marcar que está preparado"]},
    {"t": "Pegar la cartelería grande", "n": "El lunes del «hasta»"},
]

# Los 15 festivos de 2026 (para saber qué día es hábil)
# Los festivos que caen siempre en el mismo día (nacionales y locales);
# los de Semana Santa se calculan para cada año en la app.
FESTIVOS_FIJOS = {
    "01-01": "Año Nuevo", "01-06": "Reyes", "03-19": "San José",
    "04-28": "San Prudencio", "05-01": "Día del Trabajo", "07-25": "Santiago",
    "08-15": "Asunción", "10-12": "El Pilar", "11-01": "Todos los Santos",
    "12-06": "Constitución", "12-08": "Inmaculada", "12-25": "Navidad",
}
FESTIVOS_2026 = [
    "2026-01-01", "2026-01-06", "2026-03-19", "2026-04-02", "2026-04-03",
    "2026-04-06", "2026-04-28", "2026-05-01", "2026-07-25", "2026-08-15",
    "2026-10-12", "2026-11-01", "2026-12-06", "2026-12-08", "2026-12-25",
]

# ============================================================== ASADOR
# Tareas del puesto de fin de semana (Asador). Se editan desde Actividades (Jefa).
# El sábado y el domingo tienen su lista ordinaria; dentro de En el Asador van
# los tres bloques. La tarea con resumen=True abre el resumen de Cocina.
ASADOR = {'inicio': {'sabado': {'titulo': 'Tareas ordinarias de sábado',
                       'tareas': [{'t': 'Walkie', 'n': '', 'partes': []},
                                  {'t': 'Tarea Diaria Urgente (+Quitar telarañas dentro y fuera)',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Frentear leche / Yogures / Fruta / Congelado',
                                   'n': 'A lo largo del turno',
                                   'partes': []},
                                  {'t': 'Preparar relleno pollos', 'n': '', 'partes': []},
                                  {'t': 'Vaciar cubeta bajo cámara pollos y limpiar fregonas',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Preparar paquetes gominolas (1 hora)', 'n': '', 'partes': []},
                                  {'t': 'Limpiar: Freidoras / Filtros Extractor / Azulejos / Bajo Fregadera '
                                        '/ Detrás del asador / Puertas',
                                   'n': 'Apuntar lo que se limpia',
                                   'partes': []},
                                  {'t': 'Calcular envases para finde y subir: envase+tapa de: pollos, '
                                        'codillos, 1 ración, patatas 2 raciones. Bolsas camiseta',
                                   'n': 'TARJETA!!!!!',
                                   'partes': []},
                                  {'t': 'Subir Monta', 'n': '', 'partes': []},
                                  {'t': 'Colocar tienda (MUCHO CUIDADO CON CADUCIDADES)',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Ordenar almacén (30 min)', 'n': '', 'partes': []},
                                  {'t': 'Limpiar y recoger la calle (alrededor de la tienda)',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Reponer bebidas frías (no pegar atrás) (2 cámaras)',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Poner el walkie a cargar a las 14:30 horas', 'n': '', 'partes': []},
                                  {'t': 'Tirar cartones (desechos y sin plásticos)',
                                   'n': 'Contenedor Azul',
                                   'partes': []},
                                  {'t': 'Tirar plásticos', 'n': 'Contenedor Amarillo', 'partes': []},
                                  {'t': 'Tirar basuras', 'n': 'Contenedor gris (restos)', 'partes': []},
                                  {'t': 'Recoger walkie y guardarlo en su sitio a las 15:00 horas',
                                   'n': '',
                                   'partes': []},
                                  {'t': 'Antes de irnos, comprobar congeladores y cámaras frío',
                                   'n': 'Cerrados y encendidos',
                                   'partes': []}]},
            'domingo': {'titulo': 'Tareas ordinarias de domingo',
                        'tareas': [{'t': 'Walkie', 'n': '', 'partes': []},
                                   {'t': 'Tarea Diaria Urgente y Limpiar Fregonas', 'n': '', 'partes': []},
                                   {'t': 'Subir Monta', 'n': '', 'partes': []},
                                   {'t': 'Subir Pan', 'n': '', 'partes': []},
                                   {'t': 'Pintar Bollería', 'n': '', 'partes': []},
                                   {'t': 'Colocar tienda (MUCHO CUIDADO CON CADUCIDADES)',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Reponer y/o frentear pan molde (hay 2 expositores)',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Reponer y/o frentear snacks y paquetería (matutano, grefusa, '
                                         'tosfrit)',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Subir Montas y colocar (CUIDADO CADUCIDADES)',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Reponer bebidas frías (no pegar atrás) (2 cámaras)',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Vaciar cubeta bajo cámara pollos', 'n': '', 'partes': []},
                                   {'t': 'Poner el walkie a cargar a las 14:30 horas', 'n': '', 'partes': []},
                                   {'t': 'Tirar cartones (desechos y sin plásticos)',
                                    'n': 'Contenedor Azul',
                                    'partes': []},
                                   {'t': 'Tirar plásticos', 'n': 'Contenedor Amarillo', 'partes': []},
                                   {'t': 'Tirar basuras', 'n': 'Contenedor gris (restos)', 'partes': []},
                                   {'t': 'Recoger walkie y guardarlo en su sitio a las 15:00 horas',
                                    'n': '',
                                    'partes': []},
                                   {'t': 'Antes de irnos, comprobar congeladores y cámaras frío',
                                    'n': 'Cerrados y encendidos',
                                    'partes': []}]}},
 'enAsador': [{'titulo': 'Inicio de jornada',
               'tareas': [{'t': 'Desinfectar superficies y bandeja del asador', 'n': '', 'partes': []},
                          {'t': 'Preparar pollos y codillos', 'n': '', 'partes': []},
                          {'t': 'Verter botella de 1,5litros de agua', 'n': '', 'partes': []},
                          {'t': 'Añadir salsa concentrada', 'n': '', 'partes': []},
                          {'t': 'Apagar cámara frigorífica', 'n': '', 'partes': []},
                          {'t': 'Abrir gas', 'n': '', 'partes': []},
                          {'t': 'Encender extractor', 'n': '', 'partes': []},
                          {'t': 'Encender ventilador (encima cámara)', 'n': '', 'partes': []},
                          {'t': 'Encender asador (botón rojo + fuegos)', 'n': '', 'partes': []},
                          {'t': 'Reponer TODOS los envases', 'n': '(**)', 'partes': []},
                          {'t': 'Reponer ingredientes: relleno, sal, aceite, vinagre, guindillas, mayonesa, '
                                'ketchup, ajos, brandy, fino,...',
                           'n': '',
                           'partes': []},
                          {'t': 'Guardar el pan encargado', 'n': '', 'partes': []},
                          {'t': 'Preparar raciones a las 12:00horas',
                           'n': 'Cambiar enchufes ?????',
                           'partes': []},
                          {'t': 'Recontar los pollos y codillos a las 12:00', 'n': '', 'partes': []},
                          {'t': 'OBLIGATORIO: bañar pollos/codillos cada 30 min máximo',
                           'n': '',
                           'partes': []},
                          {'t': 'Mantener la cocina siempre limpia y recogida', 'n': '', 'partes': []},
                          {'t': 'Domingo 12,30h congelar y contar pollos frescos en bolsas de 6ud',
                           'n': '',
                           'partes': []}]},
              {'titulo': 'Final de jornada',
               'tareas': [{'t': 'Fregar todos los utensilios, secar y dejarlos en su sitio',
                           'n': '',
                           'partes': []},
                          {'t': 'Limpiar azulejos de la pared', 'n': '', 'partes': []},
                          {'t': 'Limpiar mesas nuevas (baldas, patas y RUEDAS)',
                           'n': 'Con trapo húmedo / alcohol quemar',
                           'partes': []},
                          {'t': 'Recoger la cocina (dejarla como se encontró)', 'n': '', 'partes': []},
                          {'t': 'Apagar asador (fuegos y botón rojo)', 'n': '', 'partes': []},
                          {'t': 'Cerrar gas', 'n': '', 'partes': []},
                          {'t': 'Apagar extractor cuando se refresca la cocina', 'n': '', 'partes': []},
                          {'t': 'Apagar ventilador (encima cámara)', 'n': '', 'partes': []},
                          {'t': 'Encender cámara frigorífica', 'n': 'Cambiar enchufes ?????', 'partes': []},
                          {'t': 'Tirar basura y cartones', 'n': '', 'partes': []},
                          {'t': 'Fregar suelo de cocina con agua y lejía', 'n': '', 'partes': []},
                          {'t': 'AVISAR AL ENCARGADO PARA QUE DÉ EL VISTO BUENO AL CIERRE',
                           'n': '',
                           'partes': []}]},
              {'titulo': 'Cierre de tienda (14:30)',
               'tareas': [{'t': 'Poner el walkie a cargar', 'n': 'SIN FALTA', 'partes': []},
                          {'t': 'Hacer resumen total de ventas', 'n': '', 'resumen': True, 'partes': []},
                          {'t': 'Recoger walkie y guardarlo en su sitio APAGADO!!!!',
                           'n': '',
                           'partes': []}]}]}

DATOS = {
    "tienda": {
        "manana": OP["manana"],
        "tarde": OP["tarde"],
        "cierre": OP["cierre"],
        # la lista del desplegable "Con qué producto" de las tareas de limpieza.
        # Se quedaba fuera, y al llegar a esas tareas la app se caía.
        "productos": OP.get("productos", ["AL28", "Otro (¿cuál?)"]),
    },
    "coordinacion": {
        "apertura": CO["apertura"],
        "dia": CO["dia"],
        "cierre": CO["cierre"],
    },
    "asador": ASADOR,
    "turnos": {
        "tienda": TURNOS_TIENDA,
        "tiendaAncla": TIENDA_ANCLA,
        "tiendaSemanaAncla": TIENDA_SEMANA_ANCLA,
        "tiendaSemanas": TIENDA_SEMANAS,
        "coord": COORD_SEMANAS,
        "oficina": OFICINA_SEMANAS,
        "cicloAncla": CICLO_ANCLA,
        "ausencias": AUSENCIAS,
    },
    "gerencia": {
        "entrada": GER_ENTRADA,
        "hoy": GER_HOY, "lunes": GER_LUNES, "martes": GER_MARTES,
        "mes": GER_MES, "ofertas": GER_OFERTAS, "festivos": FESTIVOS_2026, "festivosFijos": FESTIVOS_FIJOS,
        "miercoles": GER_MIERCOLES, "frutas": GER_FRUTAS,
    },
}

LOGO = "data:image/png;base64," + base64.b64encode(
    open("docs/marca/logo-o-blanco.png", "rb").read()).decode()

print(f"  tienda: mañana {len(OP['manana']['rutina'])} + tarde {len(OP['tarde']['rutina'])} "
      f"+ cierre {len(OP['cierre'])} bloques")
print(f"  coordinación: apertura {len(CO['apertura'])} patrones + "
      f"día {len(CO['dia']['rutina'])} + cierre {len(CO['cierre'])}")

HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Tienda Malato · tareas</title>
<meta name="theme-color" content="#1E9A45">
<style>
  :root{
    --verde:#2EC258; --verde-oscuro:#1E9A45; --verde-claro:#5CD47F;
    --verde-suave:#EFFAF2; --tinta:#13251A; --gris:#5E6E63; --borde:#D6EDDD;
    --azul:#1E6FA8; --rojo:#B3261E; --ambar:#D97706;
  }
  *{box-sizing:border-box}
  html,body{margin:0; padding:0}
  body{background:var(--verde-suave); color:var(--tinta);
       font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif; line-height:1.5;
       -webkit-tap-highlight-color:transparent}
  button{font-family:inherit}

  /* ------------------------------------------------ entrar */
  #login{max-width:520px; margin:0 auto; padding:26px 20px 60px}
  .caja-login{background:#fff; border:1px solid var(--borde); border-radius:18px;
              padding:24px 20px; box-shadow:0 2px 10px rgba(19,37,26,.05)}
  .marca{display:flex; align-items:center; gap:14px; margin-bottom:22px}
  .marca .cubo{width:62px; height:62px; background:linear-gradient(135deg,var(--verde),var(--verde-oscuro));
               border-radius:16px; display:flex; align-items:center; justify-content:center; padding:9px}
  .marca .cubo img{max-width:100%; max-height:100%; object-fit:contain}
  .marca h1{margin:0; font-size:21px; line-height:1.2}
  .marca p{margin:2px 0 0; font-size:13px; color:var(--gris)}
  .rotulo{font-size:12.5px; font-weight:700; color:var(--verde-oscuro);
          text-transform:uppercase; letter-spacing:.04em; margin:18px 0 8px}
  .opciones{display:flex; gap:8px; flex-wrap:wrap}
  .op{border:2px solid var(--borde); background:#fff; border-radius:11px; padding:11px 16px;
      font-size:14.5px; font-weight:600; color:var(--verde-oscuro); cursor:pointer}
  .op[aria-pressed=true]{background:var(--verde); border-color:var(--verde); color:#fff}
  .op:disabled{opacity:.35; cursor:not-allowed}
  .entrar{width:100%; margin-top:24px; border:none; border-radius:13px; padding:16px;
          font-size:16.5px; font-weight:700; color:#fff; cursor:pointer;
          background:linear-gradient(135deg,var(--verde),var(--verde-oscuro))}
  .entrar:disabled{opacity:.4; cursor:not-allowed}
  .aviso-mini{margin-top:14px; font-size:12px; color:var(--gris); text-align:center}

  /* ------------------------------------------------ app */
  header{background:linear-gradient(135deg,var(--verde) 0%,var(--verde-oscuro) 100%);
         color:#fff; padding:14px 18px; position:sticky; top:0; z-index:10;
         text-shadow:0 1px 2px rgba(0,0,0,.18)}
  .fila-sup{display:flex; align-items:center; gap:12px}
  .logo{width:46px; height:46px; flex:0 0 auto; background:#fff; border-radius:12px;
        display:flex; align-items:center; justify-content:center; padding:6px}
  .logo img{max-width:100%; max-height:100%; object-fit:contain}
  header h1{margin:0; font-size:17px}
  header .sub{font-size:11.5px; opacity:.95}
  .quien{margin-left:auto; text-align:right; font-size:11.5px; line-height:1.35}
  .quien b{font-size:13px; display:block}
  .quien button{background:rgba(255,255,255,.22); border:none; color:#fff; border-radius:8px;
                padding:4px 9px; font-size:11px; margin-top:4px; cursor:pointer}
  .prog{display:none}   /* la barra de arriba sobra: el cumplimiento se ve abajo (D-399) */
  .prog-viejo{margin-top:10px}
  .prog .txt{display:flex; justify-content:space-between; font-size:12px; margin-bottom:4px; opacity:.95}
  .prog .barra{height:8px; background:rgba(255,255,255,.28); border-radius:5px; overflow:hidden}
  .prog .barra i{display:block; height:100%; background:#fff; width:0; transition:width .3s; border-radius:5px}

  .estado-sync{font-size:11.5px; padding:6px 18px; background:#fff; border-bottom:1px solid var(--borde);
               display:flex; align-items:center; gap:7px; color:var(--gris)}
  .punto{width:8px; height:8px; border-radius:50%; background:var(--borde); flex:0 0 auto}
  .punto.ok{background:var(--verde)}
  .punto.error{background:var(--rojo)}
  .punto.trabajando{background:var(--ambar)}

  main{max-width:760px; margin:0 auto; padding:14px 16px 80px}
  /* D-418: la pestaña «Turno» de la Jefa (la tabla semanal) necesita más ancho */
  body.turnos-ancho main{max-width:1360px; padding-bottom:18px}
  #cuerpo .turno-marco{position:relative; border-radius:16px; overflow:hidden; background:#F1FAF4;
       border:1px solid var(--borde); box-shadow:0 1px 2px rgba(19,37,26,.05), 0 10px 26px rgba(19,37,26,.07)}
  #cuerpo .turno-marco iframe{display:block; width:100%; height:calc(100vh - 230px); height:calc(100dvh - 230px);
       min-height:560px; border:0; background:#F1FAF4}
  /* D-419: los papeles de nóminas de la pestaña «Turno» de la Jefa (encima de la tabla) */
  #cuerpo .turno-papeles{display:flex; flex-wrap:wrap; align-items:center; gap:7px 10px; margin:0 0 10px;
       padding:9px 12px; border-radius:14px; background:#fff; border:1px solid var(--borde);
       box-shadow:0 1px 2px rgba(19,37,26,.05)}
  #cuerpo .turno-papeles[hidden]{display:none;}
  #cuerpo .turno-papeles .tp-titulo{display:flex; flex-direction:column; line-height:1.25; margin-right:auto}
  #cuerpo .turno-papeles .tp-titulo b{font-size:13.5px; color:var(--verde-oscuro)}
  #cuerpo .turno-papeles .tp-titulo span{font-size:11.5px; color:var(--gris)}
  #cuerpo .turno-papeles .tp-botones{display:flex; flex-wrap:wrap; align-items:center; gap:7px 8px}
  #cuerpo .turno-papeles .tp-btn{border:2px solid var(--verde); background:var(--verde); color:#fff;
       border-radius:10px; padding:8px 14px; font-size:13px; font-weight:700; cursor:pointer; white-space:nowrap}
  #cuerpo .turno-papeles .tp-btn:hover{filter:brightness(1.05)}
  #cuerpo .turno-papeles .tp-btn.tp-pdf{background:#fff; color:var(--verde-oscuro)}
  #cuerpo .turno-papeles .tp-mes{font-size:12px; font-weight:700; color:var(--verde-oscuro)}
  #cuerpo .turno-papeles .tp-sel{border:1px solid var(--borde); border-radius:9px; padding:7px 9px;
       font-family:inherit; font-size:12.5px; background:#fff; color:var(--tinta); max-width:100%}
  #cuerpo .turno-papeles .tp-aviso{flex:1 1 100%; font-size:11.5px; color:var(--gris); min-height:15px}
  #cuerpo .turno-papeles .tp-aviso.ok{color:var(--verde-oscuro); font-weight:600}
  #cuerpo .turno-papeles .tp-aviso.error{color:#B42318; font-weight:600}
  @media (max-width:620px){
    #cuerpo .turno-papeles .tp-titulo{flex:1 1 100%}
    #cuerpo .turno-papeles .tp-botones{flex:1 1 100%}
    #cuerpo .turno-papeles .tp-btn{flex:1 1 auto}
  }
  .tabs{display:flex; gap:7px; margin-bottom:12px; overflow-x:auto; padding-bottom:3px}
  .tab{flex:1 0 auto; border:2px solid var(--verde); background:#fff; color:var(--verde-oscuro);
       border-radius:10px; padding:9px 12px; font-size:13.5px; font-weight:700; cursor:pointer; white-space:nowrap}
  .tab[aria-pressed=true]{background:var(--verde); color:#fff}
  .subtabs{display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px}
  .st{border:1px solid var(--borde); background:#fff; border-radius:9px; padding:6px 12px;
      font-size:12.5px; font-weight:600; cursor:pointer; color:var(--verde-oscuro)}
  .st[aria-pressed=true]{background:var(--verde); border-color:var(--verde); color:#fff}
  .dias{display:flex; gap:5px; overflow-x:auto; padding-bottom:5px; margin-bottom:12px}
  .fechas{display:flex; gap:6px; align-items:center; margin-bottom:12px; flex-wrap:wrap}
  .fecha-inp{border:1px solid var(--borde); border-radius:9px; padding:6px 10px;
             font-family:inherit; font-size:13px; background:#fff; color:var(--tinta)}
  .mes{display:grid; grid-template-columns:repeat(7,1fr); gap:4px;
       background:#fff; border:1px solid var(--borde); border-radius:12px; padding:10px}
  .mes-cab{text-align:center; font-size:11.5px; font-weight:700; color:var(--gris); padding:4px 0}
  .mes-dia{text-align:center; padding:9px 0; border-radius:8px; font-size:13px;
           cursor:pointer; color:var(--tinta)}
  .mes-dia:hover{background:var(--verde-suave)}
  .mes-dia.hoy{box-shadow:0 0 0 2px var(--verde-claro) inset}
  .mes-dia.sel{background:var(--verde); color:#fff; font-weight:700}
  .arrastre-de{display:block; font-size:10.5px; color:var(--ambar); margin-top:3px; font-weight:600}
  .bloque-arrastre{color:var(--ambar); border-bottom-color:var(--ambar)}
  .bloque-arrastre small{color:var(--ambar)}
  .venia{display:block; font-size:10.5px; color:var(--azul); margin-top:3px; font-weight:600}
  .bloque-pasadas{color:var(--azul); border-bottom-color:var(--azul)}
  .bloque-pasadas small{color:var(--azul)}
  .pasarlo{padding:0 14px 10px 45px}
  .btn-pasar{border:1px solid var(--ambar); background:#fff; color:var(--ambar);
             border-radius:8px; padding:5px 11px; font-size:12px; font-weight:600; cursor:pointer}
  .menu-pasar{display:flex; flex-direction:column; gap:5px; padding:0 14px 12px 45px}
  .op-pasar{border:1px solid var(--borde); background:#fff; color:var(--tinta);
            border-radius:8px; padding:8px 12px; font-size:12.5px; text-align:left; cursor:pointer}
  .op-pasar:hover{background:var(--verde-suave)}
  .otro-dia{display:flex; align-items:center; gap:7px; font-size:12px; color:var(--gris);
            margin-top:3px}
  .otro-dia input{border:1px solid var(--borde); border-radius:7px; padding:5px 8px;
                  font-family:inherit; font-size:12px}
  /* ---- el calendario ---- */
  .cal-cab{display:flex; align-items:center; gap:8px; margin-bottom:10px}
  .cal-mes{flex:1 1 auto; text-align:center; font-size:15px; font-weight:700;
           color:var(--verde-oscuro); text-transform:capitalize}
  .mes-dia{position:relative}
  .punto-nota{position:absolute; bottom:3px; left:50%; transform:translateX(-50%);
              width:5px; height:5px; border-radius:50%; background:var(--azul)}
  .mes-dia.sel .punto-nota{background:#fff}
  .nota-x{border:none; background:transparent; color:var(--gris); font-size:13px;
          cursor:pointer; padding:0 2px}
  .nota-x:hover{color:var(--rojo)}
  /* ---- las notas del calendario ---- */
  .notas-barra{display:flex; align-items:center; gap:10px; flex-wrap:wrap;
               margin:8px 0 10px}
  .notas-lista{display:flex; flex-direction:column; gap:6px}
  .nota-fila{display:flex; align-items:flex-start; gap:10px; background:#fff;
             border:1px solid var(--borde); border-radius:12px; padding:10px 12px}
  .nota-fila.hecha{background:#F7FAF8}
  .nota-caja{flex:0 0 auto; width:38px; height:38px; border-radius:10px;
             border:2px solid var(--borde); background:#fff; color:transparent;
             font-size:18px; font-weight:800; line-height:1; cursor:pointer;
             display:flex; align-items:center; justify-content:center; padding:0}
  .nota-fila.hecha .nota-caja{background:var(--verde); border-color:var(--verde);
                              color:#fff}
  .nota-cuerpo{flex:1 1 auto; min-width:0}
  .nota-texto{display:block; font-size:14.5px; line-height:1.35; overflow-wrap:anywhere}
  .nota-fila.hecha .nota-texto{text-decoration:line-through; color:var(--gris)}
  /* en el histórico: volver a pendientes */
  /* el menú: la fila del día y la agenda abajo a la derecha (D-324) */
  .menu-grupo.menu-fila{display:flex;gap:8px}
  .menu-grupo.menu-fila .menu-btn{flex:1 1 0}
  .menu-grupo.menu-fila.menu-extremos{justify-content:space-between}
  .menu-grupo.menu-fila.menu-extremos .menu-btn{flex:0 0 auto; min-width:46%}
  .menu-grupo.menu-der{display:flex;justify-content:flex-end}
  .menu-grupo.menu-der .menu-btn{flex:0 0 auto;min-width:150px}
  /* el calendario laboral: casillas de color por turno */
  .lab-cab{display:grid;grid-template-columns:34px repeat(7,1fr);gap:4px;
           font-size:10.5px;font-weight:800;color:var(--gris);margin:8px 0 4px}
  .lab-cab span{text-align:center}
  .lab-cal{display:flex;flex-direction:column;gap:5px}
  .lab-sem{display:grid;grid-template-columns:34px 1fr;gap:5px;align-items:stretch}
  .lab-num{display:flex;align-items:center;justify-content:center;font-size:10px;
           font-weight:800;color:#1F4A2E;background:#EAF7EE;border-radius:8px}
  .lab-dias{display:grid;grid-template-columns:repeat(7,1fr);gap:4px}
  .lab-dia{border:1px solid var(--borde);border-radius:9px;padding:4px 2px;
           min-height:46px;display:flex;flex-direction:column;align-items:center;gap:2px;
           background:#F7F5F0;color:var(--tinta)}
  .lab-dia b{font-size:12px;line-height:1}
  .lab-dia span{font-size:8.5px;line-height:1.1;text-align:center;font-weight:700}
  .lab-dia.fuera{opacity:.3}
  .lab-dia.es-hoy{outline:2px solid #1E9A45;outline-offset:1px}
  .tipo-manana{background:#86D9A6;border-color:#3FAE72;color:#0B3A21}
  .tipo-tarde{background:#86C5EE;border-color:#3E93CB;color:#062E45}
  .tipo-finde{background:#FFCB6B;border-color:#D39A2E;color:#4A2C00}
  .tipo-libre{background:#F5F3EC;border-color:#E7E4DA;color:#A2AAA4}
  .tipo-vac{background:#F7BBD3;border-color:#DE7FA8;color:#6D1236}
  /* la leyenda: las tres en una fila, justificadas, justo debajo del calendario */
  .lab-leyenda{display:flex;flex-direction:row;justify-content:space-between;
               align-items:center;gap:8px;margin-top:10px}
  .lab-leyenda .lab-chip{flex:0 1 auto}
  .lab-chip{display:inline-flex;align-items:center;gap:6px;font-size:11.5px;
            padding:6px 9px;border-radius:9px;border:1px solid var(--borde);background:#fff}
  .lab-punto{width:11px;height:11px;border-radius:3px;display:inline-block;
             border:1px solid rgba(0,0,0,.08)}
  .lab-punto.tipo-manana{background:#2E9E5B}
  .lab-punto.tipo-tarde{background:#2B6C8F}
  .lab-punto.tipo-finde{background:#C98A16}
  .lab-punto.tipo-libre{background:#DCD9D0}
  .lab-punto.tipo-festivo{background:#C98A16}
  /* los festivos del mes, debajo de la leyenda */
  .lab-festivos{display:flex;flex-direction:column;gap:2px;margin-top:12px;
                font-size:12.5px;color:#5A645E;line-height:1.45}
  .lab-festivos b{color:#1F4A2E}
  .lab-punto.tipo-vac{background:#DE7FA8}
  .nota-deshacer{flex:0 0 auto; font-size:11.5px; padding:7px 10px; border-radius:8px;
                 white-space:nowrap; align-self:center}
  .nota-fecha{flex:0 0 auto; font-size:12.5px; font-weight:800; color:#1F4A2E;
              min-width:62px; padding-top:9px; letter-spacing:.02em}
  .nota-meta{display:block; font-size:11px; color:var(--gris); margin-top:2px}
  .nota-origen{flex:0 0 auto; font-size:10.5px; color:var(--gris); font-weight:600;
               white-space:nowrap; margin-top:4px}
  .nota-form{background:#fff; border:1px solid var(--borde); border-radius:12px;
             padding:12px; display:flex; flex-direction:column; gap:9px;
             margin-bottom:10px}
  .nota-form input[type=text]{border:1px solid var(--borde); border-radius:9px;
             padding:11px 12px; font-family:inherit; font-size:14.5px}
  .nota-form .fila{display:flex; align-items:center; gap:14px; flex-wrap:wrap}
  .nota-form select{border:1px solid var(--borde); border-radius:9px; padding:10px;
             font-family:inherit; font-size:13.5px; background:#fff}
  .nota-op{display:flex; align-items:center; gap:7px; font-size:13.5px; cursor:pointer}
  .nota-op input{width:20px; height:20px}
  .aviso-falta{color:var(--rojo); font-weight:700}
  .nueva-nota{display:flex; gap:6px; align-items:center; background:#fff;
              border:1px solid var(--borde); border-radius:12px; padding:10px;
              margin-top:12px; flex-wrap:wrap}
  .nueva-nota input[type=text]{flex:1 1 200px; border:1px solid var(--borde);
              border-radius:8px; padding:9px 11px; font-family:inherit; font-size:13.5px}
  .nueva-nota select{border:1px solid var(--borde); border-radius:8px; padding:9px 8px;
              font-family:inherit; font-size:13px; background:#fff}
  /* los productos de un encargo: uno o varios, cada uno en su línea */
  .enc-lineas{display:flex; flex-direction:column; gap:6px; flex:1 1 100%}
  .enc-linea{display:flex; align-items:center; gap:6px; flex-wrap:wrap}
  .enc-linea select{flex:1 1 auto; min-width:0}
  .enc-linea input[type=number]{flex:0 0 92px; border:1px solid var(--borde);
              border-radius:8px; padding:9px 8px; font-family:inherit; font-size:13px}
  .enc-nota-linea{flex:1 1 100%; border:1px solid var(--borde); border-radius:8px;
              padding:7px 9px; font-family:inherit; font-size:12.5px; color:var(--tinta)}
  .enc-nota{font-size:13px; color:#7A4B00; font-weight:600; margin:2px 0 0}
  .btn-add{border:none; border-radius:9px; padding:10px 16px; font-size:13.5px;
           font-weight:700; color:#fff; cursor:pointer;
           background:linear-gradient(135deg,var(--verde),var(--verde-oscuro))}
  /* ---- gerencia ---- */
  .ger-cab{display:flex; justify-content:space-between; align-items:baseline;
           background:#fff; border:1px solid var(--borde); border-radius:12px;
           padding:11px 15px; margin-bottom:12px; font-size:13.5px}
  .ger-cab b{font-size:14.5px; color:var(--verde-oscuro)}
  .ger-cab span{color:var(--gris); font-size:12px}
  /* ---- copias de seguridad ---- */
  .copia-acceso{display:flex; align-items:center; justify-content:space-between;
                gap:10px; flex-wrap:wrap; background:#fff; border:1px solid var(--borde);
                border-radius:12px; padding:11px 14px; margin:0 0 12px}
  .copia-acceso b{display:block; font-size:13.5px; color:var(--verde-oscuro)}
  .copia-acceso small{display:block; font-size:11.5px; color:var(--gris)}
  .copia-fila{display:flex; align-items:center; justify-content:space-between;
              gap:10px; padding:11px 14px; border-top:1px solid #F2F7F3; flex-wrap:wrap}
  .copia-fila:first-child{border-top:none}
  .copia-datos b{display:block; font-size:13.5px}
  .copia-datos span{display:block; font-size:11.5px; color:var(--gris)}
  .copia-btn{border:1px solid var(--verde); background:#fff; color:var(--verde-oscuro);
             border-radius:8px; padding:7px 12px; font-size:12px; font-weight:700;
             text-decoration:none; white-space:nowrap}
  .copia-btn:hover{background:var(--verde-suave)}
  .copia-vacia{padding:12px 14px; font-size:12.5px; color:var(--gris); font-style:italic}
  .bloque-apagado{color:var(--gris); border-bottom-color:var(--borde)}
  .bloque-apagado small{color:var(--gris); font-style:italic}
  .ventana{display:flex; gap:10px; align-items:baseline; flex-wrap:wrap;
           padding:11px 14px; border-top:1px solid #F2F7F3}
  .ventana:first-child{border-top:none}
  .v-nombre{flex:1 1 160px; font-size:13.5px; font-weight:600}
  .v-plazo{font-size:11.5px; color:var(--gris); white-space:nowrap}
  .v-estado{font-size:11px; font-weight:700; border-radius:6px; padding:2px 8px;
            background:#EFEFEF; color:var(--gris); white-space:nowrap}
  .ventana.abierta .v-estado{background:#FFF8E6; color:#8A4B00}
  .ventana.abierta .v-nombre{color:var(--verde-oscuro)}
  /* ---- encargos ---- */
  .aviso-extra{background:#F3EBF7; border:1px solid #D9C2E6; border-left:4px solid #7B2D8E;
               border-radius:11px; padding:11px 15px; margin-bottom:12px; font-size:13px}
  .aviso-extra b{display:block; color:#7B2D8E; font-size:13.5px}
  .aviso-extra span{color:var(--gris); font-size:12px}
  .extra-de{display:block; font-size:10.5px; color:#7B2D8E; margin-top:3px; font-weight:600}
  .bloque-encargo{color:#7B2D8E; border-bottom-color:#7B2D8E}
  .bloque-encargo small{color:#7B2D8E}
  .btn-borrar{border:1px solid var(--rojo); background:#fff; color:var(--rojo);
              border-radius:8px; padding:5px 11px; font-size:12px; font-weight:600;
              cursor:pointer}
  #fallo{display:none; position:sticky; top:0; z-index:98; background:#B3261E;
         color:#fff; font-size:12.5px; padding:10px 16px; line-height:1.45}
  #fallo b{display:block}
  #pie{max-width:760px; margin:0 auto; padding:0 16px 40px; font-size:11px;
       color:var(--gris); text-align:center}
  #logo-login{cursor:pointer}
  #caja-clave{margin-top:16px}
  /* Al entrar como Jefa, un solo botón: el de la clave, en rojo.
     El botón normal de trabajadora queda oculto mientras la caja está abierta. */
  #caja-clave:not([hidden]) ~ #btn-entrar{display:none}
  #caja-clave #btn-clave{background:#C62828}
  #caja-clave input{width:100%; border:1px solid var(--borde); border-radius:10px;
                    padding:12px 14px; font-family:inherit; font-size:15px;
                    margin-bottom:10px}
  .turno-fila{display:flex; gap:10px; align-items:baseline; padding:11px 14px;
              border-top:1px solid #F2F7F3; flex-wrap:wrap}
  .turno-fila:first-child{border-top:none}
  .turno-fila.libre{color:var(--gris)}
  .turno-fila.es-hoy{background:var(--verde-suave)}
  .t-nombre{flex:0 0 130px; font-weight:600; font-size:13.5px}
  .t-turno{flex:1 1 auto; font-size:12.5px; color:var(--gris)}
  .tag.apagado{background:#EFEFEF; color:var(--gris)}
  .tag.ausente{background:#FDE7C8; color:#8A4B00}
  .item.es-urgente .cab-item{border-left:3px solid var(--rojo); padding-left:9px}
  .tag.urgente{background:#FDE8E6; color:var(--rojo); font-weight:700}
  /* ENCARGOS: lo que tiene que llamar la atención */
  .encargo-gordo{background:#FFF4E0; border:2px solid var(--ambar); border-radius:12px;
                 padding:14px 16px; margin-bottom:12px}
  .encargo-gordo.enc-rojo{background:#FDE8E6; border-color:var(--rojo)}
  .encargo-gordo.enc-verde{background:#EAF7EE; border-color:var(--verde-oscuro)}
  .enc-cab{font-size:11px; font-weight:800; letter-spacing:.06em; color:#8A4B00;
           text-transform:uppercase; margin-bottom:6px}
  .enc-rojo .enc-cab{color:var(--rojo)}
  .enc-verde .enc-cab{color:var(--verde-oscuro)}
  .enc-que{font-size:16px; font-weight:700; color:var(--tinta); line-height:1.3}
  .enc-cuando{font-size:11.5px; color:var(--gris); margin-top:4px}
  .enc-btn{margin-top:10px}
  /* Los pendientes de hoy, agrupados por tipo */
  .enc-tipos{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:7px;margin:8px 0 0}
  .enc-tipo{min-height:42px;border:0;border-radius:10px;color:#fff;font-family:inherit;
            font-size:10.5px;font-weight:800;cursor:pointer;display:flex;align-items:center;
            justify-content:center;gap:4px;padding:5px 4px;line-height:1.1}
  .enc-tipo b{font-weight:800;white-space:nowrap}
  .enc-tipo.rojo{background:#C62828;box-shadow:0 3px 8px rgba(198,40,40,.22)}
  .enc-tipo.verde{background:#1E7A3C;box-shadow:0 3px 8px rgba(30,122,60,.20)}
  .enc-tipo.activo{outline:2px solid #1f2a24;outline-offset:-3px}
  .enc-tipo .marca{min-width:20px;height:20px;padding:0 4px;border-radius:999px;background:#fff;
                   display:inline-flex;align-items:center;justify-content:center;font-size:10px;
                   font-weight:800;line-height:1}
  .enc-tipo.rojo .marca{color:#C62828}
  .enc-tipo.verde .marca{color:#1E7A3C}
  .enc-tipo-hint{background:#F7FAF7;border:1px dashed #C9DCCE;border-radius:10px;
                 padding:11px 12px;margin-top:11px;color:#607166;font-size:12.5px;text-align:center}
  .enc-tipo-vacio{background:#EAF7EE;border:1px solid #C9E4C1;border-radius:10px;
                  padding:13px;margin-top:11px;color:#1F4A2E;font-size:13px;text-align:center}
  .enc-lista-tipo{display:flex;flex-direction:column;gap:11px;margin-top:11px}
  /* Ajustes de cada proveedor dentro de Registro de panes (solo Jefa) */
  .prov-ajustes{background:#fff;border:1.5px solid #DCE8DC;border-radius:14px;margin:8px 0 12px;overflow:hidden}
  .prov-ajustes>summary{cursor:pointer;list-style:none;display:flex;align-items:center;
                       justify-content:space-between;gap:8px;padding:11px 13px;
                       font-size:13.5px;font-weight:800;color:#1F4A2E}
  .prov-ajustes>summary::-webkit-details-marker{display:none}
  .prov-ajustes>summary::before{content:"▸";color:#1E6B3A;font-size:11px;margin-right:6px}
  .prov-ajustes[open]>summary::before{content:"▾"}
  .prov-ajustes>summary span:first-child{flex:1;text-align:left}
  .prov-ajustes>summary small{font-size:11.5px;font-weight:600;color:#7A877D}
  .prov-ajustes-body{padding:0 13px 13px}
  .prov-ajustes-body label{display:block;font-size:11.5px;font-weight:800;
                           color:#4E6054;margin:9px 0 4px}
  .prov-ajustes-body input{width:100%;border:1.5px solid #D6E4D6;border-radius:9px;
                           padding:9px 10px;font-family:inherit;font-size:14px;
                           color:#1f2a24;background:#FBFDFB}
  .prov-ajustes-body input:focus{outline:none;border-color:#2EC258;box-shadow:0 0 0 3px rgba(46,194,88,.12)}
  .prov-ajustes-body .guardar{margin-top:11px;width:100%;border:0;border-radius:9px;
                              background:#1E9A45;color:#fff;font-family:inherit;
                              font-weight:800;font-size:13px;padding:10px;cursor:pointer}
  /* pedidos ya hechos: plegados y compactos, para no llenar la cabecera */
  .enc-hechos{background:#F4F9F5;border:1px solid #D6E8DC;border-radius:12px;
              padding:8px 12px;margin:8px 0}
  .enc-hechos>summary{cursor:pointer;list-style:none;font-size:15px;font-weight:800;
                      color:#1F4A2E;display:flex;align-items:baseline;gap:6px}
  .enc-hechos>summary::-webkit-details-marker{display:none}
  .enc-hechos>summary::before{content:"▸";color:#1E6B3A;font-size:12px}
  .enc-hechos[open]>summary::before{content:"▾"}
  .enc-hechos>summary small{font-weight:600;color:#6B7A70;font-size:12px}
  .enc-hecho-linea{display:flex;gap:7px;align-items:flex-start;padding:7px 0;
                   border-top:1px solid #E4F0E7;font-size:14px;line-height:1.45}
  .enc-hecho-fecha{flex:0 0 auto;font-weight:800;color:#1E6B3A}
  .enc-hecho-texto{flex:1 1 auto;min-width:0}
  .enc-hecho-est{flex:0 0 auto;font-size:11px;font-weight:800;color:#1F4A2E;
                 text-transform:uppercase;white-space:nowrap}
  .enc-hechos-grupos{padding:0 0 4px}
  .enc-hecho-tipo{border-top:1px solid #E4F0E7}
  .enc-hecho-tipo>summary{cursor:pointer;list-style:none;display:flex;align-items:center;
                          justify-content:space-between;padding:8px 0;font-size:13px;
                          font-weight:800;color:#1F4A2E}
  .enc-hecho-tipo>summary::-webkit-details-marker{display:none}
  .enc-hecho-tipo>summary::before{content:"▸";font-size:10px;color:#1E6B3A;margin-right:6px}
  .enc-hecho-tipo[open]>summary::before{content:"▾"}
  .enc-hecho-tipo>summary b{flex:1}
  .enc-hecho-cuenta{min-width:26px;height:21px;padding:0 6px;border-radius:999px;background:#EAF7EE;
                    color:#1F4A2E;display:inline-flex;align-items:center;justify-content:center;
                    font-size:11px;font-weight:800}
  .enc-hecho-tipo.sin>summary{color:#7A877D}
  .enc-hecho-tipo.sin .enc-hecho-cuenta{background:#F1F4F1;color:#7A877D}
  .enc-hecho-vacio{font-size:12px;color:#7A877D;padding:2px 0 8px}
  /* la lista de encargos del calendario: proveedor, productos y estado */
  .enc-lista-cal{display:flex; flex-direction:column; gap:9px}
  .enc-cal{background:#fff; border:1px solid var(--borde); border-radius:12px;
           padding:11px 13px}
  .enc-cal-cab{display:flex; align-items:baseline; justify-content:space-between; gap:10px}
  .enc-cal-prov{font-weight:800; font-size:15px; color:var(--verde-oscuro)}
  .enc-cal-estado{font-size:11.5px; font-weight:800; padding:3px 9px; border-radius:999px;
                  white-space:nowrap}
  .enc-cal-estado.pen{background:#FDE8E6; color:#B03030}
  .enc-cal-estado.ped{background:#FFF4E0; color:#8A4B00}
  .enc-cal-estado.rec{background:#EFFAF2; color:#1E9A45}
  .enc-cal-estado.ok{background:#E8F2FA; color:#14506F}
  .enc-cal-prods{font-size:14px; margin-top:4px; line-height:1.35}
  .enc-cal-fecha{color:var(--gris); font-size:12px}
  .enc-cal-nota{font-size:12.5px; color:#7A4B00; margin-top:3px; font-weight:600}
  .enc-cal-botones{display:flex; gap:6px; flex-wrap:wrap; margin-top:9px}
  .bloque-arreglar{color:#8A4B00; border-bottom-color:var(--ambar)}
  /* las tareas extra del aviso: se marcan y se pasan */
  .extra-linea{display:flex; align-items:center; gap:9px; margin-top:9px;
               cursor:pointer; font-size:13.5px; color:var(--tinta);
               font-weight:600; line-height:1.3}
  .extra-linea .caja{flex:0 0 auto; width:18px; height:18px; border-radius:6px;
                     border:2px solid rgba(139,92,246,.55); background:#fff}
  .extra-linea.activa .caja{background:rgba(139,92,246,.55)}
  /* la que ya está hecha: tachada, con la casilla llena y sin poder tocarse */
  .extra-linea.hecha{cursor:default; opacity:.62}
  .extra-linea.hecha .caja{background:rgba(139,92,246,.55);
                           border-color:rgba(139,92,246,.55)}
  .extra-linea.hecha .extra-txt{text-decoration:line-through}
  .extra-txt{flex:1 1 auto}
  .btn-llamar{display:inline-flex; flex-direction:column; align-items:center;
              justify-content:center; min-width:54px; padding:5px 10px; border-radius:11px;
              background:var(--verde-oscuro); color:#fff; font-size:19px;
              line-height:1.05; text-decoration:none}
  .btn-llamar small{font-size:9.5px; font-weight:800; letter-spacing:.03em; margin-top:1px}
  #toast{position:fixed; top:10px; left:50%; transform:translateX(-50%); z-index:99;
         background:var(--verde-oscuro); color:#fff; padding:11px 18px; border-radius:12px;
         font-size:13px; font-weight:700; box-shadow:0 6px 20px rgba(0,0,0,.22); display:none;
         max-width:92vw; text-align:center}
  #toast.malo{background:var(--rojo)}
  .menu-dibujo{font-size:22px; line-height:1; margin-bottom:5px}
  .casc-panel{border:1.5px solid var(--ambar); background:#FFFBF2; border-radius:12px;
              padding:10px 12px; margin:10px 0}
  .casc-linea{display:flex; align-items:center; gap:6px; flex-wrap:wrap;
              margin:2px 0 0 27px; font-size:11.5px; color:var(--gris)}
  .casc-icono{color:var(--ambar); font-weight:800}
  .casc-linea .btn-add-2,.casc-linea .btn-borrar{font-size:10.5px; padding:2px 8px}
  .pista.tarde{color:var(--rojo); font-weight:700}
  .guardado{font-size:11px; color:var(--verde-oscuro); font-weight:700; margin-left:8px}
  /* EL MENÚ DEL GRUPO */
  /* los bloques que se abren y se cierran */
  h2.bloque.plega{display:flex; align-items:center; gap:8px; cursor:pointer;
                  user-select:none; pointer-events:auto}
  h2.bloque.plega .flecha{font-size:12px; color:var(--gris); width:12px; flex:0 0 12px}
  h2.bloque.plega .bloque-tit{flex:1 1 auto}
  h2.bloque.plega small{flex:0 0 auto; margin-left:auto}
  h2.bloque.plega.hecho .bloque-tit{color:var(--verde-oscuro)}
  .bloque-ok{color:var(--verde-oscuro) !important; font-weight:800}
  .menu-grupo{display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; margin:14px 0}
  .menu-btn{position:relative; display:flex; flex-direction:column; align-items:center;
            justify-content:center; min-height:82px; padding:12px 8px; border-radius:14px;
            border:1.5px solid var(--borde); background:#fff; cursor:pointer;
            font-family:inherit; color:var(--tinta)}
  .menu-btn b{font-size:13.5px; font-weight:700; line-height:1.25; text-align:center}
  .menu-btn:active{background:#F4F1EA}
  .menu-btn.activo{background:var(--verde-oscuro); border-color:var(--verde-oscuro)}
  .menu-btn.activo b{color:#fff}
  .cal-menu{margin:10px 0 4px}
  /* el resumen mensual del pan de la tahona (D-352) */
  /* las ventanas del mes, con su tick (D-359) */
  .ventana .ventana-btn{margin-left:auto; padding:5px 10px; font-size:12px}
  .ventana .ventana-des{margin-left:auto; padding:4px 8px; font-size:11.5px}
  .ventana .ventana-fecha{width:132px; font-size:12px; padding:4px 6px}
  .ventana .ventana-hasta{font-size:11px}
  .ventana.hecha{background:#EAF7EE; border-color:#BFE3CB}
  .ventana.hecha .v-nombre{color:#14532D; font-weight:800}
  /* el botón y el resumen de «Para hoy» (D-361) */
  .btn-para-hoy{width:100%; padding:12px; border-radius:12px; border:none; cursor:pointer;
                background:#C62828; color:#fff; font-family:inherit; font-size:14.5px;
                font-weight:800; box-shadow:0 4px 12px rgba(198,40,40,.25)}
  /* los bloques de la apertura, en botones (D-372) */
  /* los botones de la apertura: una fila por bloque, con el número a la izquierda (D-375) */
  /* la fila que se puede pinchar y el recuento a la vista (D-388) */
  .viene-fila.toca{display:flex; width:100%; text-align:left; border:none; cursor:pointer;
                   font-family:inherit; background:#fff; border-radius:12px; padding:10px 12px}
  .viene-ojo{display:block; color:#1E6B3A; font-weight:700; font-size:11px; margin-top:2px}
  .rec-ver{background:#fff; border-radius:12px; padding:12px}
  .rec-ver-cifras{display:flex; flex-wrap:wrap; gap:10px 18px; margin-bottom:8px}
  .rec-ver-cifra{display:flex; flex-direction:column; align-items:flex-start}
  .rec-ver-cifra b{font-size:20px; color:#1F2A24}
  .rec-ver-cifra small{font-size:11px; color:#7A837D}
  /* --------------------------------------------------- el menú nuevo (D-393) */
  .mn-fila{display:grid; grid-template-columns:repeat(3, 1fr); gap:10px; margin:8px 0}
  /* tareas extra y notas: una columna, dos tarjetas, la altura de antes entre las dos */
  .mn-col2{display:flex; flex-direction:column; gap:10px}
  .mn-col2 .mn-card{flex:1 1 0; min-height:36px; padding:8px 8px; gap:6px;
                    flex-direction:row; align-items:center; justify-content:center}
  .mn-col2 .mn-card b{font-size:12px; white-space:nowrap}
  .mn-col2 .mn-dib{font-size:17px}
  .mn-novedad-ico{height:22px; width:auto; display:block; flex:0 0 auto}
  /* hueco reservado para el próximo botón de la columna de extras/notas */
  .mn-hueco{background:transparent; border:1.5px dashed #D9D2C2; box-shadow:none;
            cursor:default; pointer-events:none}
  .mn-col2 .mn-hueco{flex:1 1 0; min-height:36px}
  .mn-card{position:relative; display:flex; flex-direction:column; align-items:center;
           justify-content:center; gap:6px; padding:12px 8px; min-height:92px;
           border-radius:14px; border:1.5px solid var(--borde); background:#fff;
           cursor:pointer; font-family:inherit; color:var(--tinta); font-size:13px}
  .mn-card b{font-size:13px; line-height:1.2; text-align:center}
  .mn-dib{font-size:22px; line-height:1}
  .mn-num{position:absolute; top:6px; right:8px; background:#6B21A8; color:#fff;
          border-radius:999px; min-width:20px; height:20px; font-size:11px;
          display:flex; align-items:center; justify-content:center; font-weight:800}
  .mn-fecha{display:flex; flex-direction:column; align-items:center; line-height:1;
            border:2px solid #C62828; border-radius:8px; padding:2px 8px 3px; min-width:42px}
  .mn-mes{background:#C62828; color:#fff; font-size:9px; font-weight:800; letter-spacing:.06em;
          width:calc(100% + 16px); margin:-2px -8px 2px; border-radius:5px 5px 0 0; text-align:center}
  .mn-fecha b{font-size:19px; color:#C62828}
  .mn-hoy{background:#1E7A3C; color:#fff; font-size:8.5px; font-weight:800;
          padding:1px 6px; border-radius:999px; letter-spacing:.04em}
  .mn-agenda{gap:4px}
  .mn-rejilla{display:grid; grid-template-columns:minmax(0,2.4fr) minmax(0,1fr); gap:8px; margin:10px 0;
              width:calc(66.6667% - 3.3333px)}
  .mn-rutinas{display:flex; align-items:center; justify-content:center;
              background:#FBF3DC; border:1.5px solid #F0DCA8; border-radius:16px;
              padding:14px 10px; min-height:150px; cursor:pointer; font-family:inherit;
              color:#8A5A00}
  .mn-rutinas-tit{font-size:19px; font-weight:800; line-height:1.15; text-align:center}
  .mn-col{display:flex; flex-direction:column; gap:6px}
  .mn-bloque{display:flex; flex-direction:column; align-items:center; justify-content:center;
             gap:1px; flex:1; min-height:42px; padding:7px 10px; border-radius:12px;
             border:1.5px solid #F0B860; background:#FBE3BC; color:#8A5A00;
             font-family:inherit; font-size:12.5px; font-weight:700; cursor:pointer; text-align:center}
  .mn-bloque.ahora{background:#F57C00; border-color:#F57C00; color:#fff}
  .mn-bloque small{font-size:10px; font-weight:600; opacity:.9}
  .mn-bloque-top{display:flex; align-items:baseline; justify-content:center; gap:6px; width:100%}
  .mn-bloque-num{font-size:12.5px; font-weight:400; opacity:1; white-space:nowrap; line-height:1}
  .mn-cump{display:flex; flex-direction:column; align-items:stretch; gap:2px;
           background:#fff; border:1.5px solid var(--borde); border-radius:14px;
           padding:8px 9px; cursor:pointer; font-family:inherit; color:var(--tinta);
           min-height:150px}
  .mn-cump-cab{font-size:8.5px; font-weight:800; letter-spacing:.05em; color:#7A837D}
  .mn-cump-pct{font-size:26px; font-weight:800; color:#1E7A3C; line-height:1}
  .mn-cump-sub{font-size:9.5px; color:#8A938F}
  .mn-barras{display:flex; align-items:flex-end; gap:4px; height:26px; margin-top:auto}
  .mn-barras i{flex:1; background:#CBE7D3; border-radius:2px}
  .mn-barras i.hoy{background:#1E7A3C}
  .mn-cump-mas{font-size:9.5px; color:#2E7D4F; font-weight:700; text-align:right; margin-top:3px}
  /* la tarjeta grande de cumplimiento (sustituye a Rutinas del día) */
  .mn-cumple{display:flex; flex-direction:column; align-items:stretch; gap:2px;
             background:#FCFAFF; border:1.5px solid #E8DFF2; border-radius:16px;
             padding:11px 13px; min-height:150px; cursor:pointer; font-family:inherit;
             color:var(--tinta); text-align:left}
  .mn-rejilla.rol-coordinacion .mn-cumple{background:#FCFAFF; border-color:#E5D7F7}
  .mn-cumple-titulo{font-size:clamp(8.5px,2.4vw,17px); font-weight:700; color:#111827;
                    line-height:1.12; margin:0 0 1px; letter-spacing:-0.1px; text-align:center}
  .mn-cumple-cab{font-size:9px; font-weight:800; letter-spacing:.06em; color:#7A837D}
  .mn-cumple-sub{font-size:9.5px; color:#8A938F}
  .mn-cumple-pcts{display:flex; align-items:flex-start; justify-content:center; gap:16px; margin:1px 0 2px}
  .mn-cumple-pct{display:flex; flex-direction:column; align-items:center; text-align:center; line-height:1; gap:1px}
  .mn-cumple-pct b{font-size:26px; font-weight:400}
  .mn-cumple-pct em{font-style:normal; font-size:10px; font-weight:700; opacity:.9}
  .mn-cumple-pct.t b,.mn-cumple-pct.t em{color:#F57C00}
  .mn-cumple-pct.c b,.mn-cumple-pct.c em{color:#7E22CE}
  .mn-cumple-pct.a b,.mn-cumple-pct.a em{color:#0F8B8D}
  .mn-cumple-barras{display:flex; align-items:flex-end; gap:5px; height:44px; margin-top:2px}
  .mn-cumple-dia{flex:1; display:flex; align-items:flex-end; justify-content:center; gap:2px; height:100%}
  .mn-cumple-dia i{flex:1; max-width:8px; min-height:3px; border-radius:2px; display:block}
  .mn-cumple-dia i.t{background:#FFCC80}
  .mn-cumple-dia i.c{background:#D9C4F7}
  .mn-cumple-dia i.a{background:#7DD3CE}
  .mn-cumple-dia i.t.hoy{background:#F57C00}
  .mn-cumple-dia i.c.hoy{background:#7E22CE}
  .mn-cumple-dia i.a.hoy{background:#0F8B8D}
  .mn-cumple-leyenda{display:flex; align-items:center; gap:4px; font-size:8.5px; color:#7A837D; margin-top:2px}
  .mn-cumple-leyenda i{width:7px; height:7px; border-radius:2px; display:inline-block}
  .mn-cumple-leyenda i.t{background:#F57C00}
  .mn-cumple-leyenda i.c{background:#7E22CE}
  .mn-cumple-leyenda i.a{background:#0F8B8D}
  .mn-cumple-mas{font-size:9.5px; color:#2E7D4F; font-weight:700; text-align:right; margin-top:2px}
  .mn-cumple-pie{display:flex; align-items:center; justify-content:space-between; gap:8px; margin-top:2px}
  .mn-cumple-pie .mn-cumple-mas{margin-top:0}
  .mn-cumple-pie > span:first-child{font-size:9.5px; color:#8A938F}
  .mn-cumple-dias{display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:10px; margin:8px 0 4px; overflow-x:auto}
  .mn-cumple-dcol{display:flex; flex-direction:column; align-items:center; gap:2px; min-width:62px}
  .mn-cumple-bars-d{display:flex; align-items:flex-end; justify-content:center; gap:4px; height:76px; width:100%}
  .mn-cumple-bars-d .bar{width:14px; display:block; border-radius:3px 3px 0 0; min-height:4px}
  .mn-cumple-bars-d .bar.t{background:#F57C00}
  .mn-cumple-bars-d .bar.c{background:#9333EA}
  .mn-cumple-bars-d .bar.a{background:#0F8B8D}
  .mn-cumple-dcol b{font-size:10.5px; color:#4B554F}
  .mn-cumple-dcol small{font-size:8.5px; color:#7A837D; white-space:nowrap}
  .mn-cumple-dcol em{font-style:normal; font-size:8.5px; color:#5E6E63; white-space:nowrap}
  .mn-cump-dias{display:flex; gap:14px; margin-bottom:6px}
  .mn-cump-dia{display:flex; flex-direction:column; align-items:center}
  .mn-cump-dia b{font-size:18px}
  .mn-cump-dia small{font-size:10.5px; color:#7A837D}
  .mn-cump-dia em{font-style:normal; font-size:10px; color:#1E9A45; font-weight:800; margin-top:1px}
  /* móvil: mismo esquema de columnas que en escritorio, pero todo más
     pequeño y proporcionado al ancho; no se apila la tarjeta de cumplimiento */
  @media (max-width:620px){
    /* D-424: la fila de arriba, en tres columnas como la captura: Agenda ·
       Registro de panes (+ Retirados/Caducados) · Tareas extra, Notas y Novedades */
    .mn-fila:not(.mn-abajo){grid-template-columns:1fr 1fr 1.02fr; gap:6px}
    .mn-rejilla{grid-template-columns:minmax(0,2.4fr) minmax(0,1fr); gap:6px;
                width:calc(73.6842% - 2.842px)}
    .mn-card{padding:8px 5px; min-height:78px; font-size:11px; gap:4px}
    .mn-card b{font-size:11px}
    .mn-dib{font-size:18px}
    .mn-col2{gap:6px}
    .mn-col2 .mn-card{padding:4px 4px; gap:2px; min-height:28px}
    .mn-col2 .mn-card b{font-size:9px}
    .mn-col2 .mn-dib{font-size:13px}
    .mn-novedad-ico{height:20px}
    .mn-col2 .mn-num{position:static; margin-left:2px; min-width:14px; height:14px; font-size:7px}
    .mn-col2 .mn-hueco{min-height:28px}
    .mn-cumple{padding:8px 9px; min-height:120px; border-radius:12px}
    .mn-cumple-cab{font-size:8px}
    .mn-cumple-sub{font-size:8.5px}
    .mn-cumple-titulo{line-height:1.1}
    .mn-cumple-pie > span:first-child{font-size:8.5px}
    .mn-cumple-pcts{gap:8px; flex-wrap:wrap}
    .mn-cumple-pct b{font-size:19px}
    .mn-cumple-pct em{font-size:8px}
    .mn-cumple-barras{height:32px; gap:3px}
    .mn-cumple-dia i{max-width:5px}
    .mn-cumple-leyenda{font-size:7.5px; gap:3px}
    .mn-cumple-mas{font-size:8.5px}
    .mn-bloque{padding:5px 5px; min-height:36px; font-size:9.5px; border-radius:10px}
    .mn-bloque-top{gap:1px; flex-direction:column; align-items:center}
    .mn-bloque-num{font-size:9.5px; font-weight:400; opacity:1; line-height:1}
    .mn-bloque small{font-size:8px}
    .mn-col{gap:4px}
  }
  /* el menú de coordinación va en morado (D-397) */
  .mn-rejilla.rol-coordinacion .mn-rutinas{background:#F3E8FF; border-color:#D8B4FE; color:#6B21A8}
  .mn-rejilla.rol-coordinacion .mn-rutinas-tit{color:#6B21A8}
  .mn-rejilla.rol-coordinacion .mn-bloque{background:#F3E8FF; border-color:#D8B4FE; color:#6B21A8}
  .mn-rejilla.rol-coordinacion .mn-bloque.ahora{background:#A855F7; border-color:#A855F7; color:#fff}
  /* Jefa: azul eléctrico claro, distinto del naranja de Tienda y el morado de Coordinación */
  .mn-rejilla.rol-jefa .mn-bloque{background:#E0F7FF; border-color:#7DD3FC; color:#0369A1}
  .mn-rejilla.rol-jefa .mn-bloque.ahora{background:#00BFFF; border-color:#00BFFF; color:#fff}
  .mn-rejilla.rol-asador .mn-cumple{background:#F2FBFB; border-color:#BFE7E4}
  .mn-rejilla.rol-asador .mn-cumple-pcts{gap:8px}
  .mn-rejilla.rol-asador .mn-bloque{background:#E0F7F5; border-color:#7DD3CE; color:#0B5F61}
  .mn-rejilla.rol-asador .mn-bloque.ahora{background:#0F8B8D; border-color:#0F8B8D; color:#fff}
  .mn-plegable{display:flex; align-items:center; gap:8px; width:100%; margin:10px 0 4px;
               padding:11px 13px; border-radius:12px; border:1.5px solid #F0DCA8;
               background:#FBF3DC; cursor:pointer; font-family:inherit;
               color:#8A5A00; font-size:13.5px; text-align:left}
  .mn-plegable small{margin-left:auto; font-size:11px; font-weight:400; color:#A07500}
  .mn-flecha{color:#A07500; font-size:13px}
  .mn-abajo{grid-template-columns:1fr}
    .ap-lista{display:flex; flex-direction:column; gap:9px; margin:8px 0 4px}
  .ap-fila{display:flex; align-items:center; gap:11px; text-align:left;
           padding:11px 12px; border-radius:13px; border:none; cursor:pointer;
           font-family:inherit; background:#F57C00; color:#fff;
           box-shadow:0 3px 8px rgba(245,124,0,.18)}
  .ap-fila.hecho{background:#1E7A3C; box-shadow:0 3px 8px rgba(30,122,60,.18)}
  .ap-num{flex:0 0 auto; display:inline-flex; align-items:center; justify-content:center;
          width:34px; height:34px; border-radius:9px; background:#fff;
          color:#F57C00; font-size:16px; font-weight:800}
  .ap-fila.hecho .ap-num{color:#1E7A3C}
  .ap-texto{display:flex; flex-direction:column; gap:1px; min-width:0}
  .ap-fila .ap-nombre{font-size:13.5px; font-weight:800; line-height:1.2}
  .ap-fila .ap-cuenta{font-size:11px; opacity:.92}

  .btn-para-hoy.vacio{background:#6B7280; box-shadow:none; font-weight:700}
  .btn-para-hoy.todo{background:#1E7A3C; box-shadow:0 4px 12px rgba(30,122,60,.25)}
  .enc-lista-hechos{opacity:.75}
  .res-hoy-prov{margin-top:12px; font-size:12px; font-weight:800; color:#1F4A2E;
                text-transform:uppercase; letter-spacing:.03em}
  .res-hoy-fila{display:flex; align-items:center; justify-content:space-between;
                padding:10px 4px; border-bottom:1px solid #F0EDE5; cursor:pointer}
  .res-hoy-nom{font-size:14px}
  .res-hoy-cant{font-size:16px; font-weight:800}
  .res-hoy-cli{display:flex; justify-content:space-between; padding:6px 4px 6px 22px;
               font-size:12.5px; color:#5A645E; border-bottom:1px dashed #F0EDE5}
  /* las respuestas de las notas (D-409) */
  .nota-resps{display:block; margin-top:5px}
  .nota-resp{display:block; font-size:11.5px; color:#1F4A2E; background:#F1F7F3;
             border-left:3px solid #1E9A45; border-radius:0 8px 8px 0; padding:4px 8px; margin-top:3px}
  .nota-resp small{color:#7A837D}
  .nota-contestar{margin-top:5px}
  /* el historial de actividades (D-401) */
  .hist-dia{font-size:11.5px; font-weight:800; color:#1E6B3A; text-transform:uppercase;
            letter-spacing:.03em; margin:10px 0 4px}
  .hist-linea{display:flex; align-items:center; gap:8px; padding:7px 4px;
              border-bottom:1px solid #F0EDE5; font-size:13px}
  .hist-hora{flex:0 0 46px; color:#7A837D; font-size:12px}
  .hist-t{flex:1 1 auto; min-width:0}
  .hist-q{flex:0 0 auto; font-size:11.5px; font-weight:700; color:#1F4A2E}
  .hist-quitada .hist-t{text-decoration:line-through; color:#9AA39D}
  .hist-x{font-size:10px; color:#C62828; font-weight:800}
  /* cotejar la factura de Zuaza (D-395) */
  .cotejo{width:100%; border-collapse:collapse; font-size:12.5px}
  .cotejo th{font-size:10px; color:#7A837D; text-transform:uppercase; padding:4px 3px;
             border-bottom:1px solid var(--borde); font-weight:800}
  .cotejo td{padding:4px 3px; border-bottom:1px solid #F0EDE5; text-align:center}
  .cotejo .cot-pan{text-align:left; font-weight:700}
  .cotejo input{width:52px; padding:3px; text-align:center; font-size:13px;
                border:1.5px solid var(--borde); border-radius:6px; font-family:inherit}
  .cotejo input.cot-mal{border-color:#C62828; background:#FDECEC}
  .cot-mal{color:#C62828; font-weight:800}
  .cot-bien{color:#1E7A3C; font-weight:700}
  .cot-imp{font-weight:700}
  .cot-tot{display:flex; flex-direction:column; gap:3px; margin-top:10px; font-size:13px}
  .cot-tot b{font-size:15px}
  /* el resumen de Zuaza, por semanas (D-394) */
  .res-zua th, .res-zua td{font-size:10.5px; padding:3px 2px}
  .res-zua .res-pan-prod{width:78px; font-size:11px}
  .res-zua .res-pan-dia{width:24px; font-size:10px}
  .res-zua .res-pan-et{width:15px; font-size:10px}
  .res-zua .res-pan-tot{width:46px; font-size:11px}
  .res-zua .res-pan-vacia{width:24px}
  .res-zua .res-zua-num{font-weight:400; font-size:10px; color:#7A837D}
  .res-zua .res-pan-et{font-weight:800; color:#5A645E; text-align:center}
  .res-zua .res-pan-vacia{background:#FAF8F2}
  /* D-426: el coste del pan, debajo de su nombre, y la fila «Total Coste» */
  .res-zua .res-pan-coste{display:block; font-weight:600; font-size:9px; color:#7A837D;
                          white-space:nowrap; margin-top:1px}
  .res-zua .res-pan-costefila th, .res-zua .res-pan-costefila td{background:#EAF4EC;
      font-weight:900; color:#1E6B3A; border-top:1px solid #C9E4D1}
  .res-zua .res-pan-costefila .res-pan-prod{font-size:10px}
  .res-zua .res-pan-costefila .res-pan-tot{font-size:10px; white-space:nowrap}
  .res-pan-coste-nota{font-size:10.5px; font-weight:700; color:#1E6B3A; margin:4px 0 6px}
  .res-cuatro{border:1px solid var(--borde); border-radius:12px; background:#fff;
              padding:6px 12px; margin:8px 0; font-size:13px}
  .res-cuatro-fila{display:grid; grid-template-columns:1.5fr 1fr 1fr 1fr; gap:6px;
                   padding:8px 0; border-top:1px solid #F0EDE5; align-items:center}
  .res-cuatro-fila:first-child{border-top:none}
  .res-cuatro-fila span:not(:first-child){text-align:right}
  .res-cuatro-cab{font-size:10.5px; font-weight:800; color:var(--gris);
                  text-transform:uppercase; letter-spacing:.02em}
  .res-cuatro-total{background:#EAF7EE; border-radius:8px; font-weight:800;
                    margin-top:4px; padding-left:6px; padding-right:6px}
  .res-pan-texto{background:#E7F7E3; border:1px solid #C9E4C1; border-radius:12px;
                 padding:12px 14px; font-size:13px; line-height:1.65; color:#1F2A24;
                 white-space:normal; margin:8px 0}
  .res-pan-caja{overflow-x:auto; -webkit-overflow-scrolling:touch; margin:8px 0}
  .res-pan{border-collapse:collapse; font-size:10.5px; background:#fff}
  .res-pan th, .res-pan td{border:1px solid #DAD6CC; padding:3px 4px; text-align:center;
                           white-space:nowrap; color:var(--tinta)}
  .res-pan th{background:#F1EEE6; font-weight:800}
  .res-pan-prod{position:sticky; left:0; z-index:2; background:#F1EEE6;
                text-align:left; min-width:76px; font-size:10px}
  .res-pan-et{position:sticky; left:76px; z-index:2; background:#FAF8F2;
              text-align:left; min-width:38px; font-weight:700; color:#5A645E}
  .res-pan-dia{min-width:22px; font-size:9.5px}
  .res-pan-tot{background:#F1EEE6; font-weight:800}
  .res-pan-total td{background:#FBF9F4}
  .res-pan-total .res-pan-tot{background:#EDE9DF}
  .res-pan-totalmes td, .res-pan-totalmes th{background:#E7F2E9}
  .res-pan-tot-prod{display:inline-block; margin-top:2px; padding:1px 6px; border-radius:6px;
                      background:#1E6B3A; color:#fff; font-size:11px}
  .res-pan .vacio{color:#B9BEB8}
  .res-pan-primera th{background:#F1EEE6}
  .btn-add-2.activo{background:var(--verde-oscuro); color:#fff; border-color:var(--verde-oscuro)}
  .cal-fila-2{grid-template-columns:repeat(2, 1fr)}
  .menu-btn.con-pendientes{border-color:#C084FC; background:#FBF5FF}
  .menu-num{position:absolute; top:8px; right:9px; min-width:20px; height:20px;
            border-radius:10px; background:#8B5CF6; color:#fff; font-size:11px;
            font-weight:800; display:flex; align-items:center; justify-content:center;
            padding:0 5px}
  @media (min-width: 620px){ .menu-grupo{grid-template-columns:repeat(3, 220px)} }
  .sug-caja{display:none; position:relative; width:100%; max-height:190px;
            overflow-y:auto; background:#fff; border:1px solid var(--borde);
            border-radius:9px; margin-top:-2px; box-shadow:0 6px 16px rgba(0,0,0,.08); z-index:5}
  .sug-linea{padding:9px 12px; font-size:12.5px; color:var(--tinta); cursor:pointer;
             border-bottom:1px solid #F2F0EC}
  .sug-linea:last-child{border-bottom:none}
  .sug-linea:hover,.sug-linea:active{background:#F7F4EE}
  /* el bocadillo de confirmación al borrar */
  .conf-fondo{position:fixed;inset:0;z-index:99997;background:rgba(20,30,20,.45);
              display:flex;align-items:center;justify-content:center;padding:22px}
  .conf-caja{background:#fff;border-radius:16px;padding:20px 18px;max-width:380px;width:100%;
             box-shadow:0 18px 40px rgba(0,0,0,.25)}
  .conf-tit{display:block;font-size:17px;color:var(--rojo);margin-bottom:8px}
  .conf-texto{font-size:14px;margin:0 0 6px;line-height:1.4}
  .conf-aviso{font-size:12.5px;color:var(--gris);margin:0 0 16px}
  .conf-botones{display:flex;gap:8px;flex-wrap:wrap}
  .conf-si,.conf-no{flex:1 1 auto;border:0;border-radius:10px;padding:13px 14px;
                    font-size:14.5px;font-weight:800;cursor:pointer}
  .conf-si{background:var(--rojo);color:#fff}
  .conf-no{background:#F1EFE9;color:var(--tinta)}
  /* el recordatorio del pedido del pan: rojo y latiendo */
  #pedido-pan{position:fixed;left:12px;right:12px;bottom:16px;z-index:99996;
             max-width:520px;margin:0 auto;display:flex;flex-direction:column;gap:8px}
  #pedido-pan .aviso-pan{position:static;left:auto;right:auto;bottom:auto;max-width:none;margin:0;width:100%}
  .aviso-pan{position:fixed;left:12px;right:12px;bottom:16px;z-index:99996;
             max-width:520px;margin:0 auto;display:flex;flex-direction:column;gap:2px;
             background:linear-gradient(135deg,#C62828,#8E1B1B);color:#fff;border:0;
             border-radius:14px;padding:13px 16px;text-align:left;cursor:pointer;
             box-shadow:0 10px 26px rgba(150,0,0,.35)}
  .aviso-pan .ap-tit{font-size:15.5px;font-weight:800}
  .aviso-pan .ap-sub{font-size:12px;font-weight:600;opacity:.92}
  .aviso-pan.late{animation:latido 1.5s ease-in-out infinite}
  @keyframes latido{0%,100%{transform:scale(1);box-shadow:0 10px 26px rgba(150,0,0,.35)}
                    50%{transform:scale(1.02);box-shadow:0 14px 34px rgba(210,0,0,.6)}}
  .ped-lista{background:#FDF6F6;border:1px solid #F3D6D6;border-radius:10px;
             padding:10px 12px;margin:8px 0}
  /* El pedido puede traer 50 líneas: la lista se desplaza y los botones
     quedan siempre visibles, también en Android. */
  .pedido-pan-caja{display:flex;flex-direction:column;max-height:calc(100vh - 44px);
                   max-height:calc(100dvh - 44px);overflow:hidden}
  .pedido-pan-caja .ped-lista{flex:1 1 auto;min-height:64px;overflow-y:auto;
                              -webkit-overflow-scrolling:touch;overscroll-behavior:contain}
  .pedido-pan-caja .conf-tit,
  .pedido-pan-caja .conf-texto,
  .pedido-pan-caja .conf-aviso,
  .pedido-pan-caja .conf-botones{flex:0 0 auto}
  .pedido-pan-caja .conf-botones{position:sticky;bottom:0;background:#fff;padding-top:10px}
  .ped-linea{font-size:14px;padding:3px 0;border-bottom:1px solid #F6E4E4}
  .ped-linea:last-child{border-bottom:none}
  /* las cascadas en cadena: los pasos, uno debajo de otro */
  .pasos-cadena{display:flex;flex-direction:column;gap:3px;margin:6px 0 0 10px;
                font-size:12.5px;color:#3F5147;line-height:1.45}
  .pasos-cadena b{color:#1F4A2E}
  .casc-caja{border-left:3px solid var(--ambar); background:#FFFBF2; border-radius:0 10px 10px 0;
             padding:8px 12px; margin:8px 0}
  .casc-tit{display:block; font-size:11px; letter-spacing:.05em; color:#8A4B00;
            text-transform:uppercase; margin-bottom:4px}
  .casc-fila{gap:6px}
  .casc-fila select{font-size:11.5px; padding:5px 6px}
  .mover-dia{font-size:12px; padding:4px 9px; margin-top:4px}
  .extra-pasar{display:flex; align-items:center; gap:7px; flex-wrap:wrap;
               margin:5px 0 2px 27px}
  .extra-pasar .inp-enc{font-size:11.5px; padding:3px 6px; border-radius:6px;
                        border:1px solid rgba(139,92,246,.4); background:#fff}
  .item.es-arreglar .cab-item{border-left:3px solid var(--ambar); padding-left:9px}
  .tag.arreglar{background:#FDF1DC; color:#8A4B00; font-weight:700}
  /* ---- el recuento del lunes ---- */
  .recuento{display:grid; grid-template-columns:repeat(2, 1fr); gap:10px; padding:14px}
  .rec-campo{display:flex; flex-direction:column; gap:5px; font-size:12px; color:var(--gris)}
  .rec-campo b{font-size:17px; color:var(--tinta)}
  .tahona{grid-template-columns:1fr}
  .rec-campo input{border:1px solid var(--borde); border-radius:8px; padding:9px 10px;
                   font-family:inherit; font-size:15px; font-weight:700; color:var(--tinta)}
  .rec-tabla{padding:6px 0}
  .rec-fila{display:grid; grid-template-columns:repeat(5, 1fr); gap:6px;
            padding:8px 14px; font-size:12.5px; border-top:1px solid #F2F7F3}
  .rec-fila:first-child{border-top:none}
  .rec-fila span:not(:first-child){text-align:right}
  .rec-cab{font-size:10.5px; font-weight:700; color:var(--gris);
           text-transform:uppercase; letter-spacing:.04em}
  .rec-hoy{background:var(--verde-suave); font-weight:700}
  /* ---- lo que viene ---- */
  .ofertas-hechas{margin-top:10px; border-top:2px solid #F2F7F3; padding-top:4px}
  .ofertas-cab{display:block; padding:8px 14px 4px; font-size:10.5px; font-weight:700;
               color:var(--gris); text-transform:uppercase; letter-spacing:.06em}
  .bloque-viene{color:var(--ambar); border-bottom-color:var(--ambar)}
  .lista-viene{background:#FFFBF3}
  .viene-fila{display:flex; gap:10px; align-items:baseline; padding:10px 14px;
              border-top:1px solid #FBF2E3; flex-wrap:wrap}
  .viene-fila:first-child{border-top:none}
  .viene-dia{flex:0 0 66px; font-weight:700; font-size:12px; color:var(--ambar)}
  .viene-que{flex:1 1 170px; font-size:13px}
  .viene-quien{font-size:10.5px; color:var(--gris); text-transform:uppercase; letter-spacing:.04em}
  /* ---- tareas extra desde el calendario ---- */
  .fila-tarea{justify-content:space-between}
  .btn-add-2{border:1px dashed #7B2D8E; background:#fff; color:#7B2D8E;
             border-radius:9px; padding:9px 15px; font-size:13px; font-weight:700;
             cursor:pointer}
  .pista{font-size:11.5px; color:var(--gris)}
  .punto-nota.es-encargo{background:#7B2D8E}
  .mes-dia.sel .punto-nota.es-encargo{background:#fff}
  .dia-btn{flex:0 0 auto; border:1px solid var(--borde); background:#fff; border-radius:9px;
           padding:6px 10px; font-size:12px; font-weight:600; cursor:pointer;
           color:var(--verde-oscuro); min-width:44px; text-align:center}
  .dia-btn[aria-pressed=true]{background:var(--verde); border-color:var(--verde); color:#fff}
  .dia-btn.hoy{box-shadow:0 0 0 2px var(--verde-claro) inset}

  h2.bloque{font-size:15px; margin:18px 0 8px; padding-bottom:6px;
            border-bottom:2px solid var(--verde); color:var(--verde-oscuro);
            display:flex; justify-content:space-between; align-items:baseline; gap:10px}
  h2.bloque small{font-weight:400; font-size:11px; color:var(--gris)}
  .nota-patron{background:#E8F2FA; border:1px solid #C3DDF0; border-left:4px solid var(--azul);
               border-radius:10px; padding:10px 14px; font-size:12.5px; color:#14506F; margin-bottom:12px}
  .lista{background:#fff; border:1px solid var(--borde); border-radius:12px; overflow:hidden}
  .item{border-top:1px solid #F2F7F3}
  .item:first-child{border-top:none}
  .cab-item{display:flex; gap:10px; align-items:flex-start; padding:11px 14px; cursor:pointer}
  .item.hecha .cab-item{background:var(--verde-suave)}
  .caja{width:20px; height:20px; flex:0 0 auto; border-radius:6px; border:2px solid var(--borde);
        margin-top:1px; display:flex; align-items:center; justify-content:center; font-size:11px; color:#fff}
  .item.hecha .caja{background:var(--verde); border-color:var(--verde)}
  .item.con-partes .estado-linea{display:none}
  .item.hecha .caja::after{content:"✓"}
  .caja.parcial{background:var(--verde-claro); border-color:var(--verde-claro)}
  .caja.parcial::after{content:"–"}
  .txt{flex:1 1 auto; font-size:14px}
  .item.hecha .txt b{text-decoration:line-through; color:var(--gris)}
  .txt b{font-weight:500}
  .n{display:block; font-size:11.5px; color:var(--gris); margin-top:2px}
  .trab-contrato{margin:0 14px 10px; padding:8px 10px; border-radius:10px;
                 background:#F7FCF9; border:1px solid #E3F1E7; font-size:11.5px;
                 line-height:1.5; color:var(--tinta)}
  .trab-contrato .tc-fila{display:flex; gap:4px 10px; flex-wrap:wrap; align-items:center}
  .trab-contrato .tc-ano{font-weight:800; color:#14532D; min-width:32px}
  .trab-contrato b{color:#14532D}
  .trab-contrato .tc-chip{font-weight:800; border-radius:999px; padding:1px 7px; font-size:10.5px}
  .trab-contrato .tc-ok{background:#E7F7ED; color:#146B30}
  .trab-contrato .tc-falta{background:#FFF4DC; color:#8A4B00}
  .trab-contrato .tc-sobra{background:#E8F2FA; color:#14506F}
  .trab-contrato .tc-pend{color:var(--gris); font-style:italic}
  .quien-marco{display:block; font-size:10.5px; color:var(--azul); margin-top:3px}
  .estado-linea{display:flex; align-items:center; gap:5px; margin-top:5px; flex-wrap:wrap}
  .estado-sel{font-size:10.5px; font-weight:800; border-radius:999px; padding:2px 5px;
              border:1px solid var(--borde); background:#fff; color:var(--gris); cursor:pointer}
  .estado-sel.e-encurso{background:#FFF4DC; color:#8A4B00; border-color:#EBCB91}
  .estado-sel.e-bloqueada{background:#FDE8E6; color:#B03030; border-color:#F3B6B0}
  .estado-sel.e-noaplica{background:#EFEFEF; color:#5E6E63; border-color:#D8DDD9}
  .estado-sel.e-hecha{background:#E7F7ED; color:#146B30; border-color:#BEE3CB}
  .motivo-estado{display:block; font-size:10.5px; color:#B03030; margin-top:2px}
  .aviso-btn{font-size:11px; border:1px solid var(--borde); background:#fff;
             border-radius:999px; padding:2px 6px; cursor:pointer; color:var(--gris)}
  .aviso-btn.activo{background:#F3E8FF; border-color:#D8B4FE; color:#6B21A8; font-weight:800}
  #aviso-critico{position:fixed; left:12px; right:12px; bottom:14px; z-index:99990;
                 background:#7F1D1D; color:#fff; border-radius:14px; padding:11px 13px;
                 box-shadow:0 8px 28px rgba(0,0,0,.28); display:flex; gap:8px;
                 align-items:center; flex-wrap:wrap; font-size:13px; font-weight:700}
  #aviso-critico b{flex:0 0 auto}
  #aviso-critico span{flex:1 1 140px; min-width:0}
  #aviso-critico button{border:0; border-radius:8px; padding:7px 10px; font-weight:800;
                        cursor:pointer; background:#fff; color:#7F1D1D}
  #aviso-critico button[data-aviso-hecha]{background:#1E9A45; color:#fff}
  .tag{font-size:10.5px; font-weight:700; color:var(--azul); background:#E8F2FA;
       border-radius:5px; padding:1px 7px; margin-left:6px; white-space:nowrap}
  .aviso-item{padding:12px 14px; font-size:12.5px; color:var(--gris); font-style:italic}
  .partes{display:none; padding:0 14px 12px 44px}
  .item.abierta .partes{display:block}
  .parte{display:flex; gap:9px; align-items:flex-start; padding:5px 0; cursor:pointer;
         font-size:13px; color:var(--gris)}
  .parte .pc{width:16px; height:16px; flex:0 0 auto; border-radius:5px;
             border:1.5px solid var(--borde); margin-top:2px; display:flex;
             align-items:center; justify-content:center; font-size:9px; color:#fff}
  .parte.hecha .pc{background:var(--verde); border-color:var(--verde)}
  .parte.hecha .pc::after{content:"✓"}
  .parte.hecha{color:var(--tinta); text-decoration:line-through}
  .producto{display:flex; align-items:center; gap:8px; margin-top:9px; font-size:12.5px; color:var(--gris)}
  .producto select{border:1px solid var(--borde); border-radius:8px; padding:6px 9px;
                   font-family:inherit; font-size:12.5px; background:#fff; color:var(--tinta)}

  /* ---- cuando se está haciendo el trabajo de otro puesto (D-298) ----
     Que no haya ninguna duda: el marco de la pantalla, la cabecera y la
     banda de arriba cambian de color, y el botón dice de dónde se sale. */
  body.haciendo-de::before{content:""; position:fixed; inset:0; z-index:99980;
    border:7px solid #D97706; pointer-events:none}
  body.haciendo-de header{background:linear-gradient(135deg,#F59E0B 0%,#C2410C 100%)}
  body.haciendo-de header .sub{font-weight:700; opacity:1}
  .prestado-banda{position:sticky; top:0; z-index:99970; display:flex; gap:10px;
    align-items:center; flex-wrap:wrap; background:#F59E0B; color:#3B2200;
    border:2px solid #D97706; border-radius:12px; padding:12px 14px; margin:8px 0 12px;
    font-size:14px; font-weight:700; box-shadow:0 3px 10px rgba(0,0,0,.22)}
  .prestado-banda .no-es{flex:1 1 260px; min-width:200px}
  .prestado-banda .btn-add-2{background:#fff; border-color:#D97706; color:#7A3B00;
    font-weight:800}
  .tab.tab-prestado{background:#F59E0B; border-color:#D97706; color:#3B2200}
  .menu-grupo.de-otro .menu-btn{border-color:#F59E0B; background:#FFF7E6}
  .menu-grupo.de-otro .menu-btn b{color:#8A4B00}
  h2.bloque.bloque-otro{color:#C2410C; border-bottom-color:#D97706}
  /* modo prueba aislado */
  #banda-prueba{position:relative; z-index:99985; background:#6B21A8; color:#fff;
    text-align:center; font-size:11px; font-weight:850; padding:6px 10px;
    letter-spacing:.03em}
  #banda-prueba[hidden]{display:none}
  .modo-prueba-link{display:block; margin:14px auto 0; background:none; border:0;
    color:var(--gris); font-size:12px; text-decoration:underline; cursor:pointer}
  #caja-prueba{position:fixed; inset:0; z-index:99996; background:rgba(19,37,26,.55);
    display:none; align-items:center; justify-content:center; padding:16px}
  #caja-prueba.on{display:flex}
  #caja-prueba .prueba-panel{background:#fff; border-radius:16px; padding:16px;
    width:100%; max-width:380px; box-shadow:0 18px 50px rgba(0,0,0,.3)}
  #caja-prueba h2{margin:0 0 3px; font-size:19px; color:#6B21A8}
  #caja-prueba p{margin:0 0 10px; font-size:11px; color:var(--gris)}
  #caja-prueba label{display:block; font-size:9px; font-weight:850; text-transform:uppercase;
    color:var(--gris); margin:8px 0 3px}
  #caja-prueba input,#caja-prueba select{width:100%; border:1px solid var(--borde);
    border-radius:8px; padding:9px; font-size:13px; background:#fff; color:var(--tinta)}
  #caja-prueba .prueba-acciones{display:flex; gap:7px; margin-top:12px}
  #caja-prueba .prueba-acciones button{flex:1; border:0; border-radius:8px;
    padding:10px; font-weight:850; cursor:pointer}
  #caja-prueba #prueba-entrar{background:#6B21A8; color:#fff}
  #caja-prueba #prueba-cancelar{background:#F1F4F2; color:var(--gris)}
  #prueba-aviso{font-size:11px; color:#B03030; min-height:14px; margin-top:6px}

  /* ------------------------------------------------------------- novedades */
  .nov-acciones{display:grid; grid-template-columns:repeat(3, 1fr); gap:8px; margin:10px 0 14px}
  .nov-accion{display:flex; flex-direction:column; justify-content:center; align-items:center;
              gap:4px; padding:10px 6px; border:1.5px solid var(--borde); border-radius:12px;
              background:#fff; color:var(--tinta); cursor:pointer; font-family:inherit; min-height:64px}
  .nov-accion b{font-size:11px; line-height:1.15; text-align:center}
  .nov-accion-ico{font-size:18px; line-height:1}
  .nov-accion.activo{border-color:#E5A54B; background:#FFF8E9}
  .nov-lista{display:flex; flex-direction:column; gap:12px}
  .nov-card{background:#fff; border:1.5px solid #E5E0EE; border-radius:16px; overflow:hidden;
            box-shadow:0 2px 8px rgba(20,50,30,.04)}
  .nov-img{width:100%; height:165px; background:#F2F0E8; overflow:hidden}
  .nov-img img{display:block; width:100%; height:100%; object-fit:cover}
  .nov-body{padding:12px 14px 14px}
  .nov-meta{display:flex; align-items:center; justify-content:space-between; gap:8px; margin-bottom:3px}
  .nov-fecha{font-size:10.5px; font-weight:800; color:#7C857C; text-transform:uppercase; letter-spacing:.05em}
  .nov-badge{font-size:10px; font-weight:800; color:#8A5A18; background:#FFF0CF; border-radius:999px; padding:2px 7px}
  .nov-card h3{margin:0 0 5px; font-size:16px; line-height:1.25; color:#17251C}
  .nov-texto{margin:0; font-size:13px; line-height:1.55; color:#34453A; white-space:pre-wrap}
  .nov-card-pie{display:flex; justify-content:flex-end; margin-top:10px}
  .nov-btn-editar{border:1.5px solid #C9D8CC; border-radius:9px; background:#fff; padding:6px 10px;
                  color:#1F4A2E; font-size:11.5px; font-weight:800; cursor:pointer; font-family:inherit}
  .nov-form{background:#fff; border:1.5px solid var(--borde); border-radius:16px; padding:14px;
            display:flex; flex-direction:column; gap:11px}
  .nov-form label{display:flex; flex-direction:column; gap:4px; font-size:11px; font-weight:800;
                  color:#52655A; text-transform:uppercase; letter-spacing:.03em}
  .nov-form input[type=text], .nov-form input[type=date], .nov-form textarea{
    border:1.5px solid var(--borde); border-radius:10px; padding:10px 11px; font-family:inherit;
    font-size:13.5px; color:var(--tinta); background:#fff; box-sizing:border-box; width:100%}
  .nov-form textarea{min-height:118px; resize:vertical; line-height:1.5}
  .nov-img-campo{display:flex; flex-direction:column; gap:6px}
  .nov-etiqueta{font-size:11px; font-weight:800; color:#52655A; text-transform:uppercase; letter-spacing:.03em}
  .nov-img-preview{width:100%; min-height:130px; max-height:240px; display:flex; align-items:center;
                   justify-content:center; border:1.5px dashed #D9D2C2; border-radius:12px;
                   background:#FAF8F2; overflow:hidden; color:#8A958D; font-size:12px}
  .nov-img-preview img{display:block; width:100%; max-height:240px; object-fit:cover}
  .nov-sin-img{font-size:12px}
  .nov-file-botones{display:flex; gap:8px; align-items:center; flex-wrap:wrap}
  .nov-form label.nov-file-btn{position:relative; display:inline-flex; flex-direction:row; align-items:center;
                               justify-content:center; border:1.5px solid var(--verde); color:var(--verde-oscuro);
                               background:#fff; border-radius:10px; padding:8px 12px; font-size:12px;
                               font-weight:800; cursor:pointer; font-family:inherit; text-transform:none;
                               letter-spacing:0}
  .nov-form label.nov-file-btn input{position:absolute; inset:0; opacity:0; cursor:pointer; width:100%; height:100%}
  .nov-btn-quitar{border:1.5px solid #E7C5C5; color:#A33A3A; background:#fff; border-radius:10px;
                  padding:8px 11px; font-size:12px; font-weight:800; cursor:pointer; font-family:inherit}
  .nov-btn-quitar-novedad{border:1.5px solid #E7C5C5; color:#A33A3A; background:#FFF; border-radius:10px;
                  padding:8px 11px; font-size:12px; font-weight:800; cursor:pointer; font-family:inherit;
                  margin-left:auto}
  @media (max-width:620px){ .nov-btn-quitar-novedad{margin-left:0} }
  .nov-form-botones{display:flex; gap:8px; flex-wrap:wrap}
  .nov-aviso{min-height:16px; font-size:12px; font-weight:700; color:#1E6B3A}
  .nov-aviso.malo{color:#B3261E}
  @media (max-width:620px){
    .nov-acciones{gap:6px}
    .nov-accion{padding:8px 4px; min-height:58px}
    .nov-accion b{font-size:9.5px}
    .nov-img{height:145px}
    .nov-body{padding:10px 12px 12px}
    .nov-card h3{font-size:15px}
    .nov-texto{font-size:12.5px}
    /* deja sitio para los botones flotantes de la Jefa */
    .nov-form{padding-bottom:80px}
  }

  /* ============================================ RETIRADOS/CADUCADOS (D-424)
     Registro aparte de lo que se saca de la venta. Arriba, dos pestañas:
     «Nueva alta» (el formulario) y «Listado activo» (los no archivados). */
  /* la columna del medio del menú: Registro de panes y, debajo, el botón nuevo */
  .mn-col-pan{display:flex; flex-direction:column; gap:10px}
  .mn-col-pan .mn-card{flex:1 1 0}
  .mn-retirados{display:flex; align-items:center; justify-content:center; width:100%;
                min-height:44px; padding:8px 6px; border-radius:12px;
                border:1.5px solid #9AA7B5; background:#EFEFEF; color:#1F4E9C;
                font-family:inherit; font-size:13.5px; font-weight:800; line-height:1.12;
                text-align:center; cursor:pointer; box-shadow:0 2px 6px rgba(0,0,0,.05)}
  .mn-retirados b{font-weight:800}
  .mn-retirados:active{background:#E2E6EA}
  /* las dos pestañas de la pantalla */
  .ret-tabs{display:flex; gap:8px; margin:2px 0 12px}
  .ret-tab{flex:1 1 0; border:2px solid var(--verde); background:#fff; color:var(--verde-oscuro);
           border-radius:12px; padding:11px 8px; font-family:inherit; font-size:14px; font-weight:800;
           cursor:pointer; display:flex; align-items:center; justify-content:center; gap:6px}
  .ret-tab.activo{background:var(--verde); color:#fff}
  .ret-tab-num{background:rgba(0,0,0,.10); border-radius:999px; padding:1px 7px; font-size:11px;
               font-weight:800; line-height:1.4}
  .ret-tab.activo .ret-tab-num{background:rgba(255,255,255,.24)}
  .ret-editando-aviso{background:#FFF4DC; border:1px solid #EBCB91; border-radius:11px;
                      padding:8px 11px; margin:0 0 9px; font-size:12.5px; font-weight:700; color:#8A4B00}
  .ret-form{background:#fff; border:1px solid var(--borde); border-radius:16px; padding:12px;
            box-shadow:0 2px 6px rgba(0,0,0,.05); margin:2px 0 4px}
  .ret-dos{display:grid; grid-template-columns:1fr 1fr; gap:9px}
  .ret-campo{margin:0 0 9px}
  .ret-campo > label{display:block; font-size:11px; font-weight:800; color:var(--gris);
                     text-transform:uppercase; letter-spacing:.03em; margin-bottom:3px}
  .ret-campo input[type=text], .ret-campo select, .ret-campo textarea{
      width:100%; border:1px solid var(--borde); border-radius:10px; padding:9px 10px;
      font-family:inherit; font-size:14px; font-weight:600; color:var(--tinta);
      background:#fff; box-sizing:border-box}
  .ret-campo textarea{resize:vertical; min-height:48px}
  .ret-destinos{display:grid; grid-template-columns:repeat(3, 1fr); gap:7px}
  .ret-dest{border:1.5px solid var(--borde); background:#fff; border-radius:10px; padding:8px 4px;
            font-family:inherit; font-size:12px; font-weight:800; color:var(--gris); cursor:pointer}
  .ret-dest.on{border-color:#B03030; background:#FDE8E6; color:#8E2222}
  .ret-foto-campo{display:flex; align-items:center; gap:9px; flex-wrap:wrap}
  .ret-cam{position:relative; display:inline-flex; align-items:center; gap:6px; overflow:hidden;
           border:1.5px dashed #9AB3A2; background:#F4FAF6; border-radius:12px; padding:10px 12px;
           font-size:12.5px; font-weight:800; color:var(--verde-oscuro); cursor:pointer}
  .ret-cam input[type=file]{position:absolute; inset:0; width:100%; height:100%; opacity:0; cursor:pointer}
  .ret-foto-campo small{font-size:11px; color:var(--gris)}
  .ret-foto-prev{width:56px; height:56px; object-fit:cover; border-radius:10px;
                 border:1px solid var(--borde); background:#F4FAF6; display:block}
  .ret-quitar-foto{border:1px solid #F3B6B0; background:#fff; color:#B03030; border-radius:8px;
                   padding:6px 10px; font-family:inherit; font-size:11.5px; font-weight:800; cursor:pointer}
  .ret-guardar{width:100%; border:0; background:var(--verde); color:#fff; font-family:inherit;
               font-size:15px; font-weight:900; border-radius:12px; padding:12px; margin-top:2px;
               cursor:pointer}
  .ret-guardar:disabled{opacity:.6}
  .ret-cancelar{width:100%; border:1px solid var(--borde); background:#fff; color:var(--gris);
                font-family:inherit; font-size:12.5px; font-weight:800; border-radius:10px;
                padding:9px; margin-top:7px; cursor:pointer}
  .ret-aviso{margin:0 0 8px; font-size:12.5px; font-weight:700; color:#8E2222; background:#FDE8E6;
             border:1px solid #F3B6B0; border-radius:10px; padding:8px 10px; line-height:1.35}
  .ret-filtros{background:#fff; border:1px solid var(--borde); border-radius:14px; padding:10px;
               margin:10px 0 2px; display:flex; flex-direction:column; gap:8px}
  .ret-filtro-fila{display:flex; align-items:center; gap:6px; flex-wrap:wrap}
  .ret-filtro-fila .btn-add-2{padding:6px 11px; font-size:12px}
  .ret-filtro-fila select, .ret-filtro-fila input[type=date]{
      border:1px solid var(--borde); border-radius:9px; padding:7px 8px; font-family:inherit;
      font-size:12.5px; background:#fff; color:var(--tinta); flex:1 1 130px; min-width:0}
  .ret-totales{margin-top:8px; font-size:12.5px; font-weight:700; color:var(--verde-oscuro);
               background:#EAF4EC; border:1px solid #C9E4D1; border-radius:10px; padding:8px 10px}
  .ret-totales b{font-weight:900}
  .ret-lista{display:flex; flex-direction:column; gap:8px}
  .ret-reg{background:#fff; border:1px solid var(--borde); border-left:4px solid #B03030;
           border-radius:12px; padding:10px 11px}
  .ret-reg.ret-editando{border-left-color:#D97706; background:#FFFDF8}
  .ret-top{display:flex; align-items:baseline; gap:7px; flex-wrap:wrap}
  .ret-prod{font-size:14px; font-weight:800; overflow-wrap:anywhere}
  .ret-ci{font-size:11px; color:var(--gris)}
  .ret-cant{margin-left:auto; font-size:14px; font-weight:900; color:#8E2222; white-space:nowrap}
  .ret-chips{display:flex; gap:5px; flex-wrap:wrap; margin:5px 0 3px}
  .ret-chip{font-size:10.5px; font-weight:800; border-radius:999px; padding:2px 8px}
  .ret-chip.cad{background:#FFF4DC; color:#8A4B00}
  .ret-chip.roto{background:#FDE8E6; color:#8E2222}
  .ret-chip.prov{background:#EDE7FF; color:#4B2DA8}
  .ret-chip.otro{background:#EEF1F4; color:#4B5A50}
  .ret-chip.dest{background:#EAF4EC; color:#1E6B3A}
  .ret-obs{font-size:12px; color:#4B5A50; margin:3px 0 2px; white-space:pre-wrap; overflow-wrap:anywhere}
  .ret-meta{font-size:11px; color:var(--gris); margin-top:2px}
  .ret-prov{font-size:11.5px; color:#4B5A50; margin-top:3px; overflow-wrap:anywhere}
  .ret-coste{display:flex; gap:10px; flex-wrap:wrap; align-items:baseline; margin-top:5px;
             background:#EAF4EC; border:1px solid #C9E4D1; border-radius:9px; padding:5px 8px;
             font-size:12px; color:#1E6B3A}
  .ret-coste b{font-weight:900; white-space:nowrap}
  .ret-coste .ret-total-coste{font-size:12.5px; font-weight:800}
  .ret-foto-btn{border:0; background:none; padding:0; margin-top:6px; cursor:pointer; font-family:inherit;
                display:flex; align-items:center; gap:6px; color:var(--verde-oscuro);
                font-size:11px; font-weight:700}
  .ret-foto-thumb{width:40px; height:40px; object-fit:cover; border-radius:8px;
                  border:1px solid var(--borde); display:block}
  .ret-foto-ver{margin-top:7px; border:1px solid var(--borde); border-radius:12px; overflow:hidden;
                background:#F4FAF6}
  .ret-foto-ver img{display:block; width:100%; height:auto; max-height:70vh; object-fit:contain}
  .ret-acc{display:flex; gap:6px; margin-top:7px; flex-wrap:wrap}
  .ret-acc button{border:1px solid var(--borde); background:#fff; border-radius:8px; padding:5px 10px;
                  font-family:inherit; font-size:11px; font-weight:800; color:#4B5A50; cursor:pointer}
  .ret-acc .ret-archivar{color:#B03030; border-color:#F3B6B0}
  /* reclamaciones (D-428): casilla, ficha y pestaña Reclamados */
  .ret-rec-marca{display:flex; align-items:center; gap:7px; margin:8px 0 2px;
                 font-size:12.5px; font-weight:800; color:#3C4A40; cursor:pointer}
  .ret-rec-marca input{width:17px; height:17px; accent-color:#0F8B8D; margin:0; flex:0 0 auto}
  .ret-reclamo{background:#F7FBFA; border:1px solid #CFE3DC; border-radius:13px;
               padding:11px; margin:8px 0 4px}
  .ret-rec-tit{display:block; font-size:13px; font-weight:900; color:#0B5F61; margin-bottom:2px}
  .ret-rec-ayuda{font-size:11px; color:var(--gris); margin:0 0 8px; line-height:1.35}
  .ret-rec-botones{display:flex; flex-direction:column; gap:6px}
  .ret-rec-botones .ret-guardar{margin-top:0}
  .ret-reclamado{border-left-color:#0F8B8D}
  .ret-chip.recl{background:#DDF3F1; color:#0B5F61}
  .ret-rec-info{margin-top:7px; background:#F2FBFB; border:1px solid #BFE7E4;
                border-radius:11px; padding:9px 10px}
  .ret-rec-info-tit{display:flex; align-items:center; justify-content:space-between; gap:6px;
                    margin-bottom:5px; font-size:12.5px; color:#0B5F61}
  .ret-rec-grid{display:grid; grid-template-columns:1fr 1fr; gap:6px 9px; margin-bottom:5px}
  .ret-rec-grid > div{min-width:0}
  .ret-rec-grid span, .ret-rec-linea span{display:block; font-size:9.5px; font-weight:800;
    text-transform:uppercase; letter-spacing:.03em; color:var(--gris)}
  .ret-rec-grid b{display:block; font-size:12px; font-weight:800; color:var(--tinta);
                  overflow-wrap:anywhere}
  .ret-rec-linea{margin-top:4px}
  .ret-rec-linea p{margin:1px 0 0; font-size:12px; color:#3C4A40; white-space:pre-wrap;
                   overflow-wrap:anywhere}
  .ret-rec-aud{margin-top:6px; font-size:10.5px; color:var(--gris)}
  .ret-rec-acc{display:flex; gap:6px; flex-wrap:wrap; margin-top:6px}
  .ret-rec-acc button{border:1px solid var(--borde); background:#fff; border-radius:8px;
    padding:5px 10px; font-family:inherit; font-size:11px; font-weight:800; color:#4B5A50;
    cursor:pointer}
  .ret-rec-acc .ret-rec-quitar{color:#B03030; border-color:#F3B6B0}
  .ret-nota{font-size:11px; color:var(--gris); margin:9px 2px 0; line-height:1.4}
  @media (max-width:620px){
    .mn-col-pan{gap:6px}
    .mn-retirados{min-height:34px; padding:5px 3px; font-size:clamp(9.5px, 3.3vw, 13px); border-radius:10px}
    .ret-dos{gap:7px}
    .ret-campo input[type=text], .ret-campo select, .ret-campo textarea{font-size:13px; padding:8px 9px}
    .ret-reg{padding:9px 10px}
    .ret-prod{font-size:13.5px}
    .ret-tab{font-size:11.5px; padding:9px 4px; gap:4px}
    .ret-rec-grid{grid-template-columns:1fr}
  }

  /* el rol Asador va en turquesa, como la muestra */
  body.puesto-asador h2.bloque{color:#0B5F61; border-bottom-color:#0F8B8D}
  body.puesto-asador .tab{border-color:#0F8B8D; color:#0B5F61}
  body.puesto-asador .tab[aria-pressed=true]{background:#0F8B8D; border-color:#0F8B8D}
  body.puesto-asador .btn-add{background:linear-gradient(135deg,#19A3A5,#0F8B8D)}
  body.puesto-asador .btn-add-2{border-color:#0F8B8D; color:#0B5F61}
  body.puesto-asador .caja{border-color:#7DD3CE}
  body.puesto-asador .item.hecha .caja{background:#0F8B8D; border-color:#0F8B8D}
  body.puesto-asador .caja.parcial{background:#7DD3CE; border-color:#7DD3CE}
  body.puesto-asador .cal-mes, body.puesto-asador .dia-btn{color:#0B5F61}
  body.puesto-asador .bloque-ok{color:#0B5F61 !important}

  /* el resumen total de ventas del Asador: OK / No OK por producto */
  .res-ayuda{font-size:11.5px;color:var(--gris);margin:8px 0 10px;line-height:1.45}
  .res-head{display:flex;justify-content:space-between;align-items:center;padding:8px 15px;
    background:#F6FBF9;color:var(--gris);font-size:10.5px;font-weight:800;
    text-transform:uppercase;letter-spacing:.05em}
  .res-item{padding:10px 15px;border-top:1px solid #F2F7F3}
  .res-cab{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
  .res-prod{font-size:14px;line-height:1.3}
  .res-num-ent{font-size:17px;font-weight:800;color:#0B5F61;min-width:2.2em;text-align:right}
  .res-control{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:6px}
  .res-okno{display:inline-flex;gap:4px;flex-wrap:wrap}
  .res-btn{border:1.5px solid #CFE3DC;background:#fff;color:var(--gris);border-radius:999px;
    padding:5px 10px;font:inherit;font-size:10.5px;font-weight:800;cursor:pointer}
  .res-btn.ok.on{background:#0F8B8D;border-color:#0F8B8D;color:#fff}
  .res-btn.no.on{background:#B3261E;border-color:#B3261E;color:#fff}
  .res-btn:disabled{opacity:.55;cursor:default}
  .res-num{width:120px;border:1.5px solid #CFE3DC;border-radius:9px;padding:6px 8px;
    font:inherit;font-size:12px;color:var(--tinta);background:#fff}
  .res-num:focus{outline:none;border-color:#0F8B8D;box-shadow:0 0 0 3px rgba(15,139,141,.12)}
  .res-num:disabled{background:#F4F8F6;color:var(--gris)}
  .res-estado{font-size:11px;font-weight:800}
  .res-estado.ok{color:#0F8B8D}
  .res-estado.no{color:#B3261E}
  .res-nota-falta{font-size:11px;color:#8A4B00;margin:8px 0 0}
  .btn-add:disabled{opacity:.45;cursor:not-allowed}
  .confirmado{background:#EAF7EE;border:1px solid #BFE3CB;border-radius:12px;padding:11px 13px;
    color:#145A2D;font-size:13px;font-weight:700;line-height:1.45;margin:0 0 10px}
  .confirmado small{display:block;font-weight:400;color:#2F6B46;margin-top:3px}
  .resumen-venta .btn-add-2{flex:0 0 auto;padding:5px 9px;font-size:10.5px}

  .nueva-nota input[type=password]{flex:1 1 150px; border:1px solid var(--borde);
    border-radius:8px; padding:9px 11px; font-family:inherit; font-size:13.5px}

  .mes-dia.asador{background:#E0F7F5;color:#0B5F61;font-weight:700}
  .mes-dia.festivo{background:#FFF4DC;color:#8A4B00;font-weight:700}
  body.puesto-asador .mes-dia.sel{background:#0F8B8D;color:#fff}
  .asador-legend{display:flex;gap:14px;flex-wrap:wrap;font-size:11.5px;color:var(--gris);margin:8px 0}
  .asador-legend i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:5px;vertical-align:-1px}
  .asador-legend i.asador{background:#E0F7F5;border:1px solid #7DD3CE}
  .asador-legend i.festivo{background:#FFF4DC;border:1px solid #EBC68C}
</style>
</head>
<body>
<div id="banda-prueba" hidden>MALATO 2027 · los cambios no se guardan en los datos reales</div>

<!-- AVISO: si esta página se abre desde la nube, no es la aplicación buena -->
<!-- LA PUERTA: contraseña para entrar -->
<div id="puerta-clave" style="display:none;position:fixed;inset:0;z-index:99998;
     background:#EEE9DC;color:#1F4A2E;font-family:Arial,Helvetica,sans-serif;
     flex-direction:column;align-items:center;justify-content:center;padding:30px">
  <img src="marca/logo-o-verde.png" alt="" style="width:86px;margin:0 0 26px">
  <h1 style="font-size:23px;margin:0 0 26px;color:#1E9A45;font-weight:bold">Malato</h1>
  <input id="clave" type="password" inputmode="text" autocomplete="off"
         placeholder="Contraseña"
         style="width:100%;max-width:320px;font-size:19px;padding:15px 16px;
                border:2px solid #1E9A45;border-radius:12px;outline:none;
                background:#fff;text-align:center">
  <button onclick="abrirPuerta()" style="width:100%;max-width:320px;margin-top:14px;
          background:#1E9A45;color:#fff;border:0;border-radius:12px;padding:16px;
          font-size:18px;font-weight:bold">Entrar</button>
  <p id="clave-mal" style="display:none;color:#B03030;font-size:15px;margin:16px 0 0">
    Esa no es.</p>
</div>
<!-- D-425 · TARIFAS DEL PAN DE ZUAZA. Fichero único: docs/precios/tarifas-pan-zuaza.json.
     El generador lo mete aquí tal cual; la app elige el tramo vigente según el día. -->
<script type="application/json" id="tarifas-pan-zuaza">__TARIFAS_ZUAZA__</script>
<!-- D-428 · TARIFAS DEL PAN DE TAHONA Y PANMALATO. Mismos ficheros únicos que
     usa el asador: docs/precios/tarifas-pan-tahona.json y tarifas-pan-panmalato.json. -->
<script type="application/json" id="tarifas-pan-tahona">__TARIFAS_TAHONA__</script>
<script type="application/json" id="tarifas-pan-panmalato">__TARIFAS_PANMALATO__</script>
<script>
function abrirPuerta(){
  var c = document.getElementById("clave");
  if(c && c.value === "Malato20"){
    try{ localStorage.setItem("malato-entrado", "1"); }catch(e){}
    document.getElementById("puerta-clave").style.display = "none";
  } else {
    var m = document.getElementById("clave-mal");
    if(m) m.style.display = "block";
    if(c){ c.value = ""; c.focus(); }
  }
}
(function(){
  var dentro = false;
  try{ dentro = localStorage.getItem("malato-entrado") === "1"; }catch(e){}
  if(dentro) return;
  var d = document.getElementById("puerta-clave");
  if(d) d.style.display = "flex";
  var c = document.getElementById("clave");
  if(c) setTimeout(function(){ c.focus(); }, 300);
})();
</script>

<div id="aviso-nube" style="display:none;position:fixed;inset:0;z-index:99999;
     background:#EEE9DC;color:#1F4A2E;font-family:Arial,Helvetica,sans-serif;
     padding:32px 22px;text-align:center;overflow-y:auto">
  <div style="max-width:560px;margin:0 auto">
    <img src="marca/logo-o-verde.png" alt="" style="width:78px;margin:14px 0 26px">
    <h1 style="font-size:27px;line-height:1.3;margin:0 0 18px;color:#1E9A45">
      Esta no es la<br>aplicación de la tienda
    </h1>
    <p style="font-size:17px;line-height:1.55;margin:0 0 14px">
      Estás en la <b>versión de pruebas de la nube</b>.
    </p>
    <p style="font-size:17px;line-height:1.55;margin:0 0 26px">
      <b>Todo lo que apuntes aquí no lo verá nadie más.</b>
      Ni la tienda, ni coordinación, ni la Jefa.
    </p>
    <a href="https://orangepi4pro.tail369549.ts.net:8443" style="display:block;
       background:#1E9A45;color:#fff;text-decoration:none;font-weight:bold;
       font-size:19px;padding:18px 20px;border-radius:14px;margin:0 0 18px">
      Ir a la aplicación buena
    </a>
    <p style="font-size:13px;color:#6B7F70;margin:0">
      orangepi4pro.tail369549.ts.net:8443
    </p>
  </div>
</div>
<script>
(function(){
  var h = location.hostname || "";
  if(h.indexOf("workers.dev") === -1) return;   /* en el Orange Pi no sale */
  var d = document.getElementById("aviso-nube");
  if(!d) return;
  d.style.display = "block";
  /* y que no se pueda seguir usando por debajo */
  document.documentElement.style.overflow = "hidden";
})();
</script>

<section id="login">
  <div class="caja-login">
    <div class="marca">
      <div class="cubo" id="logo-login" title=""><img src="__LOGO__" alt=""></div>
      <div><h1>Tienda Malato</h1><p>Las tareas del día</p></div>
    </div>

    <div class="rotulo">¿En qué puesto estás?</div>
    <div class="opciones" id="op-puesto"></div>

    <div class="rotulo">¿Cuál eres?</div>
    <div class="opciones" id="op-numero"></div>

    <div id="op-pin" hidden></div>

    <div class="rotulo">Tu contraseña</div>
    <input type="password" id="clave-login" autocomplete="off" placeholder="••••"
           onkeydown="if(event.key==='Enter'){document.getElementById('btn-entrar').click()}">

    <div id="caja-clave" hidden>
      <div class="rotulo">Clave</div>
      <input type="password" id="pin-inp" autocomplete="off" placeholder="••••••••">
      <button class="entrar" id="btn-clave">Entrar</button>
      <p class="aviso-mini" id="aviso-pin"></p>
    </div>

    <button class="entrar" id="btn-entrar" disabled>Entrar</button>
    <button class="modo-prueba-link" id="btn-modo-prueba" type="button">Malato 2027</button>
    <p class="aviso-mini" id="aviso-pin"></p>
    <p class="aviso-mini">Lo que marques lo verán las demás al momento.</p>
  </div>
</section>

<div id="caja-prueba"><div class="prueba-panel"><h2>Malato 2027</h2><p>Espacio aparte para preparar 2027. Entra como una persona de Tienda o Coordinación; los cambios no se guardan en los datos reales ni en el historial.</p><label>Clave maestra</label><input id="prueba-clave" type="password" autocomplete="off" placeholder="Clave"><label>Entrar como</label><select id="prueba-persona"><option value="">Cargando personas…</option></select><div id="prueba-aviso"></div><div class="prueba-acciones"><button id="prueba-cancelar" type="button">Cancelar</button><button id="prueba-entrar" type="button">Entrar en Malato 2027</button></div></div></div>
<section id="app" hidden>
  <header>
    <div class="fila-sup">
      <div class="logo"><img src="__LOGO_VERDE__" alt=""></div>
      <div><h1 id="titulo">Tienda Malato</h1><div class="sub" id="sub"></div></div>
      <div class="quien"><b id="q-nombre">—</b><span id="q-hora"></span>
        <button id="btn-salir">Salir</button></div>
    </div>
    <div class="prog">
      <div class="txt"><span id="ptxt">0 de 0</span><span id="ppct">0 %</span></div>
      <div class="barra"><i id="pbar"></i></div>
    </div>
  </header>

  <div class="estado-sync"><span class="punto" id="punto"></span><span id="txt-sync">Conectando…</span></div>

  <div id="fallo"><b>La aplicación ha tenido un fallo</b><span></span></div>
<main>
    <div class="tabs" id="tabs"></div>
    <div id="subopciones"></div>
    <div id="cuerpo"></div>
  </main>
</section>

<footer id="pie"><span id="version"></span></footer>

<!-- D-418: la tabla de turnos de la Jefa (Propuesta A) va incrustada aquí en base64; la rellena generar-nube.py -->
<script id="turnos-a-b64" type="application/octet-stream">__TURNOS_A_B64__</script>

<!-- D-419: el Excel y los 12 PDF de nóminas para la asesoría van incrustados en base64 (los rellena
     generar-nube.py). Los usan los botones «Crear Excel» y «PDF del mes» de la pestaña «Turno» de la Jefa. -->
<script id="nominas-xlsx-b64" type="application/octet-stream">__NOMINAS_XLSX_B64__</script>
<script id="nomina-pdf-junio-b64" type="application/octet-stream">__NOMINA_JUNIO_B64__</script>
<script id="nomina-pdf-julio-b64" type="application/octet-stream">__NOMINA_JULIO_B64__</script>
<script id="nomina-pdf-agosto-b64" type="application/octet-stream">__NOMINA_AGOSTO_B64__</script>
<script id="nomina-pdf-septiembre-b64" type="application/octet-stream">__NOMINA_SEPTIEMBRE_B64__</script>
<script id="nomina-pdf-octubre-b64" type="application/octet-stream">__NOMINA_OCTUBRE_B64__</script>
<script id="nomina-pdf-enero-b64" type="application/octet-stream">__NOMINA_ENERO_B64__</script>
<script id="nomina-pdf-febrero-b64" type="application/octet-stream">__NOMINA_FEBRERO_B64__</script>
<script id="nomina-pdf-marzo-b64" type="application/octet-stream">__NOMINA_MARZO_B64__</script>
<script id="nomina-pdf-abril-b64" type="application/octet-stream">__NOMINA_ABRIL_B64__</script>
<script id="nomina-pdf-mayo-b64" type="application/octet-stream">__NOMINA_MAYO_B64__</script>
<script id="nomina-pdf-noviembre-b64" type="application/octet-stream">__NOMINA_NOVIEMBRE_B64__</script>
<script id="nomina-pdf-diciembre-b64" type="application/octet-stream">__NOMINA_DICIEMBRE_B64__</script>

<script>
const DATOS = __DATOS__;
/* D-418: la tabla semanal de la propuesta A (HTML autónomo) se abre en la pestaña «Turno» de la Jefa */
const TURNOS_A_HTML = (() => {
  try {
    const el = document.getElementById("turnos-a-b64");
    if (!el) return "";
    const bin = atob((el.textContent || "").replace(/\\s+/g, ""));
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return new TextDecoder("utf-8").decode(bytes);
  } catch (e) { return ""; }
})();
const DIAS = [["LUN","Lunes"],["MAR","Martes"],["MIE","Miércoles"],["JUE","Jueves"],
              ["VIE","Viernes"],["SAB","Sábado"],["DOM","Domingo"]];
const HOY_SEMANA = ["DOM","LUN","MAR","MIE","JUE","VIE","SAB"][new Date().getDay()];

let quien = null;          // { puesto, numero, id }
let DIA = "";              // AAAA-MM-DD de hoy, lo dice el servidor
let fechaSel = "";         // el día que se está mirando
/* D-335: cuando se abre un formulario, la pantalla salta al campo que toca */
let irACampo = "";
let saltoDeCampoHecho = false;   /* ¿se acaba de saltar a un campo? (D-339) */

function saltarAlCampo(sel){ irACampo = sel || ""; }

/* se llama al final de pinta(): si hay un campo al que ir, se pone ahí y se ve */
function aplicarIrACampo(){
  if(!irACampo) return;
  const sel = irACampo;
  irACampo = "";
  const el = document.querySelector(sel);
  if(!el) return;
  setTimeout(() => {
    try{
      el.focus({ preventScroll: true });
      el.scrollIntoView({ block: "center", behavior: "smooth" });
      if(el.tagName === "INPUT" && el.select) el.select();
      saltoDeCampoHecho = true;   /* que el salto al botón no lo pise */
      /* si el navegador no se ha movido (o se ha quedado a medias), se asegura */
      setTimeout(() => {
        try{
          const r = el.getBoundingClientRect();
          if(r.top < 0 || r.bottom > window.innerHeight) el.scrollIntoView({ block: "center" });
        }catch(e){}
      }, 350);
    }catch(e){}
  }, 40);
}
let marcas = {};           // lo que hay guardado (compartido)
let estados = {};          // estados opcionales de cada tarea
let avisos = {};           // avisos configurados por la Jefa
let avisosSonados = {};    // control local para no vibrar sin parar
let MODO_PRUEBA = false;  // sesión aislada de pruebas, sin registro
let traslados = {};        // claves con «para cuándo»
let notas = [];            // las notas: lista de {id,texto,fecha,tipo,quien,para,hecha}
/* Retirados/Caducados (D-424): lista del más viejo al más nuevo, como la
   guarda el servidor (se pinta al revés). Se carga en cargar() desde
   /api/estado. Los archivados siguen en la lista, con archivado:true. */
let retirados = [];
let retPestana = "alta";        // "alta" (formulario, por defecto) · "listado" (activos) · "reclamados"
let retEditando = "";           // id del retirado que se está editando ("" = alta nueva)
let retVolverA = "listado";     // pestaña a la que volver al cerrar la edición de un retirado
let retRecAbierto = "";         // id cuya ficha de reclamación está abierta
let retRecFecha = "", retRecHechoPor = "", retRecMotivo = "", retRecRespuesta = "", retRecPrevista = "";
let retRecAviso = "", retRecGuardando = false;
let retAQuitar = "";            // id pendiente de confirmar que se quita la reclamación
let retProducto = "", retCi = "", retCantidad = "", retMotivo = "caducado", retObs = "";
let retProveedor = "", retCoste = "";   // D-427: proveedor y coste unitario (opcionales)
let retDestino = "";            // destino elegido en el formulario ("" = ninguno)
let retFoto = "";               // foto elegida o actual (dataURL) o ""
let retFotoOriginal = "";       // la que ya tenía al entrar a editar
let retFotoQuitar = false;      // en edición: quitar la foto que ya tenía
let retVerFoto = "";            // id cuya foto se está mirando en el listado
let retAArchivar = "";          // id pendiente de confirmar el archivado
let retAviso = "";              // aviso claro del formulario (errores del servidor incluidos)
let retFiltroMotivo = "";       // "" = todos
let retFiltroDestino = "";      // "" = todos
let retGuardando = false;
let formNota = false;      // ¿está abierto el formulario de escribir una nota?
let encargos = [];         // tareas que alguien manda a otro puesto
const OPCIONES = {};       // lo elegido en cada desplegable
let textoNota = "", tipoNota = "general", paraNota = "";
let formTarea = false, textoTarea = "", puestoTarea = "tienda";
let modoTarea = "extra";   /* crear tarea: "extra" o "cascada" */
let formOfertas = false, ofertasDesde = "", ofertasHasta = "", ofertasTitulo = "";
let recuentos = {};   // el recuento del lunes, por fecha del lunes
let tahona = {};      // el pan del panadero, por fecha
let panCual = "entrada";
let panVista = "";   // dentro de «Registro de panes»: al entrar, sin elegir

/* los dos botones de arriba: Tahona y Zuaza */
function botonesPan(){
  const chulo = (q)=> panVista === q
    ? "font-weight:800;text-decoration:underline"
    : "opacity:.62";
  return `<div style="display:flex;gap:8px;margin:10px 0;flex-wrap:wrap">` +
    `<button class="btn-add-2" type="button" style="${chulo("tahona")}" ` +
    `onclick="verPanVista('tahona')">Tahona</button>` +
    `<button class="btn-add-2" type="button" style="${chulo("zuaza")}" ` +
    `onclick="verPanVista('zuaza')">Zuaza</button></div>`;
}

/* Ajustes de aviso y WhatsApp de cada proveedor. Solo Jefa. */
function bloqueAjustesProveedor(prov){
  if(quien.puesto !== "gerencia" || prestado) return "";
  const nombre = prov === "tahona" ? "Tahona" : "Zuaza";
  const cfg = proveedoresConfig[prov] || {};
  const hora = escapaTexto(cfg.hora || "14:00");
  const telefono = escapaTexto(cfg.telefono || "");
  const contacto = escapaTexto(cfg.contacto || "");
  return `<details class="prov-ajustes">
      <summary><span>⚙️ Ajustes de ${nombre}</span><small>${hora} · ${contacto}</small></summary>
      <div class="prov-ajustes-body">
        <label for="prov-hora-${prov}">Hora de aviso para hacer el pedido</label>
        <input id="prov-hora-${prov}" type="time" value="${hora}">
        <label for="prov-tel-${prov}">Teléfono WhatsApp</label>
        <input id="prov-tel-${prov}" type="tel" inputmode="tel" value="${telefono}">
        <label for="prov-nom-${prov}">Nombre de contacto</label>
        <input id="prov-nom-${prov}" type="text" value="${contacto}">
        <button class="guardar" type="button" onclick="guardarAjustesProveedor('${prov}')">Guardar ${nombre}</button>
      </div>
    </details>`;
}

async function cargarConfigProveedores(){
  try{
    const r = await fetch("/api/panes-config", { cache: "no-store" });
    if(!r.ok) return;
    const d = await r.json();
    const p = d && d.proveedores;
    if(!p) return;
    for(const k of ["zuaza", "tahona"]){
      if(!p[k]) continue;
      proveedoresConfig[k] = {
        hora: p[k].hora || proveedoresConfig[k].hora,
        telefono: String(p[k].telefono || proveedoresConfig[k].telefono).replace(/\D/g, ""),
        contacto: p[k].contacto || proveedoresConfig[k].contacto
      };
    }
  }catch(e){}
}

async function guardarAjustesProveedor(prov){
  const nombre = prov === "tahona" ? "Tahona" : "Zuaza";
  const hora = valorDe("prov-hora-" + prov, "");
  const tel = String(valorDe("prov-tel-" + prov, "") || "").replace(/\D/g, "");
  const contacto = String(valorDe("prov-nom-" + prov, "") || "").trim();
  if(!/^([01]\d|2[0-3]):[0-5]\d$/.test(hora)){
    ponerSync("error", "Hora de aviso no válida");
    return;
  }
  if(tel.length < 9 || tel.length > 15){
    ponerSync("error", "Teléfono WhatsApp no válido");
    return;
  }
  if(!contacto){ ponerSync("error", "Escribe el nombre de contacto"); return; }
  const nuevo = JSON.parse(JSON.stringify(proveedoresConfig));
  nuevo[prov] = { hora: hora, telefono: tel, contacto: contacto };
  ponerSync("trabajando", "Guardando ajustes de " + nombre + "…");
  try{
    const r = await fetch("/api/panes-config", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proveedores: nuevo })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    if(d.proveedores) proveedoresConfig = d.proveedores;
    ponerSync("ok", "Ajustes de " + nombre + " guardados");
    pinta();
  }catch(e){
    ponerSync("error", "No se pudo guardar: " + e.message);
  }
}

/* los tres botones del día, los mismos que en Zuaza */
/* el día que se puede tocar: la tienda, solo hoy */
function fechaPan(){
  return (quien && quien.puesto === "tienda") ? DIA : fechaSel;
}

function botonesDia(){
  /* la tienda no cambia de día: solo apunta el de hoy */
  if(puestoQueSeHace() === "tienda") return "";
  return '<div style="display:flex;gap:8px;margin:6px 0 10px;flex-wrap:wrap">' +
    '<button class="btn-add-2" type="button" onclick="moverFechaZuaza(-1)">día anterior</button>' +
    '<button class="btn-add-2" type="button" onclick="hoyZuaza()">hoy</button>' +
    '<button class="btn-add-2" type="button" onclick="moverFechaZuaza(1)">día siguiente</button>' +
    '<span class="pista" style="margin-left:6px">' + bonito(fechaSel) + '</span></div>';
}

function verPanVista(k){
  panVista = (k === "zuaza") ? "zuaza" : "tahona";
  pinta();
  guardaVista();
}   // qué bloque del pan se está viendo: entrada o devolución
let encargosFecha = [];   // los encargos: series con fecha
let borradosEnc = [];     // la papelera: los encargos borrados (D-333)
let ventanas = {};        // las cuatro ventanas del mes, con su día (D-359)
let INICIALES = {};       // cómo se llama cada uno: op2 -> S.A. (D-367)
let borradosVista = false;
let encHoyMenu = "";       /* «Para hoy» en el menú: elegir, resumen o detalle (D-363) */
let encTipoSel = "";        /* tipo de encargo abierto: Zuaza/Tahona/PanMalato/OTROS */
let encHoyFecha = "";      /* el día que se mira en «Para hoy» ("" = hoy) (D-381) */
let recuentoVer = "";      /* el recuento que se está mirando (D-388) */
let zuazaResumenMes = false;   /* el resumen del mes de Zuaza (D-394) */
let zuazaMes = "";             /* el mes que se está mirando */
/* D-426: el resumen de Zuaza con coste. false = tarifa del MES que se muestra
   (vigente el último día del mes); true = la última tarifa del fichero (el
   botón «Ver con costes 20XX»). Se reinicia al entrar en el resumen. */
let zuazaCosteUltima = false;
let zuaCotejo = false;         /* la pantalla de cotejar la factura (D-395) */
let zuaCotejoFecha = "";       /* la entrega que se coteja */
let zuaFactura = {};           /* lo que dice la factura: {fecha|pan: {e, d}} */
let encMoverAbierto = "";  /* qué tarea tiene abierto el «pasar a otro día» (D-391) */
let cumplimientoVer = false; /* el detalle del cumplimiento (D-393) */
let resumenVentasK = "";          /* la tarea del resumen que está abierta */
let resumenVentasDatos = null;    /* productos entregados de Cocina */
let resumenVentasCargando = false;
let resumenVentasError = "";
let resumenVentasBorrador = {};   /* clave de la tarea -> {nombre: {estado, contado}} */
let trabEditando = "";            /* id de la trabajadora que se está editando */
let trabNuevoPuesto = "";         /* puesto del alta abierta ("" = cerrada) */
let trabFormIni = "";             /* nombre que se está escribiendo en la ficha */
let trabAviso = "";
let RESUMEN_TURNO = null;         /* contratos y estimado anual leídos de Turno */
let DATOS_TURNO_BASE = null;      /* cuadrante base de Turno para calcular el estimado */
const NOMBRES_K = {};           /* el nombre de cada tarea, por su clave (D-401) */
let registroActividades = [];   /* quién hizo qué y cuándo (D-401) */
let registroVer = false;         /* la pantalla del historial (D-401) */
let llamNuevoAbierto = false;   /* el formulario de contacto nuevo (D-385) */
let llamNuevoNombre = "", llamNuevoPersona = "", llamNuevoTel = "";
let apBloque = "";        /* qué bloque de la apertura está abierto (D-372) */
let encHoyAbierto = "";   /* qué línea del resumen está abierta */
let agenda = [];          // los proveedores, con sus teléfonos
let turnoTarea = "", tipoTarea = "extra";
let copias = null, copiasCargando = false, copiasError = "";
/* la cascada que se está montando: cuando se haga esta tarea, qué nace */
let cascHijos = [];
const NOMBRE_PUESTO = { tienda: "Tienda", coordinacion: "Coordinación", gerencia: "Gerencia", asador: "Asador" };
let versionVista = -1;
let pendientes = {};       // cambios sin enviar
let tab = "", patron = (HOY_SEMANA === "DOM" ? "B" : "A");
/* el puesto del que se están haciendo las tareas, cuando no es el propio:
   "" = las mías; "tienda" / "coordinacion" = las de ese puesto */
let prestado = "";
let estadoSync = "trabajando";
const REG = {};
const ARR = {};   // pendientes sin día: clave -> {t, f, k, partes, hechasN}
const PAS = {};   // pasadas a este día
const OPC = {};   // opciones del menú de pasar
const PICK = {};  // qué menú está abierto
const ENC = {};   // tareas extra en pantalla

/* ------------------------------------------------------------------ entrar */
const PUESTOS = [["tienda","Tienda"],["coordinacion","Coordinación"]];
let selPuesto = null, selNumero = null, selAsadorId = null, selTrabajadorId = null;
let errorPin = "";
/* Los festivos que activan el Asador son los que da de alta la Jefa en la
   app del Asador (Cocina). Se piden al servidor al arrancar. */
let FESTIVOS_ASADOR = null;
let FESTIVOS_ASADOR_INFO = [];
let festivosAsadorListos = null;
function esFestivoAsador(fecha){
  const f = String(fechaBuena(fecha) || "");
  if(FESTIVOS_ASADOR) return FESTIVOS_ASADOR.indexOf(f) >= 0;
  return esFestivo(f);
}
function esDiaAsador(fecha){
  const f = String(fechaBuena(fecha) || "");
  if(!/^\d{4}-\d{2}-\d{2}$/.test(f)) return false;
  const w = semanaDe(f);
  if(w === "SAB" || w === "DOM") return true;
  return esFestivoAsador(f);
}
function esDiaAsadorHoy(){
  return esDiaAsador(new Date().toLocaleDateString("en-CA"));
}
function diaAsadorLista(fecha){
  const w = semanaDe(fecha);
  return (w === "DOM" || esFestivoAsador(fecha)) ? "domingo" : "sabado";
}
/* el último y el próximo día de Asador, para poder adelantar o completar
   trabajo cuando hoy no es sábado, domingo ni festivo */
function diaAsadorAnterior(fecha){
  let d = sumarDias(fecha, -1);
  for(let i = 0; i < 370; i++){
    if(esDiaAsador(d)) return d;
    d = sumarDias(d, -1);
  }
  return "";
}
function diaAsadorSiguiente(fecha){
  let d = sumarDias(fecha, 1);
  for(let i = 0; i < 370; i++){
    if(esDiaAsador(d)) return d;
    d = sumarDias(d, 1);
  }
  return "";
}
function avisoDiaAsadorNoActivo(){
  const prev = diaAsadorAnterior(fechaSel);
  const next = diaAsadorSiguiente(fechaSel);
  return `<div class="lista"><div class="item"><div class="cab-item" style="cursor:default"><span class="txt">` +
    `<b>Hoy no es día de Asador</b>` +
    `<span class="n">El Asador trabaja sábados, domingos y festivos. Puedes adelantar trabajo del próximo día de Asador o completar lo que quedó pendiente de otro día.</span>` +
    `</span></div>` +
    `<div style="padding:0 14px 10px;display:flex;gap:6px;flex-wrap:wrap">` +
    (prev ? `<button class="btn-add-2" type="button" onclick="fechaSel='${prev}'; pinta();">◀ ${bonito(prev)}</button>` : "") +
    (next ? `<button class="btn-add-2" type="button" onclick="fechaSel='${next}'; pinta();">${bonito(next)} ▶</button>` : "") +
    `<button class="btn-add-2" type="button" onclick="abrirSeccion('calendario')">📅 Elegir en Agenda</button>` +
    `</div></div></div>`;
}
function trabajadoresDe(puesto){
  return Object.keys(INICIALES || {})
    .filter(id => (INICIALES[id] || {}).puesto === puesto)
    .map(id => ({ id: id, ini: (INICIALES[id] || {}).ini || "", puesto: puesto,
      numero: Number((INICIALES[id] || {}).numero) || 0 }))
    .sort((a, b) => (a.numero - b.numero) || String(a.id).localeCompare(String(b.id)));
}
function asadoresLista(){ return trabajadoresDe("asador"); }
function avisarLogin(texto){
  document.querySelectorAll("#aviso-pin").forEach(a => { a.textContent = texto || ""; });
}
async function cargarFestivosAsador(){
  try{
    const r = await fetch("/api/asador/festivos", { cache: "no-store" });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d && d.ok && Array.isArray(d.festivos)){
      FESTIVOS_ASADOR_INFO = d.festivos
        .map(x => ({ f: String(x.f || ""), nombre: String(x.nombre || "") }))
        .filter(x => /^\d{4}-\d{2}-\d{2}$/.test(x.f));
      FESTIVOS_ASADOR = FESTIVOS_ASADOR_INFO.map(x => x.f);
      if(!quien) pintarLogin();
    }
  }catch(e){}
  return FESTIVOS_ASADOR;
}

/* La clave de la Jefa, una vez metida en un dispositivo, vale una semana (D-310).
   Antes se volvía a pedir a las 15:00 del mismo día. */
const DIAS_CLAVE_JEFA = 7;
function horaCierreJefa(){
  return Date.now() + DIAS_CLAVE_JEFA * 24 * 60 * 60 * 1000;
}

function gerenciaAbierta(){
  try{
    const hasta = Number(localStorage.getItem("gerencia-hasta") || 0);
    return hasta > Date.now();
  }catch(e){ return false; }
}

function recordarGerencia(abrir){
  try{
    if(abrir) localStorage.setItem("gerencia-hasta", String(horaCierreJefa()));
    else localStorage.removeItem("gerencia-hasta");
  }catch(e){}
}

function pintarLogin(){
  const c1 = document.getElementById("op-puesto"); c1.innerHTML = "";
  const listaAsadores = asadoresLista();
  const puestos = PUESTOS.map(([k, n]) => [k, n, trabajadoresDe(k).length]);
  /* El botón del Asador sale CUALQUIER día: puede querer adelantar trabajo
     del próximo día de Asador o completar lo que quedó pendiente del anterior. */
  if(listaAsadores.length){
    puestos.push(["asador", "Asador", listaAsadores.length]);
  }
  /* la Jefa NO está en la lista (entra por el logo): si el dispositivo se quedó
     con su sesión, «Salir» no puede reventar aquí (D-314) */
  const fila = puestos.find(p => p[0] === selPuesto) || null;
  if(selPuesto && !fila){ selPuesto = ""; selTrabajadorId = null; selNumero = null; selAsadorId = null; }
  puestos.forEach(([k,n])=>{
    const b = document.createElement("button");
    b.className = "op"; b.type = "button"; b.textContent = n;
    b.setAttribute("aria-pressed", k === selPuesto);
    b.addEventListener("click", ()=>{ selPuesto = k; selTrabajadorId = null; selNumero = null; selAsadorId = null; pintarLogin(); });
    c1.appendChild(b);
  });
  const c2 = document.getElementById("op-numero"); c2.innerHTML = "";
  if(!selPuesto){
    c2.innerHTML = '<span class="aviso-mini" style="margin:0">Elige primero el puesto.</span>';
  } else {
    const lista = selPuesto === "asador" ? listaAsadores : trabajadoresDe(selPuesto);
    if(!lista.length){
      c2.innerHTML = '<span class="aviso-mini" style="margin:0">No hay trabajadoras en este puesto.</span>';
    }
    /* si la persona elegida ya no está (alta/baja en otro sitio), se limpia */
    if(selTrabajadorId && !lista.some(p => p.id === selTrabajadorId)){
      selTrabajadorId = null; selNumero = null; selAsadorId = null;
    }
    lista.forEach(p => {
      const b = document.createElement("button");
      b.className = "op"; b.type = "button";
      b.textContent = p.ini || (p.puesto === "tienda" ? ("Tienda " + p.numero)
        : p.puesto === "coordinacion" ? ("Coordinación " + p.numero) : ("Asador " + p.numero));
      b.setAttribute("aria-pressed", p.id === selTrabajadorId);
      b.addEventListener("click", ()=>{ selTrabajadorId = p.id; selNumero = p.numero;
        if(selPuesto === "asador") selAsadorId = p.id; pintarLogin(); });
      c2.appendChild(b);
    });
  }
  const c3 = document.getElementById("op-pin"); c3.hidden = true; c3.innerHTML = "";
  const listo = !!selTrabajadorId;
  document.getElementById("btn-entrar").disabled = !listo;
}
document.getElementById("btn-entrar").addEventListener("click", async ()=>{
  const id = selTrabajadorId || "";
  if(!id){ avisarLogin("Elige primero quién eres."); return; }
  const clave = String((document.getElementById("clave-login") || {}).value || "").trim();
  avisarLogin("");
  try{
    const r = await fetch("api/entrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, clave: clave })
    });
    const d = await r.json();
    if(!r.ok){
      avisarLogin(d.error === "contraseña incorrecta"
        ? "Esa contraseña no es" : (d.error || "No se pudo entrar"));
      return;
    }
    /* la sesión queda abierta una semana en este dispositivo (la cookie) */
    quien = { puesto: d.puesto, numero: d.numero, id: d.id, ini: d.ini || "" };
    try { localStorage.setItem("tienda-quien", JSON.stringify(quien)); } catch(e){}
    document.getElementById("clave-login").value = "";
    entrar();
    guardaVista();
  }catch(e){
    avisarLogin("No se pudo entrar: " + e.message);
  }
});
/* ---------------------------------------------- modo prueba aislado */
async function abrirModoPrueba(){
  const caja = document.getElementById('caja-prueba');
  const sel = document.getElementById('prueba-persona');
  const av = document.getElementById('prueba-aviso');
  av.textContent = '';
  sel.innerHTML = '<option value="">Cargando personas…</option>';
  caja.classList.add('on');
  document.getElementById('prueba-clave').value = '';
  try{
    const r = await fetch('api/trabajadores', {cache:'no-store'});
    const d = await r.json();
    const personas = Object.entries(d.trabajadores || {})
      .filter(([id,p]) => p.puesto !== 'gerencia' && p.puesto !== 'asador')
      .map(([id,p]) => ({id, ini:p.ini || id, puesto:p.puesto}));
    sel.innerHTML = personas.length ? personas.map(p =>
      `<option value="${p.id}">${p.ini} · ${p.puesto === 'tienda' ? 'Tienda' : 'Coordinación'}</option>`).join('')
      : '<option value="">No hay personas</option>';
    document.getElementById('prueba-clave').focus();
  }catch(e){ sel.innerHTML = '<option value="">Error al cargar</option>'; }
}
async function entrarModoPrueba(){
  const clave = document.getElementById('prueba-clave').value;
  const id = document.getElementById('prueba-persona').value;
  const av = document.getElementById('prueba-aviso');
  if(!clave || !id){ av.textContent = 'Pon la clave y elige una persona.'; return; }
  document.getElementById('prueba-entrar').disabled = true;
  try{
    const r = await fetch('api/entrar', {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({prueba:clave,id:id})});
    const d = await r.json();
    if(!r.ok){ av.textContent = d.error || 'No se pudo entrar'; return; }
    MODO_PRUEBA = true;
    quien = {puesto:d.puesto,numero:d.numero,id:d.id,ini:d.ini||'',prueba:true};
    try{ localStorage.removeItem('tienda-quien'); }catch(e){}
    document.getElementById('caja-prueba').classList.remove('on');
    document.getElementById('prueba-clave').value = '';
    entrar();
    guardaVista();
  }catch(e){ av.textContent = 'Sin conexión.'; }
  finally{ document.getElementById('prueba-entrar').disabled = false; }
}
document.getElementById('btn-modo-prueba').addEventListener('click', abrirModoPrueba);
document.getElementById('prueba-cancelar').addEventListener('click', ()=>document.getElementById('caja-prueba').classList.remove('on'));
document.getElementById('prueba-entrar').addEventListener('click', entrarModoPrueba);
document.getElementById('prueba-clave').addEventListener('keydown', e=>{if(e.key==='Enter'){e.preventDefault();entrarModoPrueba();}});
document.getElementById('caja-prueba').addEventListener('click', e=>{if(e.target.id==='caja-prueba')e.currentTarget.classList.remove('on');});

/* ---------------------------------------------- la puerta escondida del logo */
document.getElementById("logo-login").addEventListener("click", ()=>{
  /* si ya se metió la clave y no ha pasado la semana, no se vuelve a pedir */
  if(gerenciaAbierta()){
    quien = { puesto: "gerencia", numero: 1, id: "ge1" };
    try { localStorage.setItem("tienda-quien", JSON.stringify(quien)); } catch(e){}
    entrar();
    return;
  }
  const caja = document.getElementById("caja-clave");
  caja.hidden = !caja.hidden;
  if(!caja.hidden){
    const i = document.getElementById("pin-inp");
    i.value = ""; document.getElementById("aviso-pin").textContent = "";
    i.focus();
  }
});

document.getElementById("btn-clave").addEventListener("click", async ()=>{
  const pin = document.getElementById("pin-inp").value;
  const aviso = document.getElementById("aviso-pin");
  aviso.textContent = "";
  document.getElementById("btn-clave").disabled = true;
  try{
    const r = await fetch("/api/entrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin: pin })
    });
    const d = await r.json();
    if(!d.ok){
      aviso.textContent = "Esa clave no es.";
      document.getElementById("btn-clave").disabled = false;
      return;
    }
  }catch(e){
    aviso.textContent = "Sin conexión. Inténtalo otra vez.";
    document.getElementById("btn-clave").disabled = false;
    return;
  }
  document.getElementById("btn-clave").disabled = false;
  document.getElementById("caja-clave").hidden = true;
  recordarGerencia(true);
  quien = { puesto: "gerencia", numero: 1, id: "ge1" };
  try { localStorage.setItem("tienda-quien", JSON.stringify(quien)); } catch(e){}
  entrar();
});

document.getElementById("pin-inp").addEventListener("keydown", e=>{
  if(e.key === "Enter"){ e.preventDefault(); document.getElementById("btn-clave").click(); }
});
document.getElementById("btn-salir").addEventListener("click", async ()=>{
  /* sin reloj: el turno lo pone la plantilla */
  try { await fetch("api/salir", { method: "POST" }); } catch(e){}
  if(quien && quien.puesto === "gerencia") recordarGerencia(false);
  try { localStorage.removeItem("tienda-quien"); } catch(e){}
  MODO_PRUEBA = false;
  const bp = document.getElementById("banda-prueba"); if(bp) bp.hidden = true;
  quien = null; document.getElementById("app").hidden = true;
  document.getElementById("login").hidden = false; pintarLogin();
});

/* ------------------------------------------------------------------ sincronizar */
/* un aviso que se ve siempre, arriba, cuando algo se guarda */
function toast(texto, malo){
  let caja = document.getElementById("toast");
  if(!caja){
    caja = document.createElement("div");
    caja.id = "toast";
    document.body.appendChild(caja);
  }
  caja.className = "toast" + (malo ? " malo" : "");
  caja.textContent = (malo ? "⚠ " : "✓ ") + texto;
  caja.style.display = "block";
  clearTimeout(toast.tiempo);
  toast.tiempo = setTimeout(()=>{ caja.style.display = "none"; }, 2600);
}

function ponerSync(estado, texto){
  estadoSync = estado;
  const p = document.getElementById("punto");
  if(p){ p.className = "punto " + estado; }
  const tx = document.getElementById("txt-sync");
  if(tx){ tx.textContent = texto; }
  /* todo lo que se guarda avisa, y se ve: no hay que adivinar si guardó */
  if(estado === "ok" || estado === "error") toast(texto, estado === "error");
}

async function cargar(){
  try{
    const r = await fetch("/api/estado", { cache: "no-store" });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d.dia) DIA = d.dia;
    /* D-425: el día de la app manda para la tarifa del pan de Zuaza */
    actualizarPreciosPanZuaza();
    actualizarPreciosPanTahona();
    if(!fechaSel) fechaSel = DIA;   /* si nadie ha elegido día, hoy (si no, la cabecera sale vacía) */
    if(d.version >= versionVista){
      marcas = d.marcas || {};
      estados = d.estados || {};
      avisos = d.avisos || {};
      traslados = d.traslados || {};
      notas = Array.isArray(d.notas) ? d.notas : [];
      retirados = Array.isArray(d.retirados) ? d.retirados : [];
      encargos = d.encargos || [];
      recuentos = d.recuentos || {};
      tahona = d.tahona || {};
      encargosFecha = d.encargosFecha || [];
      borradosEnc = d.borrados || [];
      ventanas = d.ventanas || {};
      registroActividades = d.registro || [];
      proveedores = d.proveedores || [];
      cascadas = d.cascadas || {};
      zuaza = d.zuaza || {};
      plantilla = d.plantilla || {};
      aplicarPlantilla();
      versionVista = d.version;
    }
    ponerSync("ok", "Al día · se guarda en la nube");
    return true;
  }catch(e){
    ponerSync("error", "Sin conexión · se guardará al volver");
    return false;
  }
}

let temporizador = null;
function programarEnvio(){
  if(temporizador) clearTimeout(temporizador);
  temporizador = setTimeout(enviar, 700);
}

async function enviar(){
  const cambios = pendientes;
  pendientes = {};
  if(!Object.keys(cambios).length) return;
  ponerSync("trabajando", "Guardando…");
  try{
    const r = await fetch("/api/marcas", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, cambios: cambios })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(typeof d.version === "number") versionVista = d.version;
    ponerSync("ok", "Guardado");
  }catch(e){
    // no se pierde: vuelve a la cola
    Object.assign(pendientes, cambios);
    ponerSync("error", "No se pudo guardar · se reintenta");
    setTimeout(enviar, 4000);
  }
}

/* vuelve a preguntar cada 5 s, para ver lo que marcan las demás */
setInterval(async ()=>{
  if(!quien) return;
  if(Object.keys(pendientes).length) return;
  const antes = versionVista;
  await cargar();
  if(versionVista !== antes) pinta();
}, 5000);

/* ------------------------------------------------------------------ fechas */
/* Una fecha que no vale rompe todo lo que venga detrás: el cálculo del
   turno acaba leyendo de undefined y la aplicación se cae. */
function fechaBuena(f){
  return /^\\d{4}-\\d{2}-\\d{2}$/.test(String(f || "")) ? String(f) : DIA;
}

function semanaDe(f){                     // "2026-10-22" -> "JUE"
  f = fechaBuena(f);
  const [a, m, d] = f.split("-").map(Number);
  return ["DOM","LUN","MAR","MIE","JUE","VIE","SAB"][new Date(a, m - 1, d).getDay()];
}
function sumarDias(f, n){
  f = fechaBuena(f);
  const [a, m, d] = f.split("-").map(Number);
  const x = new Date(a, m - 1, d);
  x.setDate(x.getDate() + n);
  return x.toLocaleDateString("en-CA");
}
function bonito(f){
  f = fechaBuena(f);
  const [a, m, d] = f.split("-").map(Number);
  return d + " de " + ["enero","febrero","marzo","abril","mayo","junio","julio",
    "agosto","septiembre","octubre","noviembre","diciembre"][m - 1];
}

/* ------------------------------------------------------------------ claves
   La marca va al puesto de LA LISTA que se está haciendo, no al puesto de
   quien está delante: si la Jefa hace las tareas de coordinación, el tick
   tiene que aparecer en la lista de coordinación; si coordinación hace las
   de tienda, en la de tienda. Quién lo hizo se guarda aparte (`q`). */
function puestoQueSeHace(){ return prestado || (quien && quien.puesto) || ""; }
function prefijoPuesto(){ const p = puestoQueSeHace(); return p === "tienda" ? "op" : p === "asador" ? "as" : "co"; }
function claveEn(f, k){ return f + "|" + prefijoPuesto() + "|" + k; }
function hechaEn(f, k){ return !!marcas[claveEn(f, k)]; }
function clave(k){ return claveEn(fechaSel, k); }
function hecha(k){ return !!marcas[clave(k)]; }
function hechaRolEn(f, rol, k){ return !!marcas[f + "|" + rol + "|" + k]; }
function tocarEn(f, k, valor){
  const c = claveEn(f, k);
  if(valor){ marcas[c] = { q: quien.id, h: new Date().toLocaleTimeString("es-ES",
              { hour:"2-digit", minute:"2-digit" }) }; delete estados[c]; }
  else { delete marcas[c]; }
  pendientes[c] = !!valor;
  pinta();
  programarEnvio();
}

/* ---------------------------------------------------- estados de tarea
   La marca sigue siendo la verdad para «hecha». Los estados son opcionales:
   en curso, bloqueada y no aplica. El clic rápido no cambia. */
const TEXTO_ESTADO = { pendiente:'Pendiente', encurso:'En curso',
                       hecha:'Hecha', bloqueada:'Bloqueada', noaplica:'No aplica' };
function estadoDe(k){
  if(hecha(k)) return 'hecha';
  const e = estados[clave(k)];
  return e && TEXTO_ESTADO[e.estado] ? e.estado : 'pendiente';
}
function motivoEstado(k){
  const e = estados[clave(k)];
  return e && e.motivo ? e.motivo : '';
}
async function enviarEstadoTarea(cambiosEstado, cambiosAviso){
  try{
    const r = await fetch('/api/tarea-estado', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ quien: quien.id, estados: cambiosEstado || {}, avisos: cambiosAviso || {} })
    });
    const d = await r.json().catch(()=>({}));
    if(d && d.ok){
      estados = d.estados || estados;
      avisos = d.avisos || avisos;
      if(typeof d.version === 'number') versionVista = d.version;
    }
  }catch(e){ ponerSync('error', 'No se pudo guardar el estado'); }
}
async function cambiarEstado(k, valor){
  const c = clave(k);
  if(valor === 'hecha'){
    delete estados[c];
    if(!hecha(k)) tocar(k, true); else pinta();
    await enviarEstadoTarea({[c]: null}, {});
    return;
  }
  if(valor === 'pendiente'){
    delete estados[c];
    if(hecha(k)) tocar(k, false); else pinta();
    await enviarEstadoTarea({[c]: null}, {});
    return;
  }
  let motivo = '';
  if(valor === 'bloqueada' || valor === 'noaplica'){
    motivo = prompt(valor === 'bloqueada'
      ? '¿Por qué está bloqueada? (producto, máquina, personal...)'
      : '¿Por qué no aplica hoy?', motivoEstado(k)) || '';
    if(!motivo.trim()){ toast('Hace falta un motivo', true); pinta(); return; }
  }
  if(hecha(k)) tocar(k, false);
  estados[c] = { estado: valor, motivo, q: quien.id,
                 h: new Date().toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'}) };
  pinta();
  await enviarEstadoTarea({[c]: estados[c]}, {});
}
async function configurarAviso(k){
  const c = clave(k);
  const actual = avisos[c];
  const hora = prompt('Hora límite (HH:MM). Déjalo vacío para quitar el aviso:',
                      (actual && actual.hora) || '');
  if(hora === null) return;
  if(!hora.trim()){
    delete avisos[c];
    await enviarEstadoTarea({}, {[c]: null});
    pinta();
    toast('Aviso quitado');
    return;
  }
  if(!/^\d{2}:\d{2}$/.test(hora.trim())){
    toast('Hora no válida. Usa HH:MM', true); return;
  }
  const repetir = prompt('¿Cada cuántos minutos debe repetir? (1 a 60)',
                         String((actual && actual.repetir) || 5));
  if(repetir === null) return;
  const min = Number(repetir);
  if(!Number.isFinite(min) || min < 1 || min > 60){
    toast('Periodicidad no válida. Usa de 1 a 60 minutos.', true); return;
  }
  avisos[c] = { hora: hora.trim(), repetir: Math.round(min), activo: true, q: quien.id };
  await enviarEstadoTarea({}, {[c]: avisos[c]});
  pinta();
  toast('Aviso: ' + hora.trim() + ' · cada ' + Math.round(min) + ' min');
}
function mostrarAvisoCritico(c, k){
  if(document.getElementById('aviso-critico')) return;
  const div = document.createElement('div');
  div.id = 'aviso-critico';
  div.innerHTML = `<b>⏰ Tarea pendiente</b>` +
    `<span>${(NOMBRES_K[k] || k)}</span>` +
    `<div><button type="button" data-aviso-hecha>Hecha</button>` +
    `<button type="button" data-aviso-visto>Visto</button></div>`;
  document.body.appendChild(div);
  div.querySelector('[data-aviso-visto]').addEventListener('click', ()=>{ div.remove(); });
  div.querySelector('[data-aviso-hecha]').addEventListener('click', ()=>{
    div.remove(); tocar(k, true);
  });
}
function comprobarAvisos(){
  if(!quien || !Object.keys(avisos).length) return;
  const ahora = new Date().toLocaleTimeString('es-ES',{hour:'2-digit',minute:'2-digit'});
  for(const c of Object.keys(avisos)){
    const a = avisos[c];
    if(!a || !a.activo || !a.hora) continue;
    const trozos = String(c).split('|');
    if(trozos[0] !== DIA) continue;
    const k = trozos.slice(2).join('|');
    if(marcas[c]) continue;
    const e = estados[c];
    if(e && (e.estado === 'noaplica' || e.estado === 'bloqueada')) continue;
    if(ahora < a.hora) continue;
    const ultimo = avisosSonados[c] || 0;
    if(Date.now() - ultimo < Math.max(1, Number(a.repetir) || 5) * 60000) continue;
    avisosSonados[c] = Date.now();
    if(navigator.vibrate) navigator.vibrate([300,150,300]);
    mostrarAvisoCritico(c, k);
  }
}
setInterval(comprobarAvisos, 20000);
/* ---------------------------------------------------------- LAS CASCADAS
   Una tarea que, al hacerse, hace nacer la siguiente.
   El hijo NO EXISTE hasta que el padre se hace. */
let cascadas = {};
const TXTENC = {};        /* id del encargo -> su texto, para lanzar la cascada */

async function lanzarCascada(tarea, fecha){
  if(!tarea) return;
  try{
    const r = await fetch("/api/cascada-lanzar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, tarea: tarea, fecha: fecha || fechaSel })
    });
    if(!r.ok) return;
    const d = await r.json();
    if(d.encargos) encargos = d.encargos;
    const nacidos = d.nacidos || [];
    if(nacidos.length){
      ponerSync("ok", "Ha nacido: " + nacidos.map(x => x.t).join(" · "));
      pinta();
    }
  }catch(e){ /* si falla, no se rompe la tarea que sí se marcó */ }
}

/* dejar constancia de quién hace cada actividad, con día y hora (D-401) */
function apuntarEnRegistro(k, hecho, tarea){
  if(MODO_PRUEBA) return;
  try{
    fetch("/api/registro", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fecha: fechaSel, clave: k, tarea: tarea || k,
                             puesto: quien.puesto, hecho: hecho, quien: quien.id })
    }).then(r => r.ok ? r.json() : null).then(d => {
      if(d && d.ok) registroActividades = d.registro || registroActividades;
    }).catch(() => {});
  }catch(e){}
}

function tocar(k, valor){
  /* ¿de qué tarea es esta casilla? las partes se llaman «k.0», «k.1»… */
  let claveTarea = k, t = REG[k];
  if(!t && k.indexOf(".") > 0){
    claveTarea = k.slice(0, k.indexOf("."));
    t = REG[claveTarea];
  }
  const partes = (t && t.partes) || [];
  const enteraHecha = () => !t ? false
    : (partes.length ? partes.every((_, j) => hecha(claveTarea + "." + j))
                     : hecha(claveTarea));
  /* cómo estaba ANTES de este toque, para lanzar la cascada sólo al acabar */
  const antes = enteraHecha();
  tocarEn(fechaSel, k, valor);
  /* si se marca hecha desde el clic rápido, el estado opcional deja de valer */
  if(valor && estados[claveTarea]){
    delete estados[claveTarea];
    enviarEstadoTarea({[claveTarea]: null}, {});
  }
  apuntarEnRegistro(k, valor !== false, (t && t.t) || NOMBRES_K[k] || "");
  /* si esta tarea tiene cascada y se acaba de terminar, nacen las siguientes.
     Vale también para las tareas con partes: cuando cae la última (D-313). */
  if(valor && t && !antes && enteraHecha()) lanzarCascada(t.t, fechaSel);
  /* hay tareas que, al hacerse, mandan un encargo a otro puesto */
  if(valor && t && t.avisa === "bolleria"){
    mandarEncargo({
      t: "Etiquetar la bollería a granel",
      p: "gerencia",
      diario: true,
      clave: "bolleria:" + fechaSel,
      que: OPCIONES[k] || OPCIONES[claveTarea] || ""
    });
  }
}

async function mandarEncargo(c){
  ponerSync("trabajando", "Pasando el encargo…");
  try{
    const r = await fetch("/api/encargo", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(Object.assign({ quien: quien.id, f: DIA }, c))
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d.encargos) encargos = d.encargos;
    ponerSync("ok", "Encargo pasado");
    pinta();
  }catch(e){ ponerSync("error", "No se pudo pasar el encargo"); }
}

async function encargoHecho(id, deshacer){
  /* al tachar una llamada se abre su casilla de respuesta (D-341) */
  if(!deshacer){
    const e = (encargos || []).find(x => String(x.id) === String(id));
    if(e && e.tipo === "llamada" && !String(e.respuesta || "").trim()) respAbierta = String(id);
  }
  ponerSync("trabajando", deshacer ? "Deshaciendo…" : "Marcando…");
  try{
    const r = await fetch("/api/encargo-hecho", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, quien: quien.id, deshacer: !!deshacer })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d.encargos) encargos = d.encargos;
    ponerSync("ok", "Hecho");
    pinta();
    /* si esta tarea extra tiene cascada y se acaba de hacer, nacen las siguientes */
    if(!deshacer && TXTENC[id]) lanzarCascada(TXTENC[id], DIA);
  }catch(e){ ponerSync("error", "No se pudo marcar"); }
}

async function encargoBorrar(id){
  ponerSync("trabajando", "Borrando el encargo…");
  try{
    const r = await fetch("/api/encargo-borrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d.encargos) encargos = d.encargos;
    ponerSync("ok", "Encargo borrado");
    pinta();
  }catch(e){ ponerSync("error", "No se pudo borrar"); }
}

/* Los encargos de un puesto: los de ese día, y los que son «hasta que se haga». */
async function moverEncargo(id, f){
  ponerSync("trabajando", "Pasando la tarea…");
  try{
    const r = await fetch("/api/encargo-mover", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, f: f })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    if(d.encargos) encargos = d.encargos;
    ponerSync("ok", "Pasada al " + bonito(f));
  }catch(e){
    ponerSync("error", "No se pudo pasar");
  }
  pinta();
}

function bloqueEncargos(puesto, fecha, turno, titulo){
  /* el turno NO esconde la tarea: se ve en las dos pestañas y el turno va escrito.
     Esconderla seria peor que repetirla. */
  const lista = (encargos || []).filter(e => !e.hecho && (e.p === puesto || e.p === "todos") &&
    (e.diario || e.f === fecha));
  if(!lista.length) return "";
  let html = "";
  lista.forEach((e, i)=>{
    const k = "enc" + i;
    ENC[k] = e;
    const que = e.que ? `<span class="n">${e.que}</span>` : "";
    const cuando = e.diario ? "hasta que se haga · sale todos los días"
                            : (e.f ? "para el " + bonito(e.f) : "");
    const turnoTxt = e.turno === "tarde" ? " · por la tarde"
                   : e.turno === "manana" ? " · por la mañana" : "";
    const de = "la puso " + nombreDe(e.q) + (e.h ? " · " + e.h : "") + turnoTxt;
    const urgente = e.tipo === "urgente" || e.urgente === true;
    const arreglo = e.tipo === "arreglar";
    const etiqueta = urgente ? `<span class="tag urgente">URGENTE</span>`
                   : arreglo ? `<span class="tag arreglar">PARA ARREGLAR</span>` : "";
    /* se puede pasar a otro día, igual que las del día */
    const mover = `<div class="pasarlo"><span class="pista">Si no da tiempo:</span>` +
      `<input type="date" class="inp-enc" data-enc="${e.id}" min="${DIA}"` +
      ` onchange="if(this.value) moverEncargo(this.dataset.enc, this.value)"` +
      ` title="Pasarlo a otro día"></div>`;
    const borrar = (quien.puesto === "gerencia")
      ? `<div class="pasarlo"><button class="btn-borrar" data-borrar-enc="${e.id}">Borrar</button></div>`
      : "";
    html += `<div class="item ${urgente ? "es-urgente" : ""}${arreglo ? " es-arreglar" : ""} es-extra" data-k="${k}">
        <div class="cab-item" onclick="encargoHecho('${e.id}')"><span class="caja"></span>
        <span class="txt"><b>${e.t}</b>${etiqueta}${que}
        <span class="extra-de">${de}</span></span></div>${mover}${borrar}</div>`;
  });
  return html;
}

/* Lo de cada día que se quedó sin hacer y NO tiene destino: va a SIN HACER.
   La rutina y el «antes de irse» NO se arrastran nunca. */
/* El día en que se empezó a usar de verdad. Antes de esa fecha no se mira
   hacia atrás: lo de antes fueron pruebas y aparecía como «sin hacer». */
const ARRANQUE = "2026-10-26";
const DIAS_ATRAS = 7;

function tablaDia(){
  /* OJO: el puesto de la LISTA que se está haciendo, no el de quien está
     delante. Si la Jefa o coordinación hacen de Tienda, «SIN HACER» tiene
     que salir de la tabla de tienda y no de la de coordinación (D-415):
     antes salían tareas de coordinación con claves md/td de tienda y se
     tachaba otra tarea distinta. */
  if(puestoQueSeHace() === "tienda"){
    return (tab && DATOS.tienda[tab] && DATOS.tienda[tab].porDia) || null;
  }
  return DATOS.coordinacion.dia.porDia;
}

function sinDia(pre){
  const salida = [];
  const tabla = tablaDia();
  if(!tabla) return salida;
  for(let i = 1; i <= DIAS_ATRAS; i++){
    const f = sumarDias(fechaSel, -i);
    if(f < ARRANQUE) continue;          // lo de antes del arranque no cuenta
    const lista = tabla[semanaDe(f)] || [];
    lista.forEach((t, idx)=>{
      if(t.aviso) return;
      const k = pre + idx;
      const ck = claveEn(f, k);
      if(traslados[ck]) return;            // ya tiene destino
      const partes = t.partes || [];
      const hn = partes.filter((_, j) => hechaEn(f, k + "." + j)).length;
      if(partes.length ? hn === partes.length : hechaEn(f, k)) return;  // ya está hecha
      salida.push({ t: t, f: f, k: k, partes: partes, hechasN: hn });
    });
  }
  return salida;
}

/* Las que se pasaron a la fecha que se está mirando. */
function pasadasA(){
  const salida = [];
  const tabla = tablaDia();
  if(!tabla) return salida;
  for(const ck in traslados){
    const tr = traslados[ck];
    if(!tr || !tr.f || tr.f !== fechaSel) continue;
    const trozos = ck.split("|");
    const f = trozos[0], k = trozos[2];
    if(!k) continue;
    const lista = tabla[semanaDe(f)] || [];
    const idx = parseInt(String(k).replace(/^[a-z]+/, ""), 10);
    const t = lista[idx];
    if(!t || t.aviso) continue;
    /* igual que en tablaDia(): manda el puesto de la lista que se hace */
    const tabOrigen = puestoQueSeHace() === "tienda" ? (k[0] === "m" ? "manana" : "tarde") : "dia";
    const tabDestino = tr.t || tabOrigen;
    if(tabDestino !== tab) continue;
    const partes = t.partes || [];
    const hn = partes.filter((_, j) => hechaEn(f, k + "." + j)).length;
    /* con partes, la tarea está hecha cuando están todas (no cuando está
       marcada la clave madre, que no se usa en ese caso) */
    if(partes.length ? hn === partes.length : hechaEn(f, k)) continue;
    salida.push({ t: t, f: f, k: k, partes: partes, hechasN: hn });
  }
  return salida;
}

/* ------------------------------------------------------------------ pintar */
/* ---------------------------------------------------------- desplegar bloques
   Un bloque enseña solo su título y cómo va. Se abre al tocarlo.
   Cuando está completo se cierra solo y lo dice. */
let PLEGADOS = {};      /* clave del bloque -> true si está cerrado */

function claveBloque(pre, titulo){
  return pre + "|" + titulo;
}

function plegar(clave){
  /* OJO: sin apuntar, el bloque está CERRADO (ver `bloque`). Así que el
     primer toque tiene que ponerlo a false (abierto). Antes se hacía
     !PLEGADOS[clave], y como estaba sin apuntar, el primer toque lo dejaba
     cerrado: parecía que no respondía. */
  const cerrado = (PLEGADOS[clave] === undefined) ? true : PLEGADOS[clave];
  PLEGADOS[clave] = !cerrado;
  pinta();
}

/* cuántas van hechas de este bloque */
/* llevar la vista a un bloque, sin volver a pintar (D-373) */
/* ---------------------------------------------------------------
   LA MISMA VISTA PARA APERTURA, DÍA Y CIERRE (D-377)
   Una lista de botones numerados (naranja / verde) y, al entrar en uno,
   el título arriba y sus tareas. Todo lo que hay que tickear, a la vista.
   --------------------------------------------------------------- */
let bloquesAbierto = {};   /* qué bloque está abierto en cada pantalla */

function vistaBloques(lista, idVista){
  const dentro = lista[Number(bloquesAbierto[idVista] || 0)];
  const abierto = bloquesAbierto[idVista] !== undefined && bloquesAbierto[idVista] !== ""
                && dentro;
  if(abierto){
    const pre = dentro.pre;
    let html = `<div class="nueva-nota fila-tarea">` +
      `<button class="btn-add-2" type="button" ` +
      `onclick="bloquesAbierto['${idVista}']=''; pinta()">◀ Los bloques</button></div>`;
    const titulo = String(dentro.sec || "").replace(/^BLOQUE [0-9]+ · /, "");
    html += bloque((Number(bloquesAbierto[idVista]) + 1) + " · " + titulo,
                   dentro.tareas, pre, "", true,
                   `bloquesAbierto['${idVista}']=''; pinta()`);
    return { html: html, abierto: true };
  }
  let html = `<div class="ap-lista">`;
  lista.forEach((b, bi)=>{
    const cuenta = cuentaBloque(b.tareas, b.pre);
    const completo = cuenta.tot > 0 && cuenta.hec === cuenta.tot;
    const titulo = String(b.sec || "").replace(/^BLOQUE [0-9]+ · /, "");
    html += `<button class="ap-fila${completo ? " hecho" : ""}" type="button" ` +
      `onclick="bloquesAbierto['${idVista}']='${bi}'; pinta()">` +
      `<span class="ap-num">${bi + 1}</span>` +
      `<span class="ap-texto">` +
      `<span class="ap-nombre">${titulo}</span>` +
      `<span class="ap-cuenta">${completo ? "✓ completo" : cuenta.hec + " de " + cuenta.tot}</span>` +
      `</span></button>`;
  });
  return { html: html + `</div>`, abierto: false };
}

function irABloque(id){
  const d = document.getElementById(id);
  if(!d) return;
  window.scrollTo({ top: d.getBoundingClientRect().top + window.scrollY - 8, behavior: "smooth" });
}

function cuentaBloque(tareas, pre){
  let tot = 0, hec = 0;
  (tareas || []).forEach((t, i)=>{
    if(t.aviso) return;
    const k = pre + i, partes = t.partes || [];
    if(partes.length){
      tot += partes.length;
      partes.forEach((_, j)=>{ if(hecha(k + "." + j)) hec++; });
    } else {
      tot += 1;
      if(hecha(k)) hec++;
    }
  });
  return { tot: tot, hec: hec };
}

function bloque(titulo, tareas, pre, extra, abierto, accion){
  if(!tareas || !tareas.length) return extra || "";
  const cuenta = cuentaBloque(tareas, pre);
  const completo = cuenta.tot > 0 && cuenta.hec === cuenta.tot;
  const claveB = claveBloque(pre, titulo);
  /* por defecto, cerrados; pero si se pide abierto (la apertura), a la vista */
  const cerrado = abierto ? false
    : ((PLEGADOS[claveB] === undefined) ? true : PLEGADOS[claveB]);
  const pendientes = Math.max(0, cuenta.tot - cuenta.hec);
  const comoVa = completo
    ? `<small class="bloque-ok">✓ completo</small>`
    : `<small>${cuenta.hec} de ${cuenta.tot} hechas · ${pendientes} ${pendientes === 1 ? "pendiente" : "pendientes"}</small>`;
  const alPulsar = accion || `plegar('${claveB}')`;
  let html = `<h2 class="bloque plega${completo ? " hecho" : ""}" ` +
    `onclick="${alPulsar}">` +
    `<span class="flecha">${cerrado ? "▸" : "▾"}</span>` +
    `<span class="bloque-tit">${titulo}</span>${comoVa}</h2>`;
  /* Se pinta todo y, si está cerrado, se corta por la marca.
     Antes solo se saltaba la cabecera y las tareas salían igual. */
  const MARCA = "\u00A7CORTE\u00A7";
  html += cerrado ? MARCA : `<div class="lista">`;
  tareas.forEach((t, i)=>{
    if(t.aviso){ html += `<div class="aviso-item">${t.aviso}</div>`; return; }
      if(t.__fuera) return;   /* esta tarea se pinta aparte (D-411) */
    const k = pre + i; REG[k] = t; NOMBRES_K[k] = String(t.t || '');
    /* el Recuento Asador: la tarea abre la pantalla del recuento (D-302) */
    if(t.recuento){ html += filaRecuento(k, t); return; }
    /* el resumen total de ventas: abre los entregados de Cocina */
    if(t.resumen){ html += filaResumenVentas(k, t); return; }
    const partes = t.partes || [];
    const hp = partes.filter((_, j) => hecha(k + "." + j)).length;
    const abierta = hecha("ab:" + k);
    const completa = partes.length ? hp === partes.length : hecha(k);
    const parcial = partes.length && hp > 0 && hp < partes.length;
    let sub = "";
    if(partes.length){
      sub = `<div class="partes">` + partes.map((p, j)=>
        `<div class="parte ${hecha(k+"."+j)?"hecha":""}" data-parte="${k+"."+j}">
           <span class="pc"></span><span>${p}</span></div>`).join("");
      if(t.producto){
        sub += `<div class="producto"><span>Con qué producto:</span><select>` +
          (DATOS.tienda.productos || []).map(x=>`<option>${x}</option>`).join("") +
          `</select></div>`;
      }
      sub += `</div>`;
    }
    /* desplegable de opciones: el tipo de bollería, por ejemplo */
    if(t.opciones && t.opciones.length){
      sub += `<div class="producto"><span>¿Cuál?</span>` +
        `<select data-opciones="${k}"><option value="">— elige —</option>` +
        t.opciones.map(x=>`<option>${x}</option>`).join("") + `</select></div>`;
    }
    const m = marcas[clave(k)];
    const quienMarco = (m && m.q) ? `<span class="quien-marco">${nombreDe(m.q)} · ${m.h||""}</span>` : "";
    const tag = partes.length ? `<span class="tag">${hp} / ${partes.length} partes</span>` : "";
    const ultima = t.ultima ? ultimaVezDe(k) : "";
    const n = (t.n ? `<span class="n">${t.n}</span>` : "") +
      (t.ultima ? `<span class="n">${ultima
        ? "No se hace desde el " + ddmm(ultima)
        : "No se ha hecho nunca"}</span>` : "");
    const est = estadoDe(k);
    const motivo = motivoEstado(k);
    const estadoHtml = `<span class="estado-linea">` +
      `<select class="estado-sel e-${est}" data-estado="${k}" onclick="event.stopPropagation()" aria-label="Estado de la tarea">` +
      ['pendiente','encurso','hecha','bloqueada','noaplica'].map(x=>`<option value="${x}"${x===est?' selected':''}>${TEXTO_ESTADO[x]}</option>`).join('') +
      `</select>` +
      (quien.puesto === 'gerencia'
        ? `<button class="aviso-btn${avisos[clave(k)]?' activo':''}" type="button" data-aviso="${k}" onclick="event.stopPropagation()" title="Aviso de tarea pendiente">⏰${avisos[clave(k)]?' '+avisos[clave(k)].hora+' · '+avisos[clave(k)].repetir+'m':''}</button>`
        : '') +
      `</span>`;
    html += `<div class="item ${completa?"hecha":""} ${abierta?"abierta":""} estado-${est}${partes.length?" con-partes":""}" data-k="${k}">
        <div class="cab-item"><span class="caja ${parcial?"parcial":""}"></span>
        <span class="txt"><b>${t.t}</b>${tag}${n}${quienMarco}${estadoHtml}` +
        `${motivo?`<span class="motivo-estado">${motivo}</span>`:''}</span></div>${sub}` +
        /* las tareas NO se editan desde aquí: solo la Jefa, en Actividades (D-402) */
        `</div>`;
  });
  /* si el bloque está cerrado, se corta por la marca: solo queda el título */
  if(cerrado){
    const i = html.indexOf(MARCA);
    if(i >= 0) html = html.slice(0, i);
    return html;
  }
  return html + "</div>";
}

/* El bloque de lo que se quedó sin hacer, con el día del que viene. */
/* LO QUE VIENE · tareas extra de días futuros.
   Es un bloque CERRADO: solo se mira. No se marca y no se mezcla con lo de hoy,
   para que la pantalla del día siga pudiendo terminarse. */
function bloqueViene(desde, dias){
  dias = dias || 21;
  const hasta = sumarDias(desde, dias);
  const fut = (encargos || [])
    .filter(e => !e.hecho && e.f && e.f > desde && e.f <= hasta)
    .sort((a, b) => a.f < b.f ? -1 : a.f > b.f ? 1 : 0);
  if(!fut.length) return "";
  let html = `<h2 class="bloque bloque-viene">Viene en los próximos días` +
    `<small>${fut.length} ${fut.length === 1 ? "tarea" : "tareas"} · solo para mirar</small></h2>` +
    `<div class="lista lista-viene">`;
  fut.forEach(e=>{
    const w = semanaDe(e.f);
    const dia = `${DIAS.find(x=>x[0]===w)[1].slice(0,3)} ${e.f.slice(8)}/${e.f.slice(5,7)}`;
    const quienVa = NOMBRE_PUESTO[e.p] || e.p;
    /* si es «hacer los pedidos con el recuento», se pincha y se ve el recuento (D-388) */
    const m = String(e.clave || "").match(/^recuento:([0-9]{4}-[0-9]{2}-[0-9]{2}):pedido$/);
    if(m){
      html += `<button class="viene-fila toca" type="button" ` +
        `onclick="recuentoVer='${m[1]}'; pinta()">` +
        `<span class="viene-dia">${dia}</span>` +
        `<span class="viene-que">${e.t} <small class="viene-ojo">👁 ver el recuento</small></span>` +
        `<span class="viene-quien">${quienVa}</span></button>`;
    } else {
      html += `<div class="viene-fila">
          <span class="viene-dia">${dia}</span>
          <span class="viene-que">${e.t}</span>
          <span class="viene-quien">${quienVa}</span></div>`;
    }
  });
  html += `</div>`;
  return html;
}

/* Las ofertas ya dadas de alta, para meterlas DENTRO del bloque «Las ofertas».
   Cada una lleva su título (que ya incluye las fechas) y el día en que toca.
   Se ordenan por fecha; si coinciden, por título. No se marcan: son un registro. */
function listaOfertas(){
  /* se ordenan por la fecha de INICIO de la oferta, que va dentro de la clave
     (ofertas:AAAA-MM-DD:prep) — no por el día en que se dio de alta. */
  const inicioDe = (e) => String(e.clave || "").split(":")[1] || String(e.f || "");
  const ofs = (encargos || [])
    .filter(e => String(e.clave || "").endsWith(":prep"))
    .sort((a, b) => inicioDe(a).localeCompare(inicioDe(b)) ||
                    String(a.t || "").localeCompare(String(b.t || "")));
  if(!ofs.length) return "";
  let html = `<div class="ofertas-hechas"><span class="ofertas-cab">` +
    `Dadas de alta · ${ofs.length}</span>`;
  ofs.forEach(e=>{
    const inicio = inicioDe(e);
    const w = semanaDe(inicio);
    html += `<div class="viene-fila">
        <span class="viene-dia">${DIAS.find(x=>x[0]===w)[1].slice(0,3)} ${inicio.slice(8)}/${inicio.slice(5,7)}</span>
        <span class="viene-que">${e.t}</span>
        <span class="viene-quien">${e.hecho ? "preparada" : "pendiente"}</span></div>`;
  });
  html += `</div>`;
  return html;
}

/* ---------------------------------------------------------- el recuento del lunes
   Lo que sobró del asador el fin de semana: es el stock inicial antes de pedir.
   Lo cuenta tienda el lunes, lo apunta coordinación, y la Jefa lo mira el jueves
   para hacer los pedidos. */
const RECUENTO_CAMPOS = [
  ["pollos", "Pollos"], ["codillos", "Codillos"],
  ["patatas", "Patatas normales"], ["bravas", "Patatas bravas"]
];

/* el lunes de la semana de una fecha */
function lunesDe(f){
  f = fechaBuena(f);
  const [a, m, d] = f.split("-").map(Number);
  const x = new Date(a, m - 1, d);
  const w = (x.getDay() + 6) % 7;          // lunes = 0
  x.setDate(x.getDate() - w);
  return x.toLocaleDateString("en-CA");
}

function ddmm(f){ return f ? f.slice(8) + "/" + f.slice(5, 7) : ""; }

/* editable: puede apuntar los números. conHistorico: enseña los lunes anteriores.
   Lo apunta tienda el lunes y no necesita visto bueno de nadie (D-300). */
function bloqueRecuento(editable, conHistorico){
  const lunes = lunesDe(fechaSel);
  const r = (recuentos || {})[lunes] || null;
  let html = `<h2 class="bloque">Recuento Asador ${ddmm(lunes)}` +
    `<small>${r ? "apuntado por " + nombreDe(r.q) + " · " + (r.h || "")
                : "sin apuntar"}</small></h2>`;
  html += `<div class="lista"><div class="recuento">`;
  RECUENTO_CAMPOS.forEach(([k, nombre])=>{
    const v = r && r[k] !== undefined ? r[k] : "";
    if(editable){
      html += `<label class="rec-campo"><span>${nombre}</span>` +
        `<input type="number" min="0" step="0.5" inputmode="decimal" ` +
        `data-rec="${k}" value="${v}"></label>`;
    } else {
      html += `<div class="rec-campo"><span>${nombre}</span>` +
        `<b>${v === "" ? "—" : v}</b></div>`;
    }
  });
  html += `</div>`;
  if(editable){
    html += `<p class="pista">Lo que ha sobrado del asador el fin de semana.` +
      ` Es el stock del que se parte para pedir.</p>` +
      `<button id="rec-guardar" class="btn-add" type="button"
        onclick="guardarRecuento()">Guardar el recuento</button>`;
  }
  html += `</div>`;

  /* el histórico, para poder pedir mirando cómo han ido los lunes anteriores */
  if(conHistorico) html += htmlHistoricoRecuentos(lunes);
  return html;
}

/* la tabla de los lunes anteriores, para mirar cómo ha ido el mes */
function htmlHistoricoRecuentos(lunes){
  const lunesTodos = Object.keys(recuentos || {}).sort().reverse().slice(0, 8);
  if(!lunesTodos.length) return "";
  let html = `<h2 class="bloque bloque-viene">Los lunes anteriores` +
    `<small>${lunesTodos.length} · de más reciente a más antiguo</small></h2>` +
    `<div class="lista lista-viene"><div class="rec-tabla">` +
    `<div class="rec-fila rec-cab"><span>Lunes</span><span>Pollos</span>` +
    `<span>Codillos</span><span>Patatas</span><span>Bravas</span></div>`;
  lunesTodos.forEach(f=>{
    const x = recuentos[f] || {};
    html += `<div class="rec-fila ${f === lunes ? "rec-hoy" : ""}">` +
      `<span>${ddmm(f)}</span><span>${x.pollos ?? "—"}</span>` +
      `<span>${x.codillos ?? "—"}</span><span>${x.patatas ?? "—"}</span>` +
      `<span>${x.bravas ?? "—"}</span></div>`;
  });
  return html + `</div></div>`;
}

/* LA TAREA DEL RECUENTO: al tocarla se abre la pantalla del recuento.
   Así no hay que tickear dos veces lo mismo (D-302). */
function filaRecuento(k, t){
  const lunes = lunesDe(fechaSel);
  const r = (recuentos || {})[lunes] || null;
  const abierta = hecha("ab:" + k);
  const hechaYa = !!r;
  const campos = RECUENTO_CAMPOS.map(([campo, nombre]) => {
    const v = r && r[campo] !== undefined ? r[campo] : "";
    return `<label class="rec-campo"><span>${nombre}</span>` +
      `<input type="number" min="0" step="0.5" inputmode="decimal" ` +
      `data-rec="${campo}" value="${v}"></label>`;
  }).join("");
  const resumen = r
    ? `apuntado a las ${r.h || ""} por ${nombreDe(r.q)}`
    : "sin apuntar ·  toca para apuntarlo";
  return `<div class="item ${hechaYa ? "hecha" : ""} ${abierta ? "abierta" : ""}" data-k="${k}">
      <div class="cab-item"><span class="caja ${hechaYa ? "hecha" : ""}"></span>
      <span class="txt"><b>${t.t}</b><span class="n">${resumen}</span>
      ${t.n ? `<span class="n">${t.n}</span>` : ""}</span></div>
      <div class="partes rec-panel">
        <div class="recuento">${campos}</div>
        <p class="pista">Lo que ha sobrado del asador el fin de semana.
          Es el stock del que se parte para pedir.</p>
        <button id="rec-guardar" class="btn-add" type="button" data-k="${k}"
          onclick="guardarRecuento()">Guardar el recuento</button>
        ${htmlHistoricoRecuentos(lunes)}
      </div>
    </div>`;
}

/* la última vez que se tickeó esta tarea (para «no se hace desde…») */
function ultimaVezDe(k){
  let max = "";
  const pref = prefijoPuesto();
  for(const c of Object.keys(marcas || {})){
    const trozos = String(c).split("|");
    if(trozos.length < 3) continue;
    if(trozos[1] !== pref) continue;
    if(trozos.slice(2).join("|") !== k) continue;
    if(marcas[c] && marcas[c].q && trozos[0] > max) max = trozos[0];
  }
  return max;
}

async function guardarRecuento(){
  const vals = {};
  /* las casillas de ESTE recuento, no todas las de la pantalla (D-411) */
  const btnRec = document.getElementById("rec-guardar");
  const raizRec = btnRec ? (btnRec.closest(".item") || document) : document;
  raizRec.querySelectorAll("[data-rec]").forEach(i=>{ vals[i.dataset.rec] = i.value; });
  const lunes = lunesDe(fechaSel);
  const jueves = sumarDias(lunes, 3);
  ponerSync("trabajando", "Guardando el recuento…");
  try{
    const r = await fetch("/api/recuento", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, fecha: lunes, valores: vals })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    recuentos = d.recuentos || {};
    if(typeof d.version === "number") versionVista = d.version;
    ponerSync("ok", "Recuento guardado");
    /* la tarea del recuento queda hecha: no hay que tickear dos veces */
    const btn = document.getElementById("rec-guardar");
    const kRec = btn ? btn.dataset.k : "";
    if(kRec) tocar(kRec, true);
    /* la cascada: al apuntarlo, la Jefa recibe el encargo del jueves */
    await mandarEncargo({
      t: "Hacer los pedidos con el recuento del " + ddmm(lunes),
      p: "gerencia", f: jueves, clave: "recuento:" + lunes + ":pedido",
      partes: ["Mirar el recuento del lunes", "Hacer los pedidos"]
    });
  }catch(e){
    ponerSync("error", "No se pudo guardar el recuento");
  }
  pinta();
}

/* ---------------------------------------------------------- la tahona
   El pan del panadero: entra por la mañana y se devuelve lo que no se vende.
   A fin de mes se suma entradas y se restan devoluciones, para cotejar con su factura. */
/* ------------------------------------------------ EL ENTER, HACIA ABAJO
   En las casillas del pan, el Enter va a la de debajo (la misma columna),
   no a la de al lado. Se busca la siguiente casilla que tenga el mismo
   principio de identificador (tahE-, tahD-, z-d-, z-e-...). */
document.addEventListener("keydown", function(ev){
  if(ev.key !== "Enter") return;
  const el = ev.target;
  if(!el || el.tagName !== "INPUT" || !el.id) return;
  const m = el.id.match(/^([a-zA-Z]+-)(.+)$/);
  if(!m) return;
  ev.preventDefault();
  const prefijo = m[1];
  const casillas = Array.prototype.filter.call(
    document.querySelectorAll('input'),
    x => x.id && x.id.indexOf(prefijo) === 0 && x.offsetParent !== null
  );
  const i = casillas.indexOf(el);
  if(i >= 0 && i + 1 < casillas.length) casillas[i + 1].focus();
});

function euros(n){
  if(n === null || n === undefined || n === "") return "—";
  return Number(n).toFixed(2).replace(".", ",") + " €";
}

const PANES_TAHONA = [
  ["txapata", "Txapata"], ["txapatita", "Txapatita"], ["barra", "Barra"],
  ["cuarto", "Cuarto"], ["txoripan", "Txoripan"]
];

function bloqueTahona(cual){
  /* cual: "entrada" (coordinación, por la mañana) o "devolucion" (tienda, por la tarde) */
  const esEntrada = cual === "entrada";
  const dia = (tahona || {})[fechaSel] || {};
  const valores = dia[cual] || {};
  const apuntado = PANES_TAHONA.some(([k]) => valores[k] !== null && valores[k] !== undefined);
  const titulo = esEntrada ? "Tahona · entrada del pan" : "Tahona · devolución";
  const pista = esEntrada
    ? "Lo que trae el panadero por la mañana."
    : "Lo que se le devuelve por la noche.";
  let html = `<h2 class="bloque">${titulo}<small>${
    apuntado ? "apuntado" : "sin apuntar"}</small></h2>`;
  html += `<div class="lista"><div class="recuento tahona">`;
  PANES_TAHONA.forEach(([k, nombre])=>{
    const v = valores[k];
    html += `<label class="rec-campo"><span>${nombre}</span>` +
      `<input type="number" min="0" step="1" inputmode="numeric" ` +
      `data-tah="${k}" value="${v !== null && v !== undefined ? v : ""}"></label>`;
  });
  html += `</div>`;
  html += `<p class="pista" style="padding:0 14px">${pista}</p>`;
  html += `<div class="nueva-nota" style="border:none; margin-top:0">` +
    `<button id="tah-guardar" class="btn-add" type="button" ` +
    `data-cual="${cual}" onclick="guardarTahona(this.dataset.cual)">` +
    `Guardar el pan</button>` +
    (dia["guardado_" + cual]
      ? `<span class="guardado">✓ guardado a las ${dia["guardado_" + cual]}</span>` : "") +
    `</div></div>`;
  return html;
}

/* el resumen del mes anterior: solo para la Jefa, del 1 al 5 */
/* ---------------------------------------------------- sacar el informe fuera
   El texto de WhatsApp NO lleva columnas: WhatsApp usa una letra de ancho
   distinto para cada carácter, así que alinear con espacios es imposible.
   Va una línea por pan con el neto, que se lee bien en cualquier móvil. */
const MESES_LARGOS = ["enero","febrero","marzo","abril","mayo","junio","julio",
                      "agosto","septiembre","octubre","noviembre","diciembre"];

let panDesde = "", panHasta = "";     /* el rango del informe */
let panCorrige = "";                  /* el día que se está corrigiendo */

function mesPan(){
  const hoy = fechaBuena(DIA);
  const diaMes = Number(hoy.slice(8, 10));
  let a = Number(hoy.slice(0, 4)), m = Number(hoy.slice(5, 7));
  if(diaMes <= 5){ m = m - 1; if(m < 1){ m = 12; a--; } }
  const pref = a + "-" + String(m).padStart(2, "0");
  return { a: a, m: m, prefijo: pref,
           nombre: MESES_LARGOS[m - 1] + " de " + a,
           desde: pref + "-01",
           hasta: pref + "-" + String(new Date(a, m, 0).getDate()).padStart(2, "0") };
}

/* el rango que se está mirando (por defecto, el mes) */
function rangoPan(){
  const mes = mesPan();
  const d = /^\\d{4}-\\d{2}-\\d{2}$/.test(panDesde) ? panDesde : mes.desde;
  const h = /^\\d{4}-\\d{2}-\\d{2}$/.test(panHasta) ? panHasta : mes.hasta;
  return d <= h ? { desde: d, hasta: h } : { desde: h, hasta: d };
}

function diasPan(){
  const r = rangoPan();
  return Object.keys(tahona || {}).filter(f => f >= r.desde && f <= r.hasta).sort();
}

function filasPan(){
  const dias = diasPan();
  return PANES_TAHONA.map(([k, nombre])=>{
    let e = 0, d = 0;
    dias.forEach(f=>{
      const dia = tahona[f] || {};
      if(dia.entrada && dia.entrada[k]) e += Number(dia.entrada[k]);
      if(dia.devolucion && dia.devolucion[k]) d += Number(dia.devolucion[k]);
    });
    return { nombre: nombre, entra: e, sale: d, queda: e - d };
  });
}

function nombreRango(){
  const r = rangoPan();
  const dd = (f) => f.slice(8) + "/" + f.slice(5, 7);
  return "del " + dd(r.desde) + " al " + dd(r.hasta);
}

function textoPan(){
  const filas = filasPan();
  let te = 0, td = 0;
  let t = "MALATO · LA TAHONA\\n" + nombreRango() + "\\n\\n";
  filas.forEach(f=>{
    te += f.entra; td += f.sale;
    t += f.nombre + ": " + f.queda +
         (f.entra || f.sale ? "   (" + f.entra + " − " + f.sale + ")" : "") + "\\n";
  });
  t += "\\nTOTAL: " + (te - td) + "   (" + te + " − " + td + ")\\n";
  t += "\\nEntradas menos devoluciones. Unidades.";
  return t;
}

function csvPan(){
  const filas = filasPan();
  const r = rangoPan();
  let te = 0, td = 0;
  let c = "Malato · La tahona;" + nombreRango() + "\\n\\n";
  c += "Pan;Entra;Sale;Queda\\n";
  filas.forEach(f=>{
    te += f.entra; td += f.sale;
    c += f.nombre + ";" + f.entra + ";" + f.sale + ";" + f.queda + "\\n";
  });
  c += "TOTAL;" + te + ";" + td + ";" + (te - td) + "\\n";
  /* el detalle día a día, para poder cuadrar la factura */
  c += "\\nDía;Pan;Entra;Sale\\n";
  Object.keys(tahona || {}).filter(f => f >= r.desde && f <= r.hasta).sort()
    .forEach(f=>{
      const dia = tahona[f] || {};
      PANES_TAHONA.forEach(([k, nombre])=>{
        const e = (dia.entrada && dia.entrada[k]) || 0;
        const d = (dia.devolucion && dia.devolucion[k]) || 0;
        if(e || d) c += f + ";" + nombre + ";" + e + ";" + d + "\\n";
      });
    });
  return c;
}

async function compartirPan(){
  const texto = textoPan();
  try{
    if(navigator.share){
      await navigator.share({ title: "La tahona", text: texto });
      ponerSync("ok", "Compartido");
    }else{
      await navigator.clipboard.writeText(texto);
      ponerSync("ok", "Copiado · pégalo en WhatsApp");
    }
  }catch(e){
    if(String(e && e.name) === "AbortError") return;
    ponerSync("error", "No se pudo compartir");
  }
}

/* el detalle, para mandarselo al proveedor: una linea por pan y dia */
function csvDetalle(){
  const r = rangoPan();
  const filas = filasPan();
  const dd = (f) => f.slice(8) + "/" + f.slice(5, 7) + "/" + f.slice(0, 4);
  let c = "Malato · La tahona\\n";
  c += "Detalle del " + dd(r.desde) + " al " + dd(r.hasta) + "\\n\\n";
  c += "DIA;PAN;ENTRA;SALE\\n";
  let te = 0, td = 0;
  Object.keys(tahona || {}).filter(f => f >= r.desde && f <= r.hasta).sort()
    .forEach(f=>{
      const dia = tahona[f] || {};
      PANES_TAHONA.forEach(([k, nombre])=>{
        const e = (dia.entrada && dia.entrada[k]) || 0;
        const d = (dia.devolucion && dia.devolucion[k]) || 0;
        if(e || d){
          c += dd(f) + ";" + nombre + ";" + e + ";" + d + "\\n";
          te += e; td += d;
        }
      });
    });
  c += "\\nTOTAL;;" + te + ";" + td + "\\n\\n";
  c += "Entradas menos devoluciones: " + (te - td) + "\\n\\n";
  /* el resumen por pan, al final, para cuadrar de un vistazo */
  c += "PAN;ENTRA;SALE;QUEDA\\n";
  filas.forEach(f=>{ c += f.nombre + ";" + f.entra + ";" + f.sale + ";" + f.queda + "\\n"; });
  c += "TOTAL;" + te + ";" + td + ";" + (te - td) + "\\n";
  return c;
}

function descargarDetalle(){
  const csv = csvDetalle();
  const blob = new Blob(["\\ufeff" + csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  const r = rangoPan();
  a.download = "tahona-detalle-" + r.desde + "-a-" + r.hasta + ".csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(()=> URL.revokeObjectURL(a.href), 2000);
  ponerSync("ok", "Detalle descargado");
}

function descargarPan(){
  const csv = csvPan();
  const blob = new Blob(["\\ufeff" + csv], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  const r = rangoPan();
  a.download = "tahona-" + r.desde + "-a-" + r.hasta + ".csv";
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(()=> URL.revokeObjectURL(a.href), 2000);
  ponerSync("ok", "Descargado para Excel");
}

/* corregir un día: se abre con sus diez casillas y se guarda tal cual */
async function guardarPanDia(dia){
  const ent = {}, dev = {};
  document.querySelectorAll("[data-pane]").forEach(i=>{ ent[i.dataset.pane] = i.value; });
  document.querySelectorAll("[data-pand]").forEach(i=>{ dev[i.dataset.pand] = i.value; });
  if(!Object.keys(ent).length && !Object.keys(dev).length){
    ponerSync("error", "No hay casillas que guardar");
    return;
  }
  ponerSync("trabajando", "Corrigiendo el " + dia + "…");
  try{
    for(const cual of ["entrada", "devolucion"]){
      const r = await fetch("/api/tahona", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quien: quien.id, fecha: dia, cual: cual,
                               valores: cual === "entrada" ? ent : dev })
      });
      if(!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      tahona = d.tahona || {};
    }
    panCorrige = "";
    ponerSync("ok", "Corregido el " + dia);
  }catch(e){
    ponerSync("error", "No se pudo corregir");
  }
  pinta();
}

function bloqueTahonaResumen(){
  const mes = mesPan();
  const r = rangoPan();
  const filas = filasPan();
  const dias = diasPan();
  let html = `<h2 class="bloque bloque-viene">Tahona · el pan` +
    `<small>${nombreRango()} · entradas menos devoluciones</small></h2>`;

  /* el rango: de qué día a qué día */
  html += `<div class="lista lista-viene"><div class="nueva-nota">` +
    `<span class="pista">Desde</span>` +
    `<input type="date" id="pan-desde" value="${r.desde}" onchange="panDesde=this.value; pinta()">` +
    `<span class="pista">hasta</span>` +
    `<input type="date" id="pan-hasta" value="${r.hasta}" onchange="panHasta=this.value; pinta()">` +
    `<button class="btn-add-2" type="button" onclick="panDesde='${mes.desde}';` +
    `panHasta='${mes.hasta}'; pinta()">Este mes</button></div>`;

  html += `<div class="rec-tabla">` +
    `<div class="rec-fila rec-cab"><span>Pan</span><span>Entra</span>` +
    `<span>Sale</span><span>Queda</span><span></span></div>`;
  let totE = 0, totD = 0;
  filas.forEach(f=>{
    totE += f.entra; totD += f.sale;
    html += `<div class="rec-fila"><span>${f.nombre}</span><span>${f.entra}</span>` +
      `<span>${f.sale}</span><span><b>${f.queda}</b></span><span></span></div>`;
  });
  html += `<div class="rec-fila rec-hoy"><span>Total</span><span>${totE}</span>` +
    `<span>${totD}</span><span><b>${totE - totD}</b></span><span></span></div>`;
  html += `</div>`;

  /* los botones para sacarlo */
  html += `<div class="nueva-nota" style="border:none; margin-top:10px">` +
    `<button class="btn-add" type="button" onclick="compartirPan()">Compartir</button>` +
    `</div><div class="nueva-nota" style="border:none">` +
    `<button class="btn-add" type="button" onclick="descargarPan()" ` +
    `style="background:#fff; color:var(--tinta); border:1px solid var(--borde)">` +
    `Resumen para Excel</button>` +
    ` <button class="btn-add" type="button" onclick="descargarDetalle()" ` +
    `style="background:#fff; color:var(--tinta); border:1px solid var(--borde)">` +
    `Detalle por día para el proveedor</button>` +
    `</div>`;

  /* corregir: los días del rango, uno a uno */
  html += `</div><h2 class="bloque bloque-viene">Corregir un día` +
    `<small>si algún dato no cuadra con la factura</small></h2>` +
    `<div class="lista lista-viene"><div class="nueva-nota">` +
    `<span class="pista">Día</span>` +
    `<input type="date" id="pan-dia" value="${panCorrige || r.desde}" ` +
    `onchange="panCorrige=this.value; pinta()">` +
    `<button class="btn-add-2" type="button" onclick="panCorrige=document.getElementById('pan-dia').value; pinta()">Abrir</button>` +
    `</div>`;

  const f = panCorrige || "";
  if(f){
    const dia = (tahona || {})[f] || {};
    html += `<div class="rec-tabla"><div class="rec-fila rec-cab">` +
      `<span>Pan</span><span>Entrada</span><span></span>` +
      `<span>Devolución</span><span></span></div>`;
    PANES_TAHONA.forEach(([k, nombre])=>{
      const e = dia.entrada && dia.entrada[k] !== null && dia.entrada[k] !== undefined
        ? dia.entrada[k] : "";
      const d = dia.devolucion && dia.devolucion[k] !== null && dia.devolucion[k] !== undefined
        ? dia.devolucion[k] : "";
      html += `<div class="rec-fila"><span>${nombre}</span>` +
        `<span><input type="number" min="0" step="1" inputmode="numeric" ` +
        `data-pane="${k}" value="${e}" style="width:64px"></span><span></span>` +
        `<span><input type="number" min="0" step="1" inputmode="numeric" ` +
        `data-pand="${k}" value="${d}" style="width:64px"></span><span></span></div>`;
    });
    html += `</div><div class="nueva-nota" style="border:none">` +
      `<button class="btn-add" type="button" ` +
      `onclick="guardarPanDia('${f}')">Guardar ese día</button></div>`;
  }
  html += `</div>`;
  return html;
}

function verPan(c){
  panCual = (c === "devolucion") ? "devolucion" : "entrada";
  pinta();
  guardaVista();
}

async function guardarTahona(cual){
  const valores = {};
  document.querySelectorAll("[data-tah]").forEach(i=>{ valores[i.dataset.tah] = i.value; });
  ponerSync("trabajando", "Guardando el pan…");
  try{
    const r = await fetch("/api/tahona", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, fecha: fechaSel, cual: cual, valores: valores })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    tahona = d.tahona || {};
    if(tahona[fechaSel]) tahona[fechaSel]["guardado_" + cual] = horaAhora();
    if(typeof d.version === "number") versionVista = d.version;
    ponerSync("ok", "Pan guardado");
  }catch(e){
    ponerSync("error", "No se pudo guardar el pan");
  }
  pinta();
}

/* ---------------------------------------------------------- ¿algo para arreglar?
   Casi todos los días hay algo: un caducado, fruta con mala presencia…
   Lo apunta CUALQUIERA (sobre todo tienda) y NO desaparece hasta que se arregla.
   Va a coordinación, que es quien lo resuelve. */
let textoArreglo = "";

function bloqueArreglar(){
  /* la lista de lo que está pendiente va AQUÍ, debajo del cuadro (D-345) */
  const pend = (encargos || []).filter(e => e.tipo === "arreglar" && !e.hecho)
    .sort((a, b) => String(a.f || "").localeCompare(String(b.f || "")));
  let html = `<h2 class="bloque bloque-arreglar">Para arreglar` +
    `<small>lo ve todo el mundo · ${pend.length} ${pend.length === 1 ? "pendiente" : "pendientes"}</small></h2>` +
    `<div class="lista"><div class="nueva-nota" style="border:none; margin-top:0">` +
    `<input type="text" id="arr-txt" maxlength="200" ` +
    `oninput="textoArreglo=this.value" ` +
    `onkeydown="if(event.key==='Enter'){event.preventDefault(); anadirArreglo()}" ` +
    `placeholder="Un caducado, fruta con mala presencia…" value="${textoArreglo}">` +
    `<button id="arr-add" class="btn-add" type="button" onclick="anadirArreglo()">Apuntar</button></div>`;
  if(pend.length){
    pend.forEach(e => {
      html += `<div class="item"><div class="cab-item"><span class="txt">` +
        `<b>${escapaTexto(e.t)}</b>` +
        `<span class="n">${etiquetaCuando(e)}${e.q ? " · la puso " + nombreDe(e.q) : ""}</span>` +
        `</span></div><div class="pasarlo">` +
        `<button class="btn-add" type="button" onclick="encargoHecho('${e.id}')">Arreglado</button>` +
        `</div></div>`;
    });
  } else {
    html += `<div class="item"><span class="n">No hay nada pendiente de arreglar.</span></div>`;
  }
  html += `<p class="pista" style="padding:0 14px">Lo que se apunta aquí lo ve todo el mundo, ` +
    `y no desaparece hasta que alguien le da a «Arreglado».</p></div>`;
  return html;
}

async function anadirArreglo(){
  saltarAlCampo("#arr-txt");
  const txt = (textoArreglo || "").trim();
  if(!txt) return;
  textoArreglo = "";
  /* la clave evita que se apunte dos veces lo mismo mientras no se arregle */
  const clave = "arreglar:" + txt.toLowerCase().replace(/[^a-z0-9]+/g, "-").slice(0, 40);
  /* lo ve todo el mundo (D-344): el puesto «todos» entra en todos los filtros */
  /* es urgente: va la primera, antes de las tareas extra normales (D-349) */
  await mandarEncargo({ t: txt, p: "todos", f: fechaSel, diario: true,
                        tipo: "arreglar", urgente: true, clave: clave });
  ponerSync("ok", "Apuntado para arreglar");
  pinta();
}

/* ---------------------------------------------------------- ENCARGOS
   Algo que hay que TENER un día. Si hay que pedirlo antes, aparece un aviso
   el día que toca pedirlo. Se guarda la serie; las fechas se deducen. */
/* el domingo de la semana de una fecha (lunes = 0) */
function finDeLaSemana(f){
  const p = String(f).split("-").map(Number);
  const d = new Date(p[0], p[1] - 1, p[2]);
  const w = (d.getDay() + 6) % 7;
  d.setDate(d.getDate() + (6 - w));
  return d.toLocaleDateString("en-CA");
}

function esDiaDeEntrega(e, f){
  f = fechaBuena(f);
  /* un encargo SEMANAL dura hasta el domingo de esa semana, aunque el fin
     se guardara igual que el principio (D-382) */
  const finSemana = (e.tipo === "semana" && !(e.hasta && String(e.hasta) > String(e.desde)))
    ? finDeLaSemana(e.desde) : null;
  const fin = finSemana || e.hasta || e.desde;
  if(f < e.desde || f > fin) return false;
  if(e.tipo === "dia") return f === e.desde;
  if(e.tipo === "semana"){
    const p = f.split("-").map(Number);
    const w = (new Date(p[0], p[1] - 1, p[2]).getDay() + 6) % 7;
    return (e.dias || []).map(Number).includes(w);
  }
  return true;                      // rango: todos los días
}

/* ¿hoy toca pedir algo para una entrega futura? */
function encargosParaPedir(f){
  const salida = [];
  (encargosFecha || []).forEach(e=>{
    if(!e.antelacion) return;                  // no hay que pedirlo
    const para = sumarDias(f, e.antelacion);
    if(!esDiaDeEntrega(e, para)) return;
    const est = estadoEncargo(e, para);
    if(est.pedido || est.recibido || est.entregado) return;  // ya se pidió o ya está
    const q = e.que || "";
    if((q === "Zuaza" && pedidoProveedorHecho("zuaza", para)) ||
       (q === "Tahona" && pedidoProveedorHecho("tahona", para))) return;  // pedido diario hecho
    salida.push({ e: e, para: para });
  });
  return salida;
}

/* Si el pedido diario de un proveedor para esa fecha ya está confirmado,
   todas sus líneas están hechas aunque no se hayan marcado una a una. */
function pedidoZuazaHecho(fecha){ return pedidoProveedorHecho("zuaza", fecha); }

/* Los pedidos ya hechos para la fecha de entrega de mañana (o la que toque).
   Se agrupan aparte, compactos, para poder revisarlos sin ocupar la cabecera. */
function encargosPedidosHechos(f){
  const salida = [];
  (encargosFecha || []).forEach(e=>{
    if(!e.antelacion) return;
    const para = sumarDias(f, e.antelacion);
    if(!esDiaDeEntrega(e, para)) return;
    const est = estadoEncargo(e, para);
    const q = e.que || "";
    if(est.pedido || est.recibido || est.entregado ||
       (q === "Zuaza" && pedidoProveedorHecho("zuaza", para)) ||
       (q === "Tahona" && pedidoProveedorHecho("tahona", para))){
      salida.push({ e: e, para: para });
    }
  });
  return salida;
}

/* ¿hoy hay que recibir algo? */
function encargosParaRecibir(f){
  return (encargosFecha || []).filter(e => esDiaDeEntrega(e, f));
}

const DIAS_CORTOS = ["L","M","X","J","V","S","D"];
const TIPOS_ENCARGO = ["Zuaza", "Tahona", "PanMalato", "OTROS"];

/* Los productos de un encargo: los nuevos (varios) o el de antes (uno solo). */
function productosDeE(e){
  if(e && Array.isArray(e.productos) && e.productos.length) return e.productos;
  if(e && e.producto) return [{ nombre: e.producto, cantidad: e.cantidad }];
  return [];
}

function cantidadTexto(p){
  return (p.cantidad === null || p.cantidad === undefined || p.cantidad === "")
    ? "?" : p.cantidad;
}

/* para el texto de WhatsApp: «2 Casero · 1 Txoripan (sin sal)» */
function textoProductosEnc(e, sep){
  return productosDeE(e).map(p => cantidadTexto(p) + " " + p.nombre +
    (p.nota ? " (" + p.nota + ")" : "")).join(sep || " · ");
}

/* para la pantalla: la cantidad en negrita */
function textoProductosHtml(e, sep){
  return productosDeE(e).map(p =>
    `<b>${escapaTexto(cantidadTexto(p))}</b> ${escapaTexto(p.nombre)}` +
    (p.nota ? ` <i>(${escapaTexto(p.nota)})</i>` : "")).join(sep || " · ");
}

function textoEncargo(e){
  const quien = e.cliente ? `<b>${escapaTexto(e.cliente)}</b> · ` : "";
  const prods = textoProductosHtml(e);
  return `${quien}${escapaTexto(e.que)}${prods ? " — " + prods : ""}`;
}

/* ------------------------------------------------------- el estado de un encargo
   Tres cosas por fecha de entrega: si se pidió, si llegó y si se lo llevaron. */
function estadoEncargo(e, f){
  const x = e || {};
  return {
    pedido: (x.pedidos || {})[f] || null,
    recibido: (x.recibidos || {})[f] || null,
    entregado: (x.entregados || {})[f] || null
  };
}
function quienMarco(v){
  return (typeof v === "string" && v) ? nombreDe(v) : "";
}

/* una línea de la lista de encargos del calendario:
   arriba el proveedor y el estado; debajo lo encargado; y los botones */
function filaEncargoCal(e, f, tipo){
  const est = estadoEncargo(e, f);
  const prov = e.que || "Varios";
  const cliente = e.cliente ? `<b>${escapaTexto(e.cliente)}</b> · ` : "";
  const prods = textoProductosHtml(e);
  const cuando = tipo === "pedir"
    ? `<span class="enc-cal-fecha"> · para el ${ddmm(f)}</span>` : "";

  let chip = "Sin llegar", clase = "pen";
  if(est.entregado){ chip = "Recogido"; clase = "ok"; }
  else if(est.recibido){ chip = "Recibido"; clase = "rec"; }
  else if(est.pedido){ chip = "Pedido"; clase = "ped"; }
  const porQuien = est.entregado ? quienMarco(est.entregado)
    : est.recibido ? quienMarco(est.recibido) : "";
  if(porQuien) chip += " · " + porQuien;

  let botones = "";
  /* cada marca se puede quitar: se da sin querer y hay que poder volver (D-383) */
  if(tipo === "pedir"){
    if(!est.pedido){
      botones += `<button class="btn-add-2" type="button" ` +
        `onclick="marcarEncargo('${e.id}','pedido','${f}')">Pedido hecho</button>`;
    } else {
      botones += `<button class="btn-add-2" type="button" ` +
        `onclick="marcarEncargo('${e.id}','pedido','${f}', false)">↩ Sin pedir</button>`;
    }
  }
  if(tipo === "llega"){
    if(!est.recibido){
      botones += `<button class="btn-add-2" type="button" ` +
        `onclick="marcarEncargo('${e.id}','recibido','${f}')">Recibido</button>`;
    } else if(!est.entregado){
      botones += `<button class="btn-add" type="button" ` +
        `onclick="marcarEncargo('${e.id}','entregado','${f}')">Entregado</button>` +
        `<button class="btn-add-2" type="button" ` +
        `onclick="marcarEncargo('${e.id}','recibido','${f}', false)">↩ Sin recibir</button>`;
    } else {
      botones += `<button class="btn-add-2" type="button" ` +
        `onclick="marcarEncargo('${e.id}','entregado','${f}', false)">↩ Sin entregar</button>`;
    }
  }
  botones += `<button class="btn-add-2" type="button" ` +
    `onclick="abrirEncargoEditar('${e.id}')">✎ Modificar</button>`;
  botones += `<button class="btn-add-2" type="button" ` +
    `onclick="pedirBorrarEncargo('${e.id}')">🗑 Eliminar</button>`;

  return `<div class="enc-cal">
      <div class="enc-cal-cab">
        <span class="enc-cal-prov">${escapaTexto(prov)}</span>
        <span class="enc-cal-estado ${clase}">${escapaTexto(chip)}</span>
      </div>
      <div class="enc-cal-prods">${cliente}${prods || escapaTexto(e.que)}${cuando}</div>
      ${e.nota ? `<div class="enc-cal-nota">${escapaTexto(e.nota)}</div>` : ""}
      <div class="enc-cal-botones">${botones}</div>
    </div>`;
}

function cuandoEncargo(e, f){
  if(e.tipo === "dia") return "para hoy";
  const p = e.desde.split("-").map(Number), q = (e.hasta || e.desde).split("-").map(Number);
  const dd = (x) => x[2] + "/" + String(x[1]).padStart(2, "0");
  const dias = (e.dias || []).map(d => DIAS_CORTOS[d]).join("");
  return `${e.tipo === "semana" ? "los " + dias + " " : "todos los días "}` +
         `del ${dd(p)} al ${dd(q)}`;
}

/* EL AVISO GORDO: lo primero de la pantalla */
function bloqueEncargosAviso(soloPedir){
  const pedir = encargosParaPedir(fechaSel);
  const hechos = encargosPedidosHechos(fechaSel);
  /* los ya recogidos no salen arriba: van abajo, en «Ya recogidos» */
  const recibir = encargosParaRecibir(fechaSel)
    .filter(e => !estadoEncargo(e, fechaSel).entregado);
  if(!pedir.length && !hechos.length && (soloPedir || !recibir.length)) return "";
  let html = "";
  pedir.forEach(({e, para})=>{
    html += `<div class="encargo-gordo">
        <div class="enc-cab">⚠ PEDIR HOY · PARA EL ${para.slice(8)}/${para.slice(5,7)}</div>
        <div class="enc-que">${textoEncargo(e)}</div>
        ${e.nota ? `<div class="enc-nota">${escapaTexto(e.nota)}</div>` : ""}
        <div class="enc-cuando">${cuandoEncargo(e, fechaSel)} · lo pide ${nombreDe(e.quienPide)}</div>
        <button class="btn-add enc-btn" type="button"
                onclick="marcarEncargo('${e.id}','pedido','${para}')">Pedido hecho</button>
        <button class="btn-add-2" type="button"
                onclick="abrirEncargoEditar('${e.id}')">✎ Modificar</button>
        <button class="btn-add-2" type="button"
                onclick="pedirBorrarEncargo('${e.id}')">🗑 Eliminar</button>
      </div>`;
  });
  /* Los ya pedidos/entregados van agrupados y plegados: no ocupan la cabecera. */
  if(hechos.length){
    html += `<details class="enc-hechos"><summary>✓ Pedidos ya hechos` +
      `<small>${hechos.length} ${hechos.length === 1 ? "pedido" : "pedidos"} · toca para revisar</small></summary>` +
      `<div class="enc-hechos-lista">`;
    hechos.forEach(({e, para})=>{
      const est = estadoEncargo(e, para);
      const chip = est.entregado ? "Recogido" : (est.recibido ? "Recibido" : "Pedido");
      html += `<div class="enc-hecho-linea">` +
        `<span class="enc-hecho-fecha">${ddmm(para)}</span>` +
        `<span class="enc-hecho-texto">${textoEncargo(e)}</span>` +
        `<span class="enc-hecho-est">${chip}</span></div>`;
    });
    html += `</div></details>`;
  }
  if(soloPedir) return html;
  recibir.forEach(e=>{
    const est = estadoEncargo(e, fechaSel);
    if(e.antelacion && !est.pedido){
      html += `<div class="encargo-gordo enc-rojo">
          <div class="enc-cab">✕ PARA HOY · NO SE PIDIÓ</div>
          <div class="enc-que">${textoEncargo(e)}</div>
          ${e.nota ? `<div class="enc-nota">${escapaTexto(e.nota)}</div>` : ""}
          <div class="enc-cuando">${cuandoEncargo(e, fechaSel)} · tenía que pedirlo ${nombreDe(e.quienPide)}</div>
          <button class="btn-add-2" type="button"
                  onclick="abrirEncargoEditar('${e.id}')">✎ Modificar</button>
        <button class="btn-add-2" type="button"
                onclick="pedirBorrarEncargo('${e.id}')">🗑 Eliminar</button>
        </div>`;
      return;
    }
    const chip = est.entregado ? "RECOGIDO" : (est.recibido ? "RECIBIDO" : "HA LLEGADO");
    const porQuien = est.entregado ? " · lo ha entregado " + quienMarco(est.entregado)
      : (est.recibido ? " · lo ha recibido " + quienMarco(est.recibido) : "");
    html += `<div class="encargo-gordo enc-verde">
        <div class="enc-cab">✓ PARA HOY · ${chip}</div>
        <div class="enc-que">${textoEncargo(e)}</div>
        ${e.nota ? `<div class="enc-nota">${escapaTexto(e.nota)}</div>` : ""}
        <div class="enc-cuando">${cuandoEncargo(e, fechaSel)}${porQuien}</div>
        ${est.entregado ? "" : (est.recibido
          ? `<button class="btn-add enc-btn" type="button"
               onclick="marcarEncargo('${e.id}','entregado','${fechaSel}')">Entregado</button>` +
            btnDeshacer(e.id, "recibido", fechaSel, "Deshacer recibido")
          : `<button class="btn-add enc-btn" type="button"
               onclick="marcarEncargo('${e.id}','recibido','${fechaSel}')">Recibido</button>`)}
        <button class="btn-add-2" type="button"
                onclick="abrirEncargoEditar('${e.id}')">✎ Modificar</button>
        <button class="btn-add-2" type="button"
                onclick="pedirBorrarEncargo('${e.id}')">🗑 Eliminar</button>
      </div>`;
  });
  return html;
}

/* Los encargos se agrupan por tipo: Zuaza, Tahona, PanMalato y OTROS.
   El botón de arriba cuenta todos los pendientes; cada tipo lleva su contador
   y, al pulsarlo, enseña su lista. */
function tipoDeEncargo(e){
  const q = String((e && e.que) || "").trim().toLowerCase();
  if(q === "zuaza") return "Zuaza";
  if(q === "tahona") return "Tahona";
  if(q === "panmalato" || q === "pan malato") return "PanMalato";
  return "OTROS";
}
function encargosPendientesHoy(f){
  const { llegan, pedir } = encargosDelDia(f);
  const a = llegan.filter(e => !estadoEncargo(e, f).entregado)
    .map(e => ({ e: e, fecha: f, tipoItem: "llega" }));
  const b = pedir.filter(x => !estadoEncargo(x.e, x.para).entregado)
    .map(x => ({ e: x.e, fecha: x.para, tipoItem: "pedir" }));
  return a.concat(b);
}
function tarjetaPedidoHoy(e, para){
  return `<div class="encargo-gordo">
      <div class="enc-cab">⚠ PEDIR HOY · PARA EL ${para.slice(8)}/${para.slice(5,7)}</div>
      <div class="enc-que">${textoEncargo(e)}</div>
      ${e.nota ? `<div class="enc-nota">${escapaTexto(e.nota)}</div>` : ""}
      <div class="enc-cuando">${cuandoEncargo(e, fechaSel)} · lo pide ${nombreDe(e.quienPide)}</div>
      <button class="btn-add enc-btn" type="button"
              onclick="marcarEncargo('${e.id}','pedido','${para}')">Pedido hecho</button>
      <button class="btn-add-2" type="button"
              onclick="abrirEncargoEditar('${e.id}')">✎ Modificar</button>
      <button class="btn-add-2" type="button"
              onclick="pedirBorrarEncargo('${e.id}')">🗑 Eliminar</button>
    </div>`;
}
function htmlPedidosHechos(hechos){
  if(!hechos.length) return "";
  let html = `<details class="enc-hechos"><summary>✓ Pedidos ya hechos` +
    `<small>${hechos.length} ${hechos.length === 1 ? "pedido" : "pedidos"} · toca para revisar</small></summary>` +
    `<div class="enc-hechos-grupos">`;
  TIPOS_ENCARGO.forEach(t=>{
    const lista = hechos.filter(x => tipoDeEncargo(x.e) === t);
    html += `<details class="enc-hecho-tipo${lista.length ? "" : " sin"}">` +
      `<summary><b>${t}</b><span class="enc-hecho-cuenta">${lista.length}</span></summary>`;
    if(lista.length){
      lista.forEach(({e, para})=>{
        const est = estadoEncargo(e, para);
        const chip = est.entregado ? "Recogido" : (est.recibido ? "Recibido" : "Pedido");
        html += `<div class="enc-hecho-linea">` +
          `<span class="enc-hecho-fecha">${ddmm(para)}</span>` +
          `<span class="enc-hecho-texto">${textoEncargo(e)}</span>` +
          `<span class="enc-hecho-est">${chip}</span></div>`;
      });
    } else {
      html += `<div class="enc-hecho-vacio">No hay pedidos ya hechos de ${t}.</div>`;
    }
    html += `</details>`;
  });
  return html + `</div></details>`;
}
function elegirTipoEncargo(t){
  encTipoSel = encTipoSel === t ? "" : t;
  pinta();
}
function bloqueTiposEncargos(){
  const f = (encHoyFecha && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(encHoyFecha)) ? encHoyFecha : DIA;
  const pend = encargosPendientesHoy(f);
  const hechos = encargosPedidosHechos(f);
  if(!pend.length && !hechos.length) return "";
  const counts = {};
  TIPOS_ENCARGO.forEach(t => { counts[t] = 0; });
  pend.forEach(x => {
    const t = tipoDeEncargo(x.e);
    if(counts[t] === undefined) counts[t] = 0;
    counts[t]++;
  });
  let html = `<div class="enc-tipos">`;
  TIPOS_ENCARGO.forEach(t => {
    const n = counts[t] || 0;
    html += `<button type="button" class="enc-tipo ${n ? "rojo" : "verde"}${encTipoSel === t ? " activo" : ""}" ` +
      `aria-pressed="${encTipoSel === t}" onclick="elegirTipoEncargo('${t}')">` +
      `<b>${t}</b><span class="marca">${n}</span></button>`;
  });
  html += `</div>`;

  if(encTipoSel){
    const lista = pend.filter(x => tipoDeEncargo(x.e) === encTipoSel);
    if(!lista.length){
      html += `<div class="enc-tipo-vacio">No hay pendientes de <b>${escapaTexto(encTipoSel)}</b>.</div>`;
    } else {
      html += `<div class="enc-lista-tipo">`;
      lista.forEach(x => {
        html += x.tipoItem === "pedir" ? tarjetaPedidoHoy(x.e, x.fecha) :
          `<div class="enc-lista-cal">${filaEncargoCal(x.e, x.fecha, "llega")}</div>`;
      });
      html += `</div>`;
    }
  }
  html += htmlPedidosHechos(hechos);
  return html;
}

/* LOS YA RECOGIDOS: no hacen falta arriba, así que van al final y sin ruido */
function bloqueEncargosRecogidos(){
  const lista = encargosParaRecibir(fechaSel)
    .filter(e => estadoEncargo(e, fechaSel).entregado);
  if(!lista.length) return "";
  let html = `<h2 class="bloque bloque-viene">Ya recogidos` +
    `<small>${lista.length} ${lista.length === 1 ? "encargo" : "encargos"}</small></h2>` +
    `<div class="lista lista-viene">`;
  lista.forEach(e => {
    const est = estadoEncargo(e, fechaSel);
    const porQuien = quienMarco(est.entregado);
    html += `<div class="item"><div class="cab-item"><span class="txt">` +
      `<b>${textoEncargo(e)}</b>` +
      `<span class="n">recogido${porQuien ? " y entregado por " + porQuien : ""}` +
      `${e.nota ? " · " + escapaTexto(e.nota) : ""}</span></span></div>` +
      `<div class="pasarlo">` +
      btnDeshacer(e.id, "entregado", fechaSel, "Deshacer entregado") +
      `<button class="btn-borrar" type="button" ` +
      `onclick="pedirBorrarEncargo('${e.id}')">borrar</button></div></div>`;
  });
  return html + `</div>`;
}

/* ---------------------------------------------- BORRAR UN ENCARGO (D-311)
   No se borra a la primera: se pregunta, y hasta que no se dice que sí no se
   toca nada. */
let encargoABorrar = "";

function pedirBorrarEncargo(id){
  encargoABorrar = String(id || "");
  pinta();
}

function cancelarBorrarEncargo(){
  encargoABorrar = "";
  pinta();
}

function pintaConfirmarBorrar(){
  let d = document.getElementById("confirmar-borrar");
  const e = (encargosFecha || []).find(x => String(x.id) === String(encargoABorrar || ""));
  if(!encargoABorrar || !e){
    if(encargoABorrar && !e) encargoABorrar = "";
    if(d) d.remove();
    return;
  }
  if(!d){
    d = document.createElement("div");
    d.id = "confirmar-borrar";
    document.body.appendChild(d);
  }
  d.innerHTML = `<div class="conf-fondo" onclick="cancelarBorrarEncargo()">
      <div class="conf-caja" onclick="event.stopPropagation()">
        <b class="conf-tit">¿Borrar este encargo?</b>
        <p class="conf-texto">Vas a borrar <b>${textoEncargo(e)}</b>.</p>
        <p class="conf-aviso">No se puede deshacer.</p>
        <div class="conf-botones">
          <button class="conf-si" type="button" onclick="confirmarBorrarEncargo()">Sí, borrarlo</button>
          <button class="conf-no" type="button" onclick="cancelarBorrarEncargo()">No, dejarlo</button>
        </div>
      </div></div>`;
}

async function confirmarBorrarEncargo(){
  const id = encargoABorrar;
  if(!id) return;
  encargoABorrar = "";
  ponerSync("trabajando", "Borrando el encargo…");
  try{
    const r = await fetch("/api/encargo-fecha-borrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, quien: quien.id })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    encargosFecha = d.encargosFecha || [];
    ponerSync("ok", "Encargo borrado");
  }catch(e){
    ponerSync("error", "No se pudo borrar: " + e.message);
  }
  pinta();
}

async function marcarEncargo(id, cual, fecha, valor){
  /* con valor === false se DESHACE la marca (D-334) */
  const deshacer = (valor === false);
  ponerSync("trabajando", deshacer ? "Deshaciendo…" : "Apuntando…");
  try{
    const r = await fetch("/api/encargo-fecha-hecho", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, cual: cual, fecha: fecha,
                             valor: deshacer ? false : true, quien: quien.id })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    encargosFecha = d.encargosFecha || [];
    ponerSync("ok", deshacer ? "Deshecho" : (cual === "pedido" ? "Pedido apuntado" : "Recibido"));
  }catch(e){
    ponerSync("error", "No se pudo apuntar");
  }
  pinta();
}

/* el botón pequeño de deshacer, para no tener que borrar y volver a meterlo */
function btnDeshacer(id, cual, fecha, texto){
  const f = String(fecha || "");
  return `<button class="btn-add-2" type="button" ` +
    `onclick="marcarEncargo('${id}','${cual}','${f}',false)">↺ ${texto || "Deshacer"}</button>`;
}

/* ---------------------------------------------------- el alta de un encargo */
let formEncargo = false, encEditando = "", encQue = "", encCliente = "", encTelefono = "", encTipo = "dia",
    encDesde = "", encHasta = "", encDias = [], encAntes = "1", encPide = "coordinacion";
/* de quién es el encargo: "zuaza", "tahona", o "" cuando es uno cualquiera */
let encProveedor = "";
/* los productos del encargo: uno o VARIOS, cada uno con su cantidad */
let encLineas = [{ producto: "", cantidad: "", nota: "" }];
let encNota = "";
let resumenEncargos = false;   // ¿se está mirando el resumen por días?

/* los productos de cada proveedor, para el desplegable */
function productosDeEncargo(){
  if(encProveedor === "zuaza") return PANES_ZUAZA.map(p => p[1]);
  if(encProveedor === "tahona") return PANES_TAHONA_DOS.map(p => p[1]);
  if(encProveedor === "panmalato") return PANES_PANMALATO.map(p => p[1]);
  return [];
}

/* ------------------------------------------------ EL RESUMEN POR DÍAS
   Todo lo encargado, agrupado por día y, dentro de cada día, por proveedor.
   Enseña también los días pasados: sirve para comprobar cualquier cosa. */
let diaResumen = "";   /* el día que se está mirando en el resumen */

function pintaResumenEncargos(){
  const f = diaResumen || DIA;
  const lista = (encargosFecha || []).filter(e => e.desde === f);

  /* se agrupa por proveedor */
  const grupos = {};
  for(const e of lista){
    const g = productosDeE(e).length ? (e.que || "Proveedor") : "Varios";
    if(!grupos[g]) grupos[g] = [];
    grupos[g].push(e);
  }

  const manana = diaDeManana();

  let html = `<h2 class="bloque" id="resumen-enc">Resumen por días<small>${bonito(f)}</small></h2>`;

  html += `<div style="display:flex;gap:8px;margin:10px 0;flex-wrap:wrap">
      <button class="btn-add-2" type="button" onclick="resumenEncargos=false; pinta();">◀ Volver a encargos</button>
      <button class="btn-add-2" type="button" onclick="diaResumen='${DIA}'; pinta();">hoy</button>
      <button class="btn-add-2" type="button" onclick="diaResumen='${manana}'; pinta();">mañana</button>
      <input type="date" value="${f}" onchange="diaResumen=this.value; pinta();" style="flex:0 1 160px">
    </div>`;

  /* pedir HOY lo de MAÑANA, con lo que va a salir a la vista */
  if(f === DIA){
    const deManana = (encargosFecha || []).filter(e => e.desde === manana);
    const vista = deManana.map(e =>
      textoProductosHtml(e) || escapaTexto(e.que)).join(" · ");
    const hayZu = deManana.some(e => e.que === "Zuaza");
    const hayTa = deManana.some(e => e.que === "Tahona");

    html += `<div class="lista"><div class="item">
      <div class="cab-item"><span class="txt"><b>Pedir hoy lo de mañana</b>
        <span class="n">${bonito(manana)}</span></span></div>
      <div style="padding:8px 0;font-size:13px">${
        vista || "Todavía no hay nada apuntado para mañana."}</div>
      <div class="nueva-nota" style="border:none">
        <button class="btn-add-2" type="button" onclick="mandarPedidoProveedor('Zuaza')"
          style="${hayZu ? "" : "opacity:.45"}">📲 Pedido a Zuaza (Patxi)</button>
        <button class="btn-add-2" type="button" onclick="mandarPedidoProveedor('Tahona')"
          style="${hayTa ? "" : "opacity:.45"}">📲 Pedido a la Tahona (Jon)</button>
      </div>
    </div></div>`;
  }

  if(!lista.length){
    return html + `<div class="lista"><div class="item">
      <div class="cab-item"><span class="txt"><b>${bonito(f)}</b>
        <span class="n">sin encargos</span></span></div>
    </div></div>`;
  }

  html += `<div class="lista"><div class="item">
    <div class="cab-item"><span class="txt"><b>${bonito(f)}</b>
      <span class="n">${lista.length} ${lista.length === 1 ? "encargo" : "encargos"}</span>
    </span></div>`;

  for(const g of Object.keys(grupos).sort()){
    html += `<div style="padding:6px 0"><b style="font-size:12px">${g}</b>`;
    for(const e of grupos[g]){
      html += `<div style="padding:4px 0 4px 12px;font-size:13px">
        ${textoProductosHtml(e) || escapaTexto(e.que)}
        ${e.nota ? `<span class="n" style="display:block">${escapaTexto(e.nota)}</span>` : ""}
      </div>`;
    }
    html += `</div>`;
  }

  html += `</div></div>`;
  return html;
}

/* ------------------------------------------------ MANDAR EL PEDIDO DE MAÑANA
   Solo lo de mañana, a cada proveedor por su teléfono. */
const TELEFONOS_PROVEEDOR = {
  "Zuaza": "34635739926",
  "Tahona": "34650160078"
};

/* ---------------------------------------------- EL PEDIDO DEL PAN (D-312)
   A las 14:00 se recuerda que hay que pedir el pan de Zuaza. Al tocar el
   aviso sale lo que hay que pedir y, al confirmar, el mensaje de WhatsApp
   listo: sólo queda darle a enviar. */
let panResumenMes = false;  /* ¿se está viendo el resumen mensual del pan? (D-352) */
let panMes = "";           /* el mes del resumen ("" = el del día) */
let HORA_PEDIDO_PAN = 14;      /* la hora del recordatorio (D-350: a las 14) */
let pedidoPanAbierto = false;  /* el resumen abierto (compatibilidad) */
let pedidoPanSnooze = 0;       /* «más tarde»: no molesta 30 minutos (compatibilidad) */
let pedidoAbierto = "";        /* proveedor con el resumen abierto */
let pedidoSnooze = {};         /* «más tarde» por proveedor */
let proveedoresConfig = {
  zuaza: { hora: "14:00", telefono: "34635739926", contacto: "Patxi" },
  tahona: { hora: "14:00", telefono: "34650160078", contacto: "Jon" }
};

function nombreProveedorAviso(prov){
  return prov === "tahona" ? "Tahona" : "Zuaza";
}
function tituloProveedorAviso(prov){
  return prov === "tahona" ? "la Tahona" : "Zuaza";
}
function clavePanProveedor(prov, nombre){
  const lista = prov === "tahona" ? PANES_TAHONA_DOS : PANES_ZUAZA;
  const x = lista.find(p => p[1] === String(nombre || "").trim());
  return x ? x[0] : "";
}
function clavePanZuaza(nombre){ return clavePanProveedor("zuaza", nombre); }

/* lo que hay que pedir para mañana, de los encargos de un proveedor */
function resumenPedidoDiario(prov){
  const nombre = nombreProveedorAviso(prov);
  const f = diaDeManana();
  const lista = (encargosFecha || []).filter(e =>
    e.desde === f && productosDeE(e).length && (e.que || "") === nombre);
  const lineas = [], valores = {};
  for(const e of lista){
    for(const p of productosDeE(e)){
      lineas.push({ nombre: p.nombre, cantidad: p.cantidad, nota: p.nota || "" });
      const k = clavePanProveedor(prov, p.nombre);
      const n = Number(p.cantidad);
      if(k && Number.isFinite(n) && n > 0) valores[k] = (valores[k] || 0) + n;
    }
    /* la observación se ve en el resumen, pero NO va en el WhatsApp (D-351) */
    if(e.nota) lineas.push({ nombre: "", cantidad: null, nota: e.nota, observacion: true });
  }
  return { fecha: f, lineas, valores, hay: lineas.some(l => l.nombre), proveedor: prov };
}
function resumenPedidoPan(){ return resumenPedidoDiario("zuaza"); }

/* ¿ya se apuntó el pedido diario de este proveedor? */
function pedidoProveedorHecho(prov, fecha){
  const estado = prov === "tahona" ? tahona : zuaza;
  const d = (estado || {})[fecha] || {};
  return !!(d.pedido && Object.keys(d.pedido).length);
}
function pedidoDiarioHecho(prov){ return pedidoProveedorHecho(prov, diaDeManana()); }
function pedidoPanHecho(){ return pedidoDiarioHecho("zuaza"); }

function pedidoDiarioToca(prov){
  if(pedidoDiarioHecho(prov)) return false;
  if(Date.now() < ((pedidoSnooze && pedidoSnooze[prov]) || 0)) return false;
  /* solo sale si de verdad hay encargos de ese proveedor para mañana (D-396) */
  let r = null;
  try{ r = resumenPedidoDiario(prov); }catch(e){ r = null; }
  if(!r || !r.hay) return false;
  const cfg = proveedoresConfig[prov] || {};
  const hora = String(cfg.hora || "14:00").split(":").map(Number);
  const ahora = new Date();
  return (ahora.getHours() * 60 + ahora.getMinutes()) >= (hora[0] * 60 + hora[1]);
}
function pedidoPanToca(){ return pedidoDiarioToca("zuaza"); }

function abrirPedidoPan(prov){
  pedidoAbierto = (prov === "tahona") ? "tahona" : "zuaza";
  pedidoPanAbierto = true;
  pinta();
}
function cerrarPedidoPan(){
  pedidoAbierto = "";
  pedidoPanAbierto = false;
  pinta();
}
function masTardePedidoPan(prov){
  const p = (prov === "tahona") ? "tahona" : "zuaza";
  pedidoSnooze[p] = Date.now() + 30 * 60 * 1000;
  pedidoAbierto = "";
  pedidoPanAbierto = false;
  pinta();
  ponerSync("ok", "Te lo recuerdo en media hora");
}

/* el mensaje que se manda al proveedor, con lo que hay que pedir */
function textoPedidoDiario(prov){
  const r = resumenPedidoDiario(prov);
  if(!r.hay) return "";
  const SALTO = String.fromCharCode(10);
  const partes = ["Kaixo, el pedido del pan para mañana:", ""];
  /* UN renglon por tipo de pan, con el total sumado (D-403) */
  const porPan = new Map();
  for(const l of r.lineas){
    if(l.observacion) continue;      /* las observaciones del encargo no se mandan */
    const n = String(l.nombre || "").trim();
    if(!n) continue;
    const c = Number(String(l.cantidad === null || l.cantidad === undefined ? "" : l.cantidad)
      .replace(",", "."));
    const x = porPan.get(n) || { cant: 0, notas: [] };
    x.cant += Number.isFinite(c) ? c : 0;
    const nota = String(l.nota || "").trim();
    if(nota && x.notas.indexOf(nota) < 0) x.notas.push(nota);
    porPan.set(n, x);
  }
  for(const par of porPan){
    const nombre = par[0], x = par[1];
    partes.push(x.cant + " " + nombre +
      (x.notas.length ? " (" + x.notas.join(", ") + ")" : ""));
  }
  partes.push("", "Mila esker,", "Malato");
  return partes.join(SALTO);
}
function textoPedidoPan(){ return textoPedidoDiario("zuaza"); }

function telefonoProveedor(prov){
  const k = (prov === "Tahona" || prov === "tahona") ? "tahona" : "zuaza";
  return String((proveedoresConfig[k] && proveedoresConfig[k].telefono) || "") ||
    TELEFONOS_PROVEEDOR[prov] || "";
}

/* se apunta el pedido (para cuadrar y para que no vuelva a salir) y se abre
   el WhatsApp con el mensaje escrito */
async function confirmarPedidoPan(prov){
  const p = (prov === "tahona") ? "tahona" : "zuaza";
  const nombre = nombreProveedorAviso(p);
  const r = resumenPedidoDiario(p);
  pedidoAbierto = "";
  pedidoPanAbierto = false;
  ponerSync("trabajando", "Apuntando el pedido…");
  try{
    const resp = await fetch(p === "tahona" ? "/api/tahona" : "/api/zuaza", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fecha: r.fecha, cual: "pedido", quien: quien.id,
                             valores: r.valores || {} })
    });
    const d = await resp.json();
    if(resp.ok && p === "tahona" && d.tahona) tahona = d.tahona;
    if(resp.ok && p === "zuaza" && d.zuaza) zuaza = d.zuaza;
  }catch(e){}
  const texto = textoPedidoDiario(p);
  const tel = telefonoProveedor(nombre);
  window.open("https://wa.me/" + tel + (texto ? "?text=" + encodeURIComponent(texto) : ""), "_blank");
  ponerSync("ok", "Pedido apuntado. Dale a enviar en WhatsApp");
  pinta();
}

/* el aviso (parpadeando) y, al abrirlo, el resumen con la confirmación.
   Si Zuaza y Tahona coinciden, salen los dos avisos apilados. */
function pintaPedidoPan(){
  const d = document.getElementById("pedido-pan");
  const abierto = pedidoAbierto;
  const deben = ["zuaza", "tahona"].filter(pedidoDiarioToca);
  if(!abierto && !deben.length){
    if(d) d.remove();
    return;
  }
  let caja = d;
  if(!caja){
    caja = document.createElement("div");
    caja.id = "pedido-pan";
    document.body.appendChild(caja);
  }
  if(abierto){
    const p = (abierto === "tahona") ? "tahona" : "zuaza";
    const r = resumenPedidoDiario(p);
    const cfg = proveedoresConfig[p] || {};
    caja.innerHTML = `<div class="conf-fondo" onclick="cerrarPedidoPan()">
      <div class="conf-caja pedido-pan-caja" style="max-width:430px" onclick="event.stopPropagation()">
        <b class="conf-tit" style="color:#C62828">Pedido del pan de ${tituloProveedorAviso(p)}</b>
        <p class="conf-texto">Para mañana, <b>${bonito(r.fecha)}</b>${cfg.contacto ? " · Aviso a " + escapaTexto(cfg.contacto) : ""}:</p>
        ${r.hay ? `<div class="ped-lista">` + r.lineas.filter(l => l.nombre).map(l =>
            `<div class="ped-linea"><b>${cantidadTexto(l)} ${escapaTexto(l.nombre)}</b>` +
            `${l.nota ? ` <small>(${escapaTexto(l.nota)})</small>` : ""}</div>`).join("") + `</div>`
          : `<p class="conf-aviso">No hay encargos de ${nombreProveedorAviso(p)} para mañana. Puedes escribir el mensaje a mano.</p>`}
        <p class="conf-aviso">Al confirmar se abre el WhatsApp con el mensaje escrito: sólo hay que darle a enviar.</p>
        <div class="conf-botones">
          <button class="conf-si" type="button" style="background:#C62828"
                  onclick="confirmarPedidoPan('${p}')">Confirmar y abrir WhatsApp</button>
          <button class="conf-no" type="button" onclick="masTardePedidoPan('${p}')">Más tarde</button>
        </div>
      </div></div>`;
    return;
  }
  caja.innerHTML = deben.map(p => {
    const r = resumenPedidoDiario(p);
    const cfg = proveedoresConfig[p] || {};
    return `<button class="aviso-pan late" type="button" onclick="abrirPedidoPan('${p}')">
        <span class="ap-tit">🕗 Pedido del pan de ${tituloProveedorAviso(p)}</span>
        <span class="ap-sub">${r.hay ? r.lineas.filter(l => l.nombre).length + " que pedir · falta mandarlo" + (cfg.contacto ? " a " + escapaTexto(cfg.contacto) : "") : "toca para verlo"}</span>
      </button>`;
  }).join("");
}

function diaDeManana(){
  const d = new Date(DIA + "T12:00:00");
  d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

function textoPedidoProveedor(prov){
  const f = diaDeManana();
  const lista = (encargosFecha || []).filter(e =>
    e.desde === f && productosDeE(e).length && (e.que || "") === prov);
  if(!lista.length) return "";
  const SALTO = String.fromCharCode(10);
  const partes = ["Kaixo, tenemos encargado para mañana:", ""];
  /* UN renglon por pan, con el total sumado (D-404): vale para Tahona y Zuaza */
  const porPan = new Map();
  for(const e of lista){
    for(const p of productosDeE(e)){
      const n = String(p.nombre || "").trim();
      if(!n) continue;
      const c = Number(String(p.cantidad === null || p.cantidad === undefined ? "" : p.cantidad)
        .replace(",", "."));
      const x = porPan.get(n) || { cant: 0, notas: [] };
      x.cant += Number.isFinite(c) ? c : 0;
      const nota = String(p.nota || "").trim();
      if(nota && x.notas.indexOf(nota) < 0) x.notas.push(nota);
      porPan.set(n, x);
    }
  }
  for(const par of porPan){
    const nombre = par[0], x = par[1];
    partes.push(x.cant + " " + nombre +
      (x.notas.length ? " (" + x.notas.join(", ") + ")" : ""));
  }
  partes.push("", "Mila esker,", "Malato");
  return partes.join(SALTO);
}

function mandarPedidoProveedor(prov){
  const texto = textoPedidoProveedor(prov);
  if(!texto){
    ponerSync("error", "No hay nada de " + prov + " para mañana");
    return;
  }
  const tel = telefonoProveedor(prov);
  if(!tel){
    ponerSync("error", "No hay teléfono de " + prov);
    return;
  }
  window.open("https://wa.me/" + tel + "?text=" + encodeURIComponent(texto), "_blank");
}

/* LA PAPELERA DE ENCARGOS (D-333): lo borrado, el más reciente arriba */
function verBorradosEncargos(){ borradosVista = true; formEncargo = false; resumenEncargos = false; pinta(); }
function salirBorradosEncargos(){ borradosVista = false; pinta(); }

function pintaBorradosEncargos(){
  let html = `<h2 class="bloque">Encargos borrados` +
    `<small>el más reciente arriba · se puede recuperar</small></h2>`;
  html += `<div class="nueva-nota fila-tarea">
      <button class="btn-add-2" type="button" onclick="salirBorradosEncargos()">◀ Volver a encargos</button>
    </div>`;
  if(!(borradosEnc || []).length){
    return html + `<div class="lista"><div class="item"><span class="n">` +
      `No hay encargos borrados.</span></div></div>`;
  }
  html += `<div class="lista">`;
  const dd = (iso) => String(iso || "").slice(8, 10) + "/" + String(iso || "").slice(5, 7);
  (borradosEnc || []).forEach(x => {
    const cuando = String(x.borradoEl || "").replace(" ", " a las ");
    const por = x.borradoPor ? " · lo borró " + nombreDe(x.borradoPor) : "";
    const dias = x.tipo === "dia" ? "el " + dd(x.desde)
      : (x.tipo === "semana"
        ? "los " + (x.dias || []).map(d => DIAS_CORTOS[d]).join("") +
          " del " + dd(x.desde) + " al " + dd(x.hasta || x.desde)
        : "del " + dd(x.desde) + " al " + dd(x.hasta || x.desde));
    html += `<div class="item"><div class="cab-item"><span class="txt">` +
      `<b>${textoEncargo(x)}</b>` +
      `<span class="n">${dias}` +
      `${cuando ? " · borrado el " + escapaTexto(cuando) : ""}${por}</span></span></div>` +
      `<div class="pasarlo"><button class="btn-add" type="button" ` +
      `onclick="recuperarEncargo('${x.id}')">Recuperar</button></div></div>`;
  });
  return html + `</div>`;
}

async function recuperarEncargo(id){
  ponerSync("trabajando", "Recuperando el encargo…");
  try{
    const r = await fetch("/api/encargo-fecha-recuperar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, quien: quien.id })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    encargosFecha = d.encargosFecha || [];
    borradosEnc = d.borrados || [];
    ponerSync("ok", "Encargo recuperado");
  }catch(e){
    ponerSync("error", "No se pudo: " + e.message);
  }
  pinta();
}

/* LOS ENCARGOS DEL DÍA: los que llegan hoy y los que hay que pedir hoy (D-361) */
function encargosDelDia(f){
  f = fechaBuena(f);
  const llegan = encargosParaRecibir(f);
  /* Los que hay que pedir HOY, aunque se entreguen mañana o más adelante:
     si no se incluyen, el botón de arriba dice «Todo entregado» mientras
     siguen saliendo tarjetas de «PEDIR HOY». */
  const pedir = encargosParaPedir(f);
  return { llegan, pedir };
}

/* el resumen por proveedor y producto: «2 caseros» (D-361) */
function resumenPanHoy(f){
  const { llegan, pedir } = encargosDelDia(f);
  const salida = {};
  const meter = (e, fecha) => {
    const prov = e.que || "Varios";
    if(!salida[prov]) salida[prov] = {};
    const prods = productosDeE(e);
    const lista = prods.length ? prods : [{ nombre: e.t || "(sin nombre)", cantidad: 1 }];
    for(const p of lista){
      const n = String(p.nombre || "").trim();
      if(!n) continue;
      if(!salida[prov][n]) salida[prov][n] = { cantidad: 0, clientes: [] };
      const c = Number(p.cantidad);
      salida[prov][n].cantidad += Number.isFinite(c) ? c : 1;
      salida[prov][n].clientes.push({
        cliente: e.cliente || "—",
        cantidad: Number.isFinite(c) ? c : 1,
        estado: estadoEncargo(e, fecha).entregado ? "recogido"
               : estadoEncargo(e, fecha).recibido ? "recibido" : "sin llegar",
        id: e.id
      });
    }
  };
  llegan.forEach(e => meter(e, fechaBuena(f)));
  pedir.forEach(x => meter(x.e, x.para));
  return salida;
}

/* EL RESUMEN del pan de hoy: por proveedor y producto, y al abrir, quién (D-361) */
function htmlResumenHoy(f){
  const r = resumenPanHoy(f);
  const proveedores = Object.keys(r).sort();
  if(!proveedores.length) return "";
  let html = `<div class="lista">`;
  proveedores.forEach(prov => {
    html += `<div class="res-hoy-prov">${escapaTexto(prov)}</div>`;
    Object.keys(r[prov]).sort().forEach(nombre => {
      const x = r[prov][nombre];
      const clave = prov + "|" + nombre;
      const abierto = encHoyAbierto === clave;
      html += `<div class="res-hoy-fila" onclick="encHoyAbierto='${abierto ? "" : escapaTexto(clave)}'; pinta()">` +
        `<span class="res-hoy-nom">${abierto ? "▾" : "▸"} ${escapaTexto(nombre)}</span>` +
        `<span class="res-hoy-cant">${x.cantidad}</span></div>`;
      if(abierto){
        x.clientes.forEach(c => {
          html += `<div class="res-hoy-cli"><span>${escapaTexto(c.cliente)}</span>` +
            `<span>${c.cantidad} · ${c.estado}</span></div>`;
        });
      }
    });
  });
  return html + `</div>`;
}

/* ¿está entregado este encargo en su fecha? */
function encargoEntregado(e, fecha){
  return !!estadoEncargo(e, fecha).entregado;
}

/* el estado de los encargos de hoy: cuántos hay y cuántos faltan por entregar */
function estadoParaHoy(f){
  const { llegan, pedir } = encargosDelDia(f);
  const todos = llegan.map(e => ({ e: e, fecha: f }))
    .concat(pedir.map(x => ({ e: x.e, fecha: x.para })));
  const sin = todos.filter(x => !encargoEntregado(x.e, x.fecha));
  return { todos: todos, sin: sin.length, cuantos: todos.length };
}

/* EL DETALLE de hoy: primero lo que falta, y lo ya entregado abajo (D-364) */
function htmlDetalleHoy(f){
  const { llegan, pedir } = encargosDelDia(f);
  if(!llegan.length && !pedir.length) return "";
  const lista = llegan.map(e => ({ e: e, fecha: f, tipo: "llega" }))
    .concat(pedir.map(x => ({ e: x.e, fecha: x.para, tipo: "pedir" })));
  const faltan = lista.filter(x => !encargoEntregado(x.e, x.fecha));
  const hechos = lista.filter(x => encargoEntregado(x.e, x.fecha));
  let html = "";
  if(faltan.length){
    html += `<div class="enc-lista-cal">`;
    faltan.forEach(x => { html += filaEncargoCal(x.e, x.fecha, x.tipo); });
    html += `</div>`;
  }
  if(hechos.length){
    html += `<h2 class="bloque">Entregados` +
      `<small>${hechos.length} · abajo, para que no molesten</small></h2>` +
      `<div class="enc-lista-cal enc-lista-hechos">`;
    hechos.forEach(x => { html += filaEncargoCal(x.e, x.fecha, x.tipo); });
    html += `</div>`;
  }
  return html;
}

/* el bloque de «Para hoy» en el menú: dos botones y lo que se elija (D-363) */
/* EL RECUENTO, para verlo sin salir de donde estás (D-388) */
function bloqueRecuentoVer(){
  if(!recuentoVer) return "";
  const r = (recuentos || {})[recuentoVer] || null;
  const cifras = RECUENTO_CAMPOS.map(([campo, nombre]) => {
    const v = r && r[campo] !== undefined && r[campo] !== null && r[campo] !== ""
      ? r[campo] : "—";
    return `<span class="rec-ver-cifra"><b>${v}</b><small>${nombre}</small></span>`;
  }).join("");
  const quien = r ? `apuntado a las ${r.h || ""} por ${nombreDe(r.q)}` +
    (r.aprobado ? " · con visto bueno" : " · sin visto bueno") : "sin apuntar";
  return `<h2 class="bloque">Recuento del ${ddmm(recuentoVer)}` +
    `<small>lo que sobró del asador</small></h2>` +
    `<div class="lista"><div class="rec-ver">` +
    `<div class="rec-ver-cifras">${cifras}</div>` +
    `<p class="pista">${quien}</p>` +
    `<button class="btn-add-2" type="button" onclick="recuentoVer=''; pinta()">` +
    `✕ cerrar el recuento</button></div></div>`;
}

function bloqueParaHoyMenu(){
  /* el día que se mira: hoy por defecto, y se puede cambiar (D-381) */
  const f = (encHoyFecha && /^[0-9]{4}-[0-9]{2}-[0-9]{2}$/.test(encHoyFecha)) ? encHoyFecha : DIA;
  const esHoy = f === DIA;
  const st = estadoParaHoy(f);
  const cuando = esHoy ? "Para hoy" : "Para el " + ddmm(f);
  /* si hoy no hay nada, el botón no sale: no hay nada que mirar (D-364) */
  if(!st.cuantos && esHoy) return "";
  const texto = !st.cuantos ? `📅 ${cuando} · no hay nada`
    : st.sin === 0 ? `✓ Todo entregado`
    : `🔴 ${cuando} · ${st.sin} ${st.sin === 1 ? "pendiente" : "pendientes"}`;
  const clase = !st.cuantos ? "btn-para-hoy vacio"
    : st.sin === 0 ? "btn-para-hoy todo" : "btn-para-hoy";
  let html = `<div class="nueva-nota fila-tarea">` +
    `<button class="${clase}" type="button" onclick="encHoyMenu = encHoyMenu ? '' : 'elegir'; pinta()">` +
    `${texto}</button></div>`;
  if(!encHoyMenu) return html;
  /* el «ver otro día» sale SOLO al entrar en el botón: suelto confunde (D-390) */
  html += `<div class="nueva-nota fila-tarea ap-fecha">` +
    `<span class="pista">📅 ver otro día</span>` +
    `<input type="date" id="enc-hoy-fecha" value="${f}" ` +
    `onchange="encHoyFecha=this.value; encHoyMenu='resumen'; pinta()">` +
    (esHoy ? "" : `<button class="btn-add-2" type="button" ` +
      `onclick="encHoyFecha=''; pinta()">hoy</button>`) +
    `</div>`;
  html += `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2${encHoyMenu === "resumen" ? " activo" : ""}" type="button" ` +
    `onclick="encHoyMenu='resumen'; pinta()">📋 Resumen</button>` +
    `<button class="btn-add-2${encHoyMenu === "detalle" ? " activo" : ""}" type="button" ` +
    `onclick="encHoyMenu='detalle'; pinta()">📄 Detalle</button></div>`;
  const tirulo = esHoy ? "de hoy" : "del " + ddmm(f);
  if(encHoyMenu === "resumen"){
    html += `<h2 class="bloque">El resumen ${tirulo}` +
      `<small>por proveedor y producto</small></h2>` + htmlResumenHoy(f);
  }
  if(encHoyMenu === "detalle"){
    html += `<h2 class="bloque">El detalle ${tirulo}` +
      `<small>encargo a encargo</small></h2>` + htmlDetalleHoy(f);
  }
  return html;
}

function avisoTelEncargo(msg){
  const a = document.getElementById("enc-tel-aviso");
  if(a){ a.textContent = msg || ""; a.style.display = msg ? "block" : "none"; }
  const i = document.getElementById("enc-tel");
  if(i) i.style.borderColor = msg ? "#C62828" : "";
}

function bloqueFormEncargo(){
  if(resumenEncargos) return pintaResumenEncargos() || "";
  if(borradosVista) return pintaBorradosEncargos();
  const lunes = proximoLunes();
  const d = encDesde || fechaSel || lunes;
  let html = `<h2 class="bloque" id="enc-bloque">Encargos<small>lo que hay que tener un día</small></h2>`;
  if(!formEncargo){
    return html + `<div class="lista">
      <div class="nueva-nota fila-tarea">
        <button class="btn-add-2" type="button" onclick="abrirEncargoProveedor('zuaza')">Zuaza</button>
        <button class="btn-add-2" type="button" onclick="abrirEncargoProveedor('tahona')">Tahona</button>
        <button class="btn-add-2" type="button" onclick="abrirEncargoProveedor('panmalato')">PanMalato</button>
        <button class="btn-add-2" type="button" onclick="abrirEncargoProveedor('')">Varios</button>
        <button class="btn-add-2" type="button" onclick="resumenEncargos=true; pinta();">📋 Resumen por días</button>
        <button class="btn-add-2" type="button" onclick="verBorradosEncargos()">🗑 Borrados${borradosEnc.length ? " (" + borradosEnc.length + ")" : ""}</button>
      </div>
      <div class="nueva-nota fila-tarea">
        <button id="enc-nueva" class="btn-add-2" type="button"
                onclick="abrirEncargoProveedor('')">+ Añadir un encargo</button>
        <span class="pista">Si hay que pedirlo antes, saldrá un aviso el día de pedirlo</span>
      </div></div>`;
  }
  const deQuien = encEditando ? "Modificar encargo" : (encProveedor === "zuaza" ? "Pedido a Zuaza"
    : encProveedor === "tahona" ? "Pedido a la Tahona"
    : encProveedor === "panmalato" ? "Encargo de PanMalato"
    : "Encargo");
  html += `<div class="lista" id="enc-form"><div class="nueva-nota">
      <span class="pista" style="font-weight:700;flex:1 0 100%">${deQuien}</span>
      ${encProveedor
        ? `<div class="enc-lineas">` + encLineas.map((l, i) =>
            `<div class="enc-linea">
               <select id="enc-prod-${i}"
                       onchange="ponerLineaEnc(${i},'producto',this.value); saltarA('enc-cant-${i}')">
                 <option value="">Elige el producto…</option>
                 ${productosDeEncargo().map(n =>
                   `<option value="${n}"${l.producto === n ? " selected" : ""}>${n}</option>`).join("")}
               </select>
               <input type="number" min="0" inputmode="numeric" placeholder="Cantidad"
                      id="enc-cant-${i}"
                      value="${l.cantidad}" oninput="ponerLineaEnc(${i},'cantidad',this.value)"
                      style="flex:0 1 100px">
               ${encLineas.length > 1
                 ? `<button class="nota-x" type="button" title="Quitar este producto"
                            onclick="quitarLineaEnc(${i})">✕</button>` : ""}
               <input type="text" class="enc-nota-linea" maxlength="200"
                      id="enc-nota-${i}"
                      placeholder="Nota de este producto (opcional)"
                      value="${escapaTexto(l.nota || "")}"
                      oninput="ponerLineaEnc(${i},'nota',this.value)">
             </div>`).join("") +
           `<button class="btn-add-2" type="button" onclick="anadirLineaEnc()">+ otro producto</button>
            </div>`
        : `<input type="text" id="enc-que" maxlength="200" placeholder="Qué es (1 txapata, 25 pollos…)"
             oninput="encQue=this.value" value="${encQue}">`}
      <input type="text" id="enc-cli" maxlength="60" placeholder="Para quién"
             oninput="encCliente=this.value" value="${encCliente}" style="flex:0 1 130px">
    </div>
    <div class="nueva-nota">
      <input type="tel" id="enc-tel" maxlength="15" inputmode="tel"
             placeholder="Teléfono (9 números)"
             oninput="encTelefono=this.value; avisoTelEncargo('')"
             value="${escapaTexto(encTelefono)}">
      <div id="enc-tel-aviso" class="aviso-mini"
           style="display:none;color:#B03030;font-size:11px;flex:1 0 100%;margin-top:4px"></div>
    </div>
    ${encProveedor ? `<div class="nueva-nota">
      <input type="text" id="enc-nota" maxlength="300" placeholder="Observaciones del encargo (para todos)"
             oninput="encNota=this.value" value="${encNota}">
    </div>` : ""}
    <div class="nueva-nota">
      <select id="enc-tipo" onchange="encTipo=this.value; pinta();">
        <option value="dia"${encTipo==="dia"?" selected":""}>Un día</option>
        <option value="rango"${encTipo==="rango"?" selected":""}>Todos los días</option>
        <option value="semana"${encTipo==="semana"?" selected":""}>Varios días de la semana</option>
      </select>
      <input type="date" id="enc-desde" onchange="encDesde=this.value" value="${d}">
      ${encTipo === "dia" ? "" : `<span class="pista">hasta</span>
        <input type="date" id="enc-hasta" onchange="encHasta=this.value" value="${encHasta || d}">`}
    </div>`;
  if(encTipo === "semana"){
    html += `<div class="nueva-nota"><span class="pista">Los días:</span>` +
      DIAS_CORTOS.map((n, i) =>
        `<button class="dia-btn enc-dia${encDias.includes(i) ? " hoy" : ""}" type="button"
                 onclick="alternarDiaEnc(${i})">${n}</button>`).join("") + `</div>`;
  }
  html += `<div class="nueva-nota">
      <span class="pista">¿Hay que pedirlo?</span>
      <select id="enc-antes" onchange="encAntes=this.value">
        <option value="0"${encAntes==="0"?" selected":""}>No, ya está en la tienda</option>
        <option value="1"${encAntes==="1"?" selected":""}>Sí, 1 día antes</option>
        <option value="2"${encAntes==="2"?" selected":""}>Sí, 2 días antes</option>
        <option value="3"${encAntes==="3"?" selected":""}>Sí, 3 días antes</option>
        <option value="7"${encAntes==="7"?" selected":""}>Sí, 1 semana antes</option>
      </select>
      <span class="pista">lo pide</span>
      <select id="enc-pide" onchange="encPide=this.value">
        <option value="coordinacion"${encPide==="coordinacion"?" selected":""}>Coordinación</option>
        <option value="gerencia"${encPide==="gerencia"?" selected":""}>Jefa</option>
        <option value="tienda"${encPide==="tienda"?" selected":""}>Tienda</option>
      </select>
    </div>
    <div class="nueva-nota" style="border:none">
      <button id="enc-add" class="btn-add" type="button"
              onclick="guardarEncargo()">${encEditando ? "Guardar cambios" : "Añadir el encargo"}</button>` +
      (encEditando ? ` <button class="btn-add-2" type="button" onclick="cerrarEncargoForm()">Cancelar</button>` : ``) + `
    </div></div>`;
  return html;
}

function abrirEncargoProveedor(c){
  encProveedor = (c === "zuaza" || c === "tahona" || c === "panmalato") ? c : "";
  encQue = "";
  encLineas = [{ producto: "", cantidad: "", nota: "" }];
  encEditando = "";
  encNota = ""; encCliente = ""; encTelefono = ""; encTipo = "dia"; encDesde = ""; encHasta = "";
  encDias = []; encAntes = (encProveedor === "panmalato" ? "0" : "1"); encPide = "coordinacion";
  formEncargo = true;
  saltarAlCampo(c ? "#enc-prod-0" : "#enc-que");
  pinta();
}

/* Cancelar la modificación: se cierra el formulario y se olvida el encargo */
function cerrarEncargoForm(){
  encEditando = "";
  formEncargo = false;
  pinta();
}

/* Modificar un encargo: se abre su formulario con lo que ya tiene */
function abrirEncargoEditar(id){
  const e = (encargosFecha || []).find(x => String(x.id) === String(id));
  if(!e) return;
  encEditando = e.id;
  encProveedor = e.que === "Zuaza" ? "zuaza"
    : e.que === "Tahona" ? "tahona"
    : e.que === "PanMalato" ? "panmalato" : "";
  encQue = encProveedor ? "" : String(e.que || "");
  encCliente = String(e.cliente || "");
  encTelefono = String(e.telefono || "");
  encTipo = ["dia", "rango", "semana"].includes(e.tipo) ? e.tipo : "dia";
  encDesde = String(e.desde || "");
  encHasta = String(e.hasta || "");
  encDias = (e.dias || []).map(Number);
  encAntes = String(e.antelacion || 0);
  encPide = String(e.quienPide || "coordinacion");
  encNota = String(e.nota || "");
  const ps = productosDeE(e);
  encLineas = ps.length
    ? ps.map(p => ({
        producto: String(p.nombre || ""),
        cantidad: (p.cantidad === null || p.cantidad === undefined) ? "" : String(p.cantidad),
        nota: String(p.nota || "")
      }))
    : [{ producto: "", cantidad: "", nota: "" }];
  formEncargo = true;
  saltarAlCampo(encProveedor ? "#enc-prod-0" : "#enc-que");
  /* el formulario vive en el calendario: se abre ahí */
  tab = "calendario"; calBloque = "encargos";
  pintaTabs();
  pinta();
  guardaVista();
}

function alternarDiaEnc(i){
  encDias = encDias.includes(i) ? encDias.filter(x => x !== i) : encDias.concat([i]);
  pinta();
}

/* -------------------------------------------- los productos del encargo
   Uno o varios. Se guarda lo que se escribe sin repintar, para no perder el
   foco; al añadir o quitar una línea sí se repinta. */
function ponerLineaEnc(i, campo, valor){
  if(!encLineas[i]) return;
  encLineas[i][campo] = valor;
}

function anadirLineaEnc(){
  if(encLineas.length >= 20) return;
  encLineas = encLineas.concat([{ producto: "", cantidad: "", nota: "" }]);
  pinta();
}

function quitarLineaEnc(i){
  encLineas = encLineas.filter((_, k) => k !== i);
  if(!encLineas.length) encLineas = [{ producto: "", cantidad: "", nota: "" }];
  pinta();
}

async function guardarEncargo(){
  const tipo = valorDe("enc-tipo", encTipo) || "dia";
  const d = valorDe("enc-desde", encDesde) || fechaSel;
  const hastaPedida = valorDe("enc-hasta", encHasta) || "";
  /* si es semanal y no se pone fin, llega hasta el domingo (D-382) */
  const hasta = (tipo === "semana" && (!hastaPedida || hastaPedida <= d))
    ? finDeLaSemana(d) : (hastaPedida || d);
  /* si es de un proveedor, «qué es» guarda el nombre del proveedor y los
     productos van en su lista: uno o varios, cada uno con su cantidad.
     Un encargo con tres productos es UN encargo, no tres. */
  const nombreProveedor = encProveedor === "zuaza" ? "Zuaza"
    : encProveedor === "tahona" ? "Tahona"
    : encProveedor === "panmalato" ? "PanMalato" : "";
  let lineas = [];
  let que = "";
  if(nombreProveedor){
    lineas = encLineas.map(l => {
      const nombre = String(l.producto || "").trim();
      const c = String(l.cantidad === null || l.cantidad === undefined ? "" : l.cantidad).trim();
      /* la nota de ESTE producto: «sin sal», «cortado»... */
      const nota = String(l.nota || "").trim();
      return { nombre: nombre, cantidad: c === "" ? null : Number(c), nota: nota };
    }).filter(l => l.nombre && !Number.isNaN(l.cantidad));
    if(!lineas.length){ ponerSync("error", "Elige al menos un producto"); return; }
  } else {
    que = String(valorDe("enc-que", encQue) || "").trim();
    if(!que){ ponerSync("error", "Escribe qué es"); return; }
  }
  const telTexto = String(valorDe("enc-tel", encTelefono) || "").trim();
  const telLimpio = telTexto.replace(/[\s.\-()]/g, "");
  if(telTexto && !/^\d{9}$/.test(telLimpio)){
    avisoTelEncargo("El teléfono debe tener 9 números");
    const ti = document.getElementById("enc-tel"); if(ti) ti.focus();
    return;
  }
  const cuerpo = {
    quien: quien.id, que: (nombreProveedor || que),
    cliente: String(valorDe("enc-cli", encCliente) || "").trim(),
    telefono: telLimpio || undefined,
    tipo: tipo,
    desde: d, hasta: tipo === "dia" ? d : hasta,
    dias: tipo === "semana" ? encDias : [],
    antelacion: Number(valorDe("enc-antes", encAntes)) || 0,
    quienPide: valorDe("enc-pide", encPide) || "coordinacion",
    producto: lineas.length ? lineas[0].nombre : undefined,
    cantidad: lineas.length && lineas[0].cantidad !== null ? lineas[0].cantidad : undefined,
    productos: lineas.length ? lineas : undefined,
    nota: encProveedor ? String(valorDe("enc-nota", encNota) || "").trim() : undefined
  };
  ponerSync("trabajando", encEditando ? "Guardando los cambios…" : "Guardando el encargo…");
  try{
    const editando = !!encEditando;
    if(editando) cuerpo.id = encEditando;
    const r = await fetch(editando ? "/api/encargo-fecha-editar" : "/api/encargo-fecha", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo)
    });
    const res = await r.json();
    if(!r.ok) throw new Error(res.error || ("HTTP " + r.status));
    encargosFecha = res.encargosFecha || [];
    formEncargo = false; encQue = ""; encCliente = ""; encTelefono = "";
    encProveedor = ""; encLineas = [{ producto: "", cantidad: "", nota: "" }]; encNota = "";
    encEditando = "";
    ponerSync("ok", editando ? "Encargo modificado" : "Encargo añadido");
  }catch(e){
    ponerSync("error", "No se pudo: " + e.message);
  }
  pinta();
}

function bloqueSinDia(pre){
  const arr = sinDia(pre);
  if(!arr.length) return "";
  let html = `<h2 class="bloque bloque-arrastre">SIN HACER<small>${
    arr.length} ${arr.length===1?"tarea":"tareas"} · sin día</small></h2><div class="lista">`;
  arr.forEach((a, i)=>{
    const k = "arr" + i;
    ARR[k] = a;
    const partes = a.partes || [];
    const hp = a.hechasN;
    const completa = partes.length ? hp === partes.length : hechaEn(a.f, a.k);
    const parcial = partes.length && hp > 0 && hp < partes.length;
    let sub = "";
    if(partes.length){
      sub = `<div class="partes">` + partes.map((p, j)=>
        `<div class="parte ${hechaEn(a.f, a.k+"."+j)?"hecha":""}" data-parte="${k+"."+j}">
           <span class="pc"></span><span>${p}</span></div>`).join("") + `</div>`;
    }
    const dias = Math.round((new Date(fechaSel) - new Date(a.f)) / 86400000);
    const etiqueta = DIAS.find(x=>x[0]===semanaDe(a.f))[1] + " " + bonito(a.f) +
      (dias === 1 ? " · de ayer" : " · hace " + dias + " días");
    const tag = partes.length ? `<span class="tag">${hp} / ${partes.length} partes</span>` : "";
    const n = a.t.n ? `<span class="n">${a.t.n}</span>` : "";
    const abierto = PICK[k];
    const menu = abierto ? menuPasar(a, k) : "";
    html += `<div class="item ${completa?"hecha":""} ${hechaEn(a.f,"ab:"+a.k)?"abierta":""}"
        data-k="${k}">
        <div class="cab-item"><span class="caja ${parcial?"parcial":""}"></span>
        <span class="txt"><b>${a.t.t}</b>${tag}${n}
        <span class="arrastre-de">${etiqueta}</span></span></div>
        <div class="pasarlo"><button class="btn-pasar" data-pasar="${k}">
          ¿Para cuándo lo pasas?</button></div>${menu}${sub}</div>`;
  });
  return html + "</div>";
}

/* Las que ya tienen día: salen en su día, con la marca de donde vienen. */
/* el recuento del asador del lunes, pendiente hasta que se haga (D-412) */
function bloqueRecuentoPendiente(){
  if(puestoQueSeHace() !== "tienda") return "";
  if(semanaDe(fechaSel) === "LUN") return "";   /* el lunes ya sale en su bloque */
  const P = DATOS.tienda[(tab === "tarde") ? "tarde" : "manana"];
  const lista = (P.porDia && P.porDia.LUN) || [];
  const idx = lista.findIndex(x => x && x.recuento);
  if(idx < 0) return "";
  const lunes = lunesDe(fechaSel);
  if((recuentos || {})[lunes]) return "";        /* ya está hecho */
  const ta = lista[idx];
  const k = (tab === "tarde" ? "t" : "m") + "d" + idx;
  REG[k] = ta; NOMBRES_K[k] = String(ta.t || "");
  return `<h2 class="bloque bloque-pasadas">Recuento del asador` +
    `<small>pendiente del lunes ${ddmm(lunes)} · hasta que se haga</small></h2>` +
    `<div class="lista">` + filaRecuento(k, ta) + `</div>`;
}

function bloquePasadas(){
  const arr = pasadasA();
  if(!arr.length) return "";
  let html = `<h2 class="bloque bloque-pasadas">Pasadas a este día<small>${
    arr.length} ${arr.length===1?"tarea":"tareas"}</small></h2><div class="lista">`;
  arr.forEach((a, i)=>{
    const k = "pas" + i;
    PAS[k] = a;
    const partes = a.partes || [];
    const hp = a.hechasN;
    const completa = partes.length ? hp === partes.length : hechaEn(a.f, a.k);
    const parcial = partes.length && hp > 0 && hp < partes.length;
    let sub = "";
    if(partes.length){
      sub = `<div class="partes">` + partes.map((p, j)=>
        `<div class="parte ${hechaEn(a.f, a.k+"."+j)?"hecha":""}" data-parte="${k+"."+j}">
           <span class="pc"></span><span>${p}</span></div>`).join("") + `</div>`;
    }
    const etiqueta = "venía del " + DIAS.find(x=>x[0]===semanaDe(a.f))[1] + " " + bonito(a.f);
    const tag = partes.length ? `<span class="tag">${hp} / ${partes.length} partes</span>` : "";
    const n = a.t.n ? `<span class="n">${a.t.n}</span>` : "";
    html += `<div class="item ${completa?"hecha":""} ${hechaEn(a.f,"ab:"+a.k)?"abierta":""}"
        data-k="${k}">
        <div class="cab-item"><span class="caja ${parcial?"parcial":""}"></span>
        <span class="txt"><b>${a.t.t}</b>${tag}${n}
        <span class="venia">${etiqueta}</span></span></div>${sub}</div>`;
  });
  return html + "</div>";
}

/* El menú de «¿para cuándo?» */
function menuPasar(a, k){
  const man = sumarDias(DIA, 1);
  const dos = sumarDias(DIA, 2);
  const opciones = [];
  if(puestoQueSeHace() === "tienda"){
    opciones.push([`Mañana por la mañana · ${bonito(man)}`, { f: man, t: "manana" }]);
    opciones.push([`Mañana por la tarde · ${bonito(man)}`, { f: man, t: "tarde" }]);
  } else {
    opciones.push([`Mañana · ${bonito(man)}`, { f: man }]);
  }
  opciones.push([`Dentro de dos días · ${bonito(dos)}`, { f: dos, t: tab }]);
  opciones.push(["La próxima vez que yo vuelva", { proxima: true, q: quien.id }]);

  let html = `<div class="menu-pasar">`;
  /* Cada opción lleva SU clave y SU destino escritos en el propio botón.
     Antes se buscaban en ARR[] y OPC[k] al pulsar; si esa búsqueda fallaba,
     el manejador hacía `return` y no pasaba NADA, sin ningún aviso. */
  const claveDeEsta = claveEn(a.f, a.k);
  opciones.forEach(([texto, destino], j)=>{
    html += `<button class="op-pasar" data-clave="${claveDeEsta}"` +
      ` data-destino='${JSON.stringify(destino)}'>${texto}</button>`;
  });
  html += `<div class="otro-dia"><span>Otro día:</span>
    <input type="date" class="inp-pasar" data-clave="${claveDeEsta}" min="${DIA}"></div>`;
  html += `</div>`;
  OPC[k] = opciones;
  return html;
}

/* La gerencia no tiene pestañas: tiene una bandeja. */
function pintaTabs(){
  const c = document.getElementById("tabs"); c.innerHTML = "";
  const s = document.getElementById("subopciones"); s.innerHTML = "";
  /* sin barra de pestañas: un solo botón para volver al menú, para todos */
  tab = tab || "menu";
  if(tab === "menu") return;
  const b = document.createElement("button");
  b.className = "tab" + (prestado ? " tab-prestado" : "");
  b.type = "button";
  const esResumen = (tab === "resumen-ventas");
  b.textContent = prestado
    ? "◀ Salir de " + (NOMBRE_PUESTO[prestado] || prestado)
    : (esResumen ? "◀ En el Asador" : "◀ Menú");
  b.addEventListener("click", ()=>{
    if(esResumen && !prestado){ volverAEnElAsador(); return; }
    tab = "menu"; prestado = ""; pintaTabs(); pinta(); guardaVista();
  });
  c.appendChild(b);
  return;
  const lista = [];
  lista.forEach(([k,n])=>{
    const b = document.createElement("button");
    b.className = "tab"; b.type = "button"; b.textContent = n;
    b.setAttribute("aria-pressed", k === tab);
    b.addEventListener("click", ()=>{ tab = k; pintaTabs(); pinta(); });
    c.appendChild(b);
  });
  if(tab === "apertura"){
    const d = document.createElement("div"); d.className = "subtabs";
    Object.entries(DATOS.coordinacion.apertura).forEach(([k, v])=>{
      const b = document.createElement("button");
      b.className = "st"; b.type = "button";
      b.textContent = v.nombre + " · abre " + v.abre;
      b.setAttribute("aria-pressed", k === patron);
      b.addEventListener("click", ()=>{ patron = k; pintaTabs(); pinta(); });
      d.appendChild(b);
    });
    s.appendChild(d);
  }
  if(tab === "dia" ||
     (quien.puesto === "gerencia" && tab === "general") ||
     (quien.puesto === "tienda" && tab !== "cierre")){
    const d = document.createElement("div"); d.className = "fechas";

    const ant = document.createElement("button");
    ant.className = "dia-btn"; ant.type = "button"; ant.textContent = "◀";
    ant.title = "Día anterior";
    ant.addEventListener("click", ()=>{ fechaSel = sumarDias(fechaSel, -1); pintaTabs(); pinta(); });
    d.appendChild(ant);

    const inp = document.createElement("input");
    inp.type = "date"; inp.className = "fecha-inp"; inp.value = fechaSel;
    inp.addEventListener("change", ()=>{ if(inp.value){ fechaSel = inp.value; pintaTabs(); pinta(); } });
    d.appendChild(inp);

    const sig = document.createElement("button");
    sig.className = "dia-btn"; sig.type = "button"; sig.textContent = "▶";
    sig.title = "Día siguiente";
    sig.addEventListener("click", ()=>{ fechaSel = sumarDias(fechaSel, 1); pintaTabs(); pinta(); });
    d.appendChild(sig);

    const hoy = document.createElement("button");
    hoy.className = "dia-btn" + (fechaSel === DIA ? " hoy" : "");
    hoy.type = "button"; hoy.textContent = "Hoy";
    hoy.addEventListener("click", ()=>{ fechaSel = DIA; pintaTabs(); pinta(); });
    d.appendChild(hoy);

    const mes = document.createElement("button");
    mes.className = "dia-btn"; mes.type = "button"; mes.textContent = "Mes";
    mes.title = "Ver el mes entero";
    mes.addEventListener("click", ()=>{ verMes(); });
    d.appendChild(mes);

    s.appendChild(d);
  }
}

/* Una rejilla del mes: se pincha un día y se va a él. */
function verMes(){
  const c = document.getElementById("cuerpo");
  const [a, m] = fechaSel.split("-").map(Number);
  const primero = new Date(a, m - 1, 1);
  const dias = new Date(a, m, 0).getDate();
  const hueco = (primero.getDay() + 6) % 7;   // lunes = 0
  let h = `<h2 class="bloque">${["enero","febrero","marzo","abril","mayo","junio","julio",
    "agosto","septiembre","octubre","noviembre","diciembre"][m-1]} de ${a}` +
    `<small>pincha un día</small></h2><div class="mes">`;
  ["L","M","X","J","V","S","D"].forEach(x => h += `<div class="mes-cab">${x}</div>`);
  for(let i = 0; i < hueco; i++) h += `<div></div>`;
  for(let d = 1; d <= dias; d++){
    const f = `${a}-${String(m).padStart(2,"0")}-${String(d).padStart(2,"0")}`;
    const clases = "mes-dia" + (f === DIA ? " hoy" : "") + (f === fechaSel ? " sel" : "");
    h += `<div class="${clases}" data-f="${f}">${d}</div>`;
  }
  h += `</div>`;
  c.innerHTML = h;
  c.querySelectorAll(".mes-dia").forEach(el=>{
    el.addEventListener("click", ()=>{ fechaSel = el.dataset.f; pintaTabs(); pinta(); });
  });
}

/* Cómo se llama cada uno en pantalla. La oficina no dice «gerencia»:
   dice dónde está, que es la entreplanta. */
function nombreDe(id){
  const s = String(id || "");
  if(!s) return "";
  if(s.startsWith("ge")) return "Jefa";
  const m = s.match(/^([a-z]+)([0-9]+)$/);
  if(!m) return s;
  if(m[1] === "op") return "Tienda " + m[2];
  if(m[1] === "co") return "Coordinadora " + m[2];
  if(m[1] === "as") return (INICIALES && INICIALES[s] && INICIALES[s].ini) || ("Asador " + m[2]);
  return s;
}
/* ------------------------------------------- EL CALENDARIO LABORAL (D-321)
   Cada una ve su horario, día por día, con los turnos de verdad.
   Las horas de entrada y salida salen de la leyenda del Excel de plantillas. */
let mesLaboral = "";   /* "2026-12" · vacío = el mes de hoy */

const TRAMOS = {
  tienda: {
    A: { 3.5: "11:00–14:30", 5: "9:30–14:30", 4.5: "10:30–15:00" },
    B: { 3.5: "11:00–14:30", 4.5: "17:00–21:30" },
    C: { 4.5: "17:00–21:30", 10.5: "9–15 · 17–21:30" }
  },
  coordinacion: { 7.5: "7:00–14:30", 6.5: "7:00–13:30", 6: "9:00–15:00",
                  7: "8:00–15:00", 5: "10:00–15:00", 3: "9:00–12:00" },
  gerencia: { 7.5: "7:00–14:30", 7: "8:00–15:00", 2: "8:00–10:00" }
};

/* el verano: junio, julio, agosto y la primera quincena de septiembre (D-330) */
function esVerano(f){
  const fecha = String(fechaBuena(f) || "");
  const m = Number(fecha.slice(5, 7)), d = Number(fecha.slice(8, 10));
  return m === 6 || m === 7 || m === 8 || (m === 9 && d <= 15);
}
/* ---------------------------------------- CUADRANTE 2026 Y EDICIONES PUBLICADAS
   La app lleva incrustado el cuadrante base anual (rotación + verano real).
   Encima se aplican las ediciones que la Jefa haya publicado. Los días fuera
   de 2026 siguen usando la rotación base de siempre. */
let TURNOS_PUBLICADOS = {};
/* Novedades: noticias/promociones que da de alta la Jefa. */
let NOVEDADES = [];
let NOVEDADES_CARGADAS = false;
let NOV_VISTA = "listado";
let NOV_FORM = null;
let NOV_BORRAR = "";
const CUADRO = (DATOS.turnos && DATOS.turnos.cuadrante) || null;
const CUADRO_DIAS = {};
if (CUADRO && Array.isArray(CUADRO.semanas)){
  for (const s of CUADRO.semanas){
    const p = String(s.inicio || '').split('-').map(Number);
    if (p.length !== 3) continue;
    for (let i = 0; i < 7; i++){
      const d = new Date(p[0], p[1] - 1, p[2] + i);
      const f = d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' +
                String(d.getDate()).padStart(2, '0');
      CUADRO_DIAS[f] = { semana: s, dia: i };
    }
  }
}
function personaDeCuadro(puesto, numero){
  if (puesto === 'tienda') return 'OP ' + numero;
  if (puesto === 'coordinacion') return 'COORD ' + numero;
  if (puesto === 'gerencia') return 'YO';
  return '';
}
function celdaCuadro(puesto, numero, fecha){
  const ref = CUADRO_DIAS[fecha];
  if (!ref) return null;
  const persona = personaDeCuadro(puesto, numero);
  if (!persona) return null;
  const fila = (ref.semana.filas || []).find(f => f.persona === persona);
  if (!fila || !Array.isArray(fila.dias)) return null;
  const base = fila.dias[ref.dia] || null;
  const semana = TURNOS_PUBLICADOS && TURNOS_PUBLICADOS[ref.semana.id];
  const porPersona = semana && semana[persona];
  const cambiada = porPersona && porPersona[ref.dia];
  return cambiada || base;
}
function horaCuadro(h){
  return String(h || '').replace(/^0/, '').replace(/:00$/, '');
}
function tramosCuadro(tramos){
  return (tramos || []).map(tr => horaCuadro(tr.ini) + '–' + horaCuadro(tr.fin)).join(' · ');
}
async function cargarTurnosPublicados(){
  try {
    const r = await fetch('/api/turnos', { cache: 'no-store' });
    if (!r.ok) return false;
    const d = await r.json();
    if (!d || !d.ok) return false;
    TURNOS_PUBLICADOS = (d.publicado && d.publicado.ediciones) || {};
    return true;
  } catch (e) { return false; }
}

function tramoDe(puesto, t, fecha, numero){
  if (t && t.usaCuadro) return tramosCuadro(t.tramos || []);
  const tabla = TRAMOS[puesto] || {};
  let tramo = (puesto === "tienda")
    ? ((tabla[t.clave] || {})[t.horas] || "")
    : (tabla[t.horas] || "");
  if(!tramo) return "";
  const f = fechaBuena(fecha);
  if(!f) return tramo;
  const wd = new Date(f + "T12:00:00").getDay();   /* 0 domingo · 6 sábado */
  /* la Tienda 1, el lunes de mañana, entra a las 11:30 (D-332) */
  if(puesto === "tienda" && Number(numero) === 1 && wd === 1 && /^11:00/.test(tramo)){
    return "11:30–14:30";
  }
  if(!esVerano(f)) return tramo;
  if(puesto === "tienda"){
    /* de tarde: de lunes a sábado 17:30–21:30; domingos y festivos 17:00–21:30 */
    if(/^17:00/.test(tramo) && wd !== 0 && !esFestivo(f)) return "17:30–21:30";
    return tramo;
  }
  /* coordinación y Jefa: de lunes a viernes, si entran a las 7, entran a las 8 */
  if(wd >= 1 && wd <= 5 && /^7:00/.test(tramo)) return "8:00" + tramo.slice(4);
  return tramo;
}
function horasTexto(n){
  return String(Math.round(n * 10) / 10).replace(".", ",");
}
function moverMesLaboral(n){
  const base = mesLaboral || String(DIA).slice(0, 7);
  const p = base.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1 + n, 1);
  mesLaboral = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
  pinta();
  guardaVista();
}
function miFicha(){
  return {
    puesto: quien.puesto,
    numero: (quien.puesto === "gerencia") ? 1 : quien.numero,
    nombre: nombreDe(quien.id) || NOMBRE_PUESTO[quien.puesto] || ""
  };
}
/* el tipo de día, para el color: mañana, tarde, finde, libre o vacaciones */
function tipoDeDia(puesto, t, fecha){
  if(!t || !t.trabaja) return "libre";
  const tramo = tramoDe(puesto, t, fecha);
  const d = new Date(fecha + "T12:00:00");
  if(d.getDay() === 0) return "finde";
  if(/17:00|21:30/.test(tramo)) return "tarde";
  return "manana";
}
/* en qué semana del ciclo estamos: 1-3 en tienda, 1-4 en coordinación y Jefa */
function semanaCiclo(puesto, fecha){
  const T = DATOS.turnos;
  const f = fechaBuena(fecha);
  if(puesto === "tienda"){
    const semanas = Math.floor((new Date(f + "T12:00:00") -
                    new Date(T.tiendaAncla + "T12:00:00")) / (7 * 86400000));
    return ((((semanas + (T.tiendaSemanaAncla - 1)) % 3) + 3) % 3) + 1;
  }
  const semanas = Math.floor((new Date(f + "T12:00:00") -
                  new Date(T.cicloAncla + "T12:00:00")) / (7 * 86400000));
  return (((semanas % 4) + 4) % 4) + 1;
}
function isoDe(d){ return d.toLocaleDateString("en-CA"); }
/* en festivo se trabaja con el horario de domingo, según el turno que toque */
function horarioFestivo(puesto, tipo){
  if(puesto === "tienda"){
    if(tipo === "tarde") return "17:00–21:30";
    if(tipo === "finde") return "9–15 · 17–21:30";
    return "9:00–15:00";
  }
  return "8:00–15:00";
}
/* ---------------------------------------- LOS FESTIVOS DE CUALQUIER AÑO (D-328)
   Los fijos (nacionales y locales) van por día y mes; los de Semana Santa
   se calculan con el domingo de Pascua. Así enero también tiene los suyos. */
function domingoPascua(anio){
  const a = anio % 19, b = Math.floor(anio / 100), c = anio % 100;
  const d = Math.floor(b / 4), e = b % 4, f = Math.floor((b + 8) / 25);
  const g = Math.floor((b - f + 1) / 3);
  const h = (19 * a + b - d - g + 15) % 30;
  const i = Math.floor(c / 4), k = c % 4;
  const l = (32 + 2 * e + 2 * i - h - k) % 7;
  const m = Math.floor((a + 11 * h + 22 * l) / 451);
  const mes = Math.floor((h + l - 7 * m + 114) / 31);
  const dia = ((h + l - 7 * m + 114) % 31) + 1;
  return new Date(anio, mes - 1, dia);
}
const FESTIVOS_CACHE = {};
function festivosDe(anio){
  if(FESTIVOS_CACHE[anio]) return FESTIVOS_CACHE[anio];
  const fijos = (DATOS.gerencia && DATOS.gerencia.festivosFijos) || {};
  const salida = Object.keys(fijos).map(mmdd =>
    ({ f: anio + "-" + mmdd, nombre: fijos[mmdd] }));
  const pascua = domingoPascua(anio);
  const sumar = (n, nombre) => {
    const d = new Date(pascua); d.setDate(d.getDate() + n);
    salida.push({ f: isoDe(d), nombre: nombre });
  };
  sumar(-3, "Jueves Santo"); sumar(-2, "Viernes Santo"); sumar(1, "Lunes de Pascua");
  salida.sort((a, b) => a.f.localeCompare(b.f));
  FESTIVOS_CACHE[anio] = salida;
  return salida;
}
function festivoDe(f){
  const fecha = String(fechaBuena(f) || "");
  if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(fecha)) return null;
  return festivosDe(Number(fecha.slice(0, 4))).find(x => x.f === fecha) || null;
}
/* los festivos van del mismo color que los domingos (D-323) */
function esFestivo(f){ return !!festivoDe(f); }
function nombreFestivo(f){ return (festivoDe(f) || {}).nombre || ""; }
/* los días que la TIENDA CIERRA: no trabaja nadie (D-325) */
function diaCerrado(f){
  const mmdd = String(fechaBuena(f) || "").slice(5);
  return mmdd === "12-25" || mmdd === "01-01";
}

function pintaAsadorLaboral(){
  const c = document.getElementById("cuerpo");
  const s = document.getElementById("sub");
  const mes = mesLaboral || String(DIA).slice(0, 7);
  const p = mes.split("-").map(Number);
  const primero = new Date(p[0], p[1] - 1, 1);
  const ultimo = new Date(p[0], p[1], 0);
  const hueco = (primero.getDay() + 6) % 7;
  const tituloMes = (MESES[p[1] - 1] || "") + " " + p[0];
  let html = `<div class="ger-cab"><b>Calendario laboral · ${tituloMes}</b>` +
    `<span>Asador</span></div>` +
    `<div class="notas-barra">` +
    `<button class="btn-add-2" type="button" onclick="moverMesLaboral(-1)">◀ mes</button>` +
    `<button class="btn-add-2" type="button" onclick="mesLaboral=''; pinta();">este mes</button>` +
    `<button class="btn-add-2" type="button" onclick="moverMesLaboral(1)">mes ▶</button>` +
    `</div><div class="mes">`;
  ["L","M","X","J","V","S","D"].forEach(x => { html += `<div class="mes-cab">${x}</div>`; });
  for(let i = 0; i < hueco; i++) html += `<div></div>`;
  for(let d = 1; d <= ultimo.getDate(); d++){
    const f = p[0] + "-" + String(p[1]).padStart(2, "0") + "-" + String(d).padStart(2, "0");
    const activo = esDiaAsador(f);
    const fest = esFestivoAsador(f);
    let cl = "mes-dia";
    if(f === DIA) cl += " hoy";
    if(f === fechaSel) cl += " sel";
    if(activo) cl += " asador";
    if(fest) cl += " festivo";
    html += `<div class="${cl}" title="${activo ? (fest ? "Festivo · Asador activo" : "Fin de semana · Asador activo") : "Asador no activo"}">${d}</div>`;
  }
  html += `</div>`;
  html += `<div class="asador-legend"><span><i class="asador"></i> sábados y domingos</span>` +
    `<span><i class="festivo"></i> festivos</span></div>`;
  const festMes = (FESTIVOS_ASADOR_INFO || []).filter(x => x.f.slice(0, 7) === mes);
  if(festMes.length){
    html += `<div class="lista"><div class="item"><div class="cab-item" style="cursor:default"><span class="txt">` +
      `<b>Festivos de ${MESES[p[1] - 1] || mes}</b><span class="n">` +
      festMes.map(x => ddmm(x.f) + (x.nombre ? " · " + x.nombre : "")).join(" · ") +
      `</span></span></div></div></div>`;
  }
  html += `<p class="pista">El Asador solo está activo sábados, domingos y los festivos que das de alta en la app del Asador (Cocina). ` +
    `Hoy: ${esDiaAsadorHoy() ? "activo" : "no activo"}.</p>`;
  c.innerHTML = html;
  if(s) s.textContent = "Calendario laboral · Asador";
}

function pintaLaboral(){
  if(quien.puesto === "asador"){ pintaAsadorLaboral(); return; }
  const c = document.getElementById("cuerpo");
  const yo = miFicha();
  const mes = mesLaboral || String(DIA).slice(0, 7);
  const p = mes.split("-").map(Number);
  const tituloMes = (MESES[p[1] - 1] || "") + " " + p[0];
  const primero = new Date(p[0], p[1] - 1, 1);
  const ultimo = new Date(p[0], p[1], 0);
  /* el calendario empieza en el lunes de la semana del día 1 */
  const offset = (primero.getDay() + 6) % 7;
  const inicio = new Date(primero);
  inicio.setDate(inicio.getDate() - offset);

  let html = `<div class="ger-cab"><b>Calendario laboral · ${tituloMes}</b>` +
    `<span>${escapaTexto(yo.nombre)}</span></div>` +
    `<div class="notas-barra">
      <button class="btn-add-2" type="button" onclick="moverMesLaboral(-1)">◀ mes</button>
      <button class="btn-add-2" type="button" onclick="mesLaboral=''; pinta();">este mes</button>
      <button class="btn-add-2" type="button" onclick="moverMesLaboral(1)">mes ▶</button>
    </div>`;

  html += `<div class="lab-cab"><span></span>` +
    ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"].map(d => `<span>${d}</span>`).join("") +
    `</div><div class="lab-cal">`;

  let hayVac = false;   /* ¿este mes tiene vacaciones de esta persona? */
  const cursor = new Date(inicio);
  while(cursor <= ultimo){
    const lunes = isoDe(cursor);
    html += `<div class="lab-sem"><span class="lab-num">S${semanaCiclo(yo.puesto, lunes)}</span>` +
      `<div class="lab-dias">`;
    for(let i = 0; i < 7; i++){
      const f = isoDe(cursor);
      const fuera = (cursor.getMonth() !== p[1] - 1);
      const t = turnoDe(yo.puesto, yo.numero, f);
      const aus = vacacionDe(yo.puesto, yo.numero, f);
      if(aus) hayVac = true;
      const cerrado = diaCerrado(f);
      const fest = esFestivo(f);
      const tipoNormal = tipoDeDia(yo.puesto, t, f);
      const tipo = aus ? "vac" : (fest ? "finde" : tipoNormal);
      /* en festivo: el NOMBRE del festivo y el horario de ese día. El 25 y el 1,
         sólo el color (la tienda está cerrada). */
      /* en la casilla, SÓLO el horario: el nombre del festivo va debajo (D-328) */
      let txt = "", txt2 = "";
      if(aus) txt = "VAC";
      else if(cerrado){ /* limpio */ }
      else if(fest){
        if(t.trabaja) {
          if(t.usaCuadro) txt = tramoDe(yo.puesto, t, f, yo.numero);
          else txt2 = horarioFestivo(yo.puesto, tipoNormal);
        }
      } else if(t.trabaja) txt = tramoDe(yo.puesto, t, f, yo.numero);
      /* si el horario trae dos tramos (el domingo), van en dos líneas */
      if(txt.indexOf(" · ") >= 0){ const p2 = txt.split(" · "); txt = p2[0]; txt2 = p2[1]; }
      else if(txt2.indexOf(" · ") >= 0){ const p2 = txt2.split(" · "); txt = p2[0]; txt2 = p2[1]; }
      const hoy = (f === DIA) ? " es-hoy" : "";
      const titulo = cerrado ? "Cerrado"
        : (fest ? (nombreFestivo(f) || "Festivo")
        : (t.trabaja ? t.nombre : (aus ? "Vacaciones" : "Libre")));
      html += `<div class="lab-dia tipo-${tipo}${fuera ? " fuera" : ""}${hoy}" ` +
        `title="${escapaTexto(titulo)}">` +
        `<b>${cursor.getDate()}</b>` +
        `${txt ? `<span>${escapaTexto(txt)}</span>` : ""}` +
        `${txt2 ? `<span>${escapaTexto(txt2)}</span>` : ""}</div>`;
      cursor.setDate(cursor.getDate() + 1);
    }
    html += `</div></div>`;
  }
  html += `</div>`;

  /* la leyenda: los colores y, en tienda, el horario de cada turno */
  /* la leyenda: tres, en la misma fila y justificadas (D-327) */
  const leyenda = [["manana", "Mañana"], ["tarde", "Tarde"],
                   ["finde", "Domingo y festivo"]];
  if(hayVac) leyenda.push(["vac", "Vacaciones"]);
  html += `<div class="lab-leyenda">` + leyenda.map(([t, n]) =>
    `<span class="lab-chip"><span class="lab-punto tipo-${t}"></span>` +
    `<b>${n}</b></span>`).join("") + `</div>`;

  /* los festivos de ESTE mes, con su día y su nombre (D-328) */
  const delMes = festivosDe(p[0]).filter(x => x.f.slice(0, 7) === mes);
  if(delMes.length){
    html += `<div class="lab-festivos">` + delMes.map(x => {
      const dd = Number(x.f.slice(8, 10));
      const mm = MESES[Number(x.f.slice(5, 7)) - 1] || "";
      return `<span><b>${dd} de ${mm}</b>: ${escapaTexto(x.nombre)}</span>`;
    }).join("") + `</div>`;
  }

  html += `<h2 class="bloque">A tener en cuenta</h2><div class="lista">` +
    `<div class="aviso-item">Por causas mayores, estos horarios podrán ser modificados.</div>` +
    `<div class="aviso-item">Los meses de <b>junio, julio, agosto</b> y la ` +
    `<b>primera quincena de septiembre</b>, por motivo de vacaciones, ` +
    `los horarios y/o turnos serán modificados.</div></div>`;
  c.innerHTML = html;
  document.getElementById("sub").textContent = "Calendario laboral · " + yo.nombre;
  document.getElementById("ptxt").textContent = "—";
  document.getElementById("ppct").textContent = "";
  document.getElementById("pbar").style.width = "0%";
}

const MESES = ["enero","febrero","marzo","abril","mayo","junio","julio",
               "agosto","septiembre","octubre","noviembre","diciembre"];

/* ----------------------------------------------------------- LAS NOTAS
   Una nota se queda SIEMPRE en el día en que se puso (`fecha`, que no
   cambia) y se ARRASTRA a los días siguientes mientras no esté hecha.
   El arrastre es VISUAL: no se copia nada, se calcula al pintar. Copiándola
   habría cuatro notas iguales a los cuatro días y tickar una no quitaría
   las otras tres.
   · general:  una sola casilla, la tickea cualquiera que la vea.
   · personal: `para` es el puesto destinatario; cada puesto ve la suya y
     la Jefa las ve todas, con el nombre de quien la escribió.
   El puesto es tienda · coordinacion · gerencia; `quien` es la persona. */
const NOMBRE_DE_PUESTO = { tienda: "Tienda", coordinacion: "Coordinación", gerencia: "Jefa", asador: "Asador" };

/* ¿esta nota la puede ver quien está delante? */
/* la nota personal puede ir a un PUESTO (tienda, coordinación) o a una
   PERSONA concreta (op2, co1…): solo la ve quien es (D-319) */
function notaEsMia(n){
  if(!quien || !n) return false;
  const para = String(n.para || "");
  return para === quien.puesto || para === quien.id;
}
function notaVisible(n){
  if(!n) return false;
  if(n.tipo !== "personal") return true;
  if(!quien) return false;
  if(quien.puesto === "gerencia") return true;
  return notaEsMia(n);
}

/* ¿la puede tickear? General: cualquiera. Personal: su puesto o su persona, y la Jefa. */
function notaTickeable(n){
  if(!n) return false;
  if(n.tipo !== "personal") return true;
  return !!quien && (quien.puesto === "gerencia" || notaEsMia(n));
}

/* Solo la borra quien la escribió o la Jefa. */
function notaBorable(n){
  return !!quien && !!n &&
    (quien.puesto === "gerencia" || String(n.quien || "") === quien.id);
}

/* «de ayer», «del martes», «del 3 de octubre»: de cuándo viene. */
function etiquetaOrigen(f, D){
  const dias = Math.round(
    (new Date(D + "T12:00:00") - new Date(f + "T12:00:00")) / 86400000);
  if(dias <= 1) return "de ayer";
  if(dias < 7){
    const w = semanaDe(f);
    const nombre = (DIAS.find(x => x[0] === w) || [w, w])[1];
    return "del " + nombre.toLowerCase();
  }
  return "del " + bonito(f);
}

/* Lo que se pinta en el día D:
     1 · las notas con fecha === D
     2 · las notas con fecha < D y sin hacer (las arrastradas), con su origen
   Generales primero y las hechas al final. */
function notasDelDia(D){
  const salida = [];
  (notas || []).forEach(n => {
    if(!notaVisible(n)) return;
    const f = String(n.fecha || "");
    if(f === D){
      salida.push({ n: n, origen: "", arrastrada: false });
    } else if(f < D && !n.hecha){
      salida.push({ n: n, origen: etiquetaOrigen(f, D), arrastrada: true });
    }
  });
  const clave = x => [
    x.n.hecha ? 1 : 0,                 /* las hechas, abajo del todo */
    x.n.tipo === "personal" ? 1 : 0,    /* las generales, primero */
    x.arrastrada ? 1 : 0,               /* primero las del propio día */
    String(x.n.fecha || ""),
    String(x.n.id || "")
  ];
  salida.sort((a, b) => {
    const ka = clave(a), kb = clave(b);
    for(let i = 0; i < ka.length; i++){
      if(ka[i] < kb[i]) return -1;
      if(ka[i] > kb[i]) return 1;
    }
    return 0;
  });
  return salida;
}

/* cuántas quedan sin hacer en un día: el numero del botón «Notas» */
function notasPendientesDe(D){
  return notasDelDia(D).filter(x => !x.n.hecha).length;
}

function abrirCal(k){
  calBloque = (calBloque === k) ? "" : k;
  /* al entrar en encargos, siempre por los tres botones */
  if(calBloque === "encargos"){ formEncargo = false; encProveedor = ""; resumenEncargos = false; diaResumen = ""; borradosVista = false; }
  /* al abrir «Tareas» se abre el formulario entero, no un botón que hay que pulsar */
  if(calBloque === "tareas"){
    formTarea = true; modoTarea = "extra"; cascHijos = [];
    saltarAlCampo("#tarea-txt");
    /* por defecto, la tarea es del puesto de quien la escribe (D-320):
       antes salía «Tienda» y se quedaban sin querer para tienda */
    if(quien && quien.puesto) puestoTarea = quien.puesto;
  }
  /* al abrir «Notas» primero se lee lo que hay; el formulario, si se pide */
  if(calBloque === "notas"){ formNota = false; textoNota = ""; notasTipo = ""; notasVista = ""; }
  pinta();
  /* D-337: al abrir un botón, la pantalla sube para que se vea él y su lista */
  if(calBloque) irArribaDelBoton(k);
}

/* deja el botón pulsado arriba del todo, con su lista debajo */
function irArribaDelBoton(k){
  setTimeout(() => {
    try{
      /* si se acaba de saltar a un campo (Llamadas, Tareas, Notas…), manda el campo */
      if(saltoDeCampoHecho){ saltoDeCampoHecho = false; return; }
      /* en Encargos se salta al alta; en los demás, al botón pulsado (D-338) */
      const b = (k === "encargos")
        ? document.querySelector("#enc-bloque")
        : [...document.querySelectorAll("#cuerpo .cal-menu button")]
            .find(x => (x.getAttribute("onclick") || "").indexOf("abrirCal('" + k + "')") >= 0);
      if(!b) return;
      const cabecera = 66;   /* lo que ocupa la barra verde de arriba */
      const y = b.getBoundingClientRect().top + window.scrollY - cabecera;
      window.scrollTo({ top: Math.max(0, y), behavior: "smooth" });
      /* y si no se ha movido, se pone a mano */
      setTimeout(() => {
        try{
          if(Math.abs(window.scrollY - Math.max(0, y)) > 8) window.scrollTo(0, Math.max(0, y));
        }catch(e){}
      }, 350);
    }catch(e){}
  }, 90);
}

/* ------------------------------------------- cascada de CUALQUIER tarea
   Vale para las del día y para las extra. Se monta y se quita desde aquí. */
let cascPara = "";          /* la tarea cuya cascada se está montando */

function normNombre(x){
  return String(x || "").toLowerCase().normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "").replace(/\\s+/g, " ").trim();
}

function cascadaDe(tarea){
  return (cascadas || {})[normNombre(tarea)] || [];
}

function abrirCascadaDe(k){
  saltarAlCampo("#hijoq0");
  const t = REG[k];
  if(!t) return;
  cascPara = t.t;
  cascHijos = cascadaDe(t.t).map(h => ({
    que: h.que, p: h.p || "tienda", turno: h.turno || "",
    cuando: String(h.cuando || 0)
  }));
  if(!cascHijos.length) cascHijos = [hijoNuevo()];
  pinta();
  window.scrollTo(0, 0);
}

function cerrarCascada(){
  cascPara = "";
  cascHijos = [];
  pinta();
}

/* Todas las tareas del guion, con su puesto. Se usa para encontrar la tarea de
   una cascada (su nombre de verdad y el puesto donde vive). */
function listaDeTareas(){
  const salida = [];
  const vistos = {};
  const meter = (puesto, x) => {
    if(!x || typeof x !== "object") return;
    if(Array.isArray(x)){ x.forEach(y => meter(puesto, y)); return; }
    if(typeof x.t === "string" && x.t.trim()){
      const clave = puesto + "|" + normNombre(x.t);
      if(!vistos[clave]){ vistos[clave] = true; salida.push({ t: x.t, p: puesto }); }
    }
    for(const k of Object.keys(x)) meter(puesto, x[k]);
  };
  ["tienda", "coordinacion", "gerencia"].forEach(p => { if(DATOS[p]) meter(p, DATOS[p]); });
  return salida.sort((a, b) => a.t.localeCompare(b.t, "es"));
}

/* ¿la tarea nueva es una extra normal o una que lanza una cascada? (D-316) */
function ponerModoTarea(m){
  modoTarea = (m === "cascada") ? "cascada" : "extra";
  if(modoTarea === "extra") cascHijos = [];
  pinta();
}

/* Elegir una CASCADA de las que hay guardadas (las mismas de «Cascadas»):
   se pone el nombre de la primera tarea y sus pasos. */
function usarCadena(i){
  const c = cadenasDeCascadas()[Number(i)];
  if(!c) return;
  const cabeza = c[0].clave;
  textoTarea = nombreBonitoTarea(cabeza);
  const cat = listaDeTareas().find(x => normNombre(x.t) === normNombre(cabeza));
  if(cat) puestoTarea = cat.p;
  turnoTarea = "";
  cascHijos = (c[0].hijos || []).map(h => ({
    que: h.que, p: h.p || "tienda", turno: h.turno || "",
    cuando: String(h.cuando || 0)
  }));
  pinta();
  ponerSync("ok", "Cascada cargada");
}

async function guardarCascadaTarea(){
  if(!cascPara) return;
  const hijos = (cascHijos || []).filter(h => (h.que || "").trim());
  ponerSync("trabajando", "Guardando la cascada…");
  try{
    const r = await fetch("/api/cascada", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, tarea: cascPara,
        hijos: hijos.map(h => ({ que: h.que, p: h.p, turno: h.turno || null,
                                 cuando: Number(h.cuando) || 0 })) })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    cascadas = d.cascadas || {};
    ponerSync("ok", hijos.length ? "Cascada guardada" : "Cascada quitada");
    cascPara = ""; cascHijos = [];
  }catch(e){
    ponerSync("error", "No se pudo guardar la cascada");
  }
  pinta();
}

async function quitarCascada(tarea){
  ponerSync("trabajando", "Quitando la cascada…");
  try{
    const r = await fetch("/api/cascada", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, tarea: tarea, hijos: [] })
    });
    const d = await r.json();
    cascadas = d.cascadas || {};
    ponerSync("ok", "Cascada quitada · las tareas que ya nacieron se quedan");
  }catch(e){
    ponerSync("error", "No se pudo quitar");
  }
  pinta();
}

/* el panel para montarla, arriba de la pantalla */
function panelCascada(){
  if(!cascPara) return "";
  return `<div class="casc-panel">
      <b class="casc-tit">Cascada de «${cascPara}»</b>
      <span class="pista">Cuando se haga esta tarea, nacerán estas</span>` +
    cascHijos.map((h, i) => filaHijo(h, i)).join("") +
    `<div class="nueva-nota" style="border:none">
        <button class="btn-add-2" type="button" onclick="anadirHijo()">+ otra</button>
        <button class="btn-add" type="button" onclick="guardarCascadaTarea()">Guardar la cascada</button>
        <button class="btn-add-2" type="button" onclick="cerrarCascada()">Cancelar</button>
      </div></div>`;
}

/* el botoncito que va en cada tarea */
function lineaCascada(k, texto){
  return "";   /* las cascadas se montan desde Actividades (D-402) */
  const hijos = cascadaDe(texto);
  const puedeMontar = (quien.puesto === "coordinacion" || quien.puesto === "gerencia");
  if(!puedeMontar) return "";
  if(hijos.length){
    return `<div class="casc-linea"><span class="casc-icono">→</span>` +
      hijos.map(h => `cuando se haga: <b>${h.que}</b> (${NOMBRE_PUESTO[h.p] || h.p})`)
        .join(" · ") +
      ` <button class="btn-borrar" type="button" onclick="abrirCascadaDe('${k}')">cambiar</button></div>`;
  }
  return `<div class="casc-linea"><button class="btn-add-2" type="button" ` +
    `onclick="abrirCascadaDe('${k}')">＋ cuando se haga, crear…</button></div>`;
}

/* la lista de todas las cascadas */
/* Las cascadas en CADENA (A → B → C): se leen como una sola, no como tres
   sueltas. Devuelve, por cada cascada, la lista de eslabones. */
function cadenasDeCascadas(){
  const todas = cascadas || {};
  const hijosDe = k => (todas[k] || []);
  const esHijo = {};
  Object.keys(todas).forEach(k => hijosDe(k).forEach(h => {
    esHijo[normNombre(h.que)] = true;
  }));
  const cabezas = Object.keys(todas).filter(k => !esHijo[k]).sort();
  const vistas = {};
  const salida = [];
  const seguir = (k) => {
    const cadena = [];
    let actual = k, guarda = 0;
    while(actual && !vistas[actual] && guarda++ < 20){
      vistas[actual] = true;
      const hijos = hijosDe(actual);
      cadena.push({ clave: actual, hijos: hijos });
      const uno = hijos.length === 1 ? normNombre(hijos[0].que) : "";
      actual = (uno && todas[uno]) ? uno : "";
    }
    return cadena;
  };
  cabezas.forEach(k => { const c = seguir(k); if(c.length) salida.push(c); });
  /* lo que quede suelto (ciclos o restos), tal cual */
  Object.keys(todas).sort().forEach(k => { if(!vistas[k]) salida.push(seguir(k)); });
  return salida;
}

/* el nombre como se escribió de verdad (la cascada lo guarda en minúsculas) */
function nombreBonitoTarea(norm){
  const n = normNombre(norm);
  const cat = listaDeTareas().find(x => normNombre(x.t) === n);
  if(cat) return cat.t;
  for(const k of Object.keys(cascadas || {})){
    for(const h of (cascadas[k] || [])){
      if(normNombre(h.que) === n) return h.que;
    }
  }
  return norm;
}

/* los nombres por los que pasa la cadena: la cabeza y los hijos de cada paso */
function nombresDeCadena(cadena){
  const nombres = [cadena[0].clave];
  cadena.forEach(esl => (esl.hijos || []).forEach(h => {
    const n = normNombre(h.que);
    if(nombres.indexOf(n) < 0) nombres.push(n);
  }));
  return nombres;
}

/* quitar una cadena entera: se borran todos sus eslabones */
async function quitarCadena(claves){
  ponerSync("trabajando", "Quitando la cascada…");
  try{
    for(const k of claves){
      const r = await fetch("/api/cascada", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ quien: quien.id, tarea: k, hijos: [] })
      });
      const d = await r.json();
      if(d.cascadas) cascadas = d.cascadas;
    }
    ponerSync("ok", "Cascada quitada · las tareas que ya nacieron se quedan");
  }catch(e){
    ponerSync("error", "No se pudo quitar");
  }
  pinta();
}

function bloqueListaCascadas(){
  const claves = Object.keys(cascadas || {}).sort();
  if(!claves.length){
    return `<h2 class="bloque">Las cascadas que hay<small>ninguna</small></h2>` +
      `<div class="lista"><p class="pista" style="padding:14px">` +
      `Todavía no hay ninguna. Se montan desde una tarea, con «＋ cuando se haga, crear…».</p></div>`;
  }
  const cadenas = cadenasDeCascadas();
  let html = `<h2 class="bloque">Las cascadas que hay` +
    `<small>${cadenas.length}</small></h2><div class="lista">`;
  cadenas.forEach(cadena=>{
    const clavesCadena = cadena.map(x => x.clave);
    const nombres = nombresDeCadena(cadena);
    if(cadena.length > 1){
      /* es una cadena: se enseña del tirón, en orden */
      const pasos = [];
      cadena.forEach((esl, i) => {
        (esl.hijos || []).forEach(h => {
          pasos.push(`<b>${i + 1}º</b> ${escapaTexto(h.que)} · ` +
            `${NOMBRE_PUESTO[h.p] || h.p}` +
            `${h.turno ? " · " + (h.turno === "tarde" ? "tarde" : "mañana") : ""}` +
            `${Number(h.cuando) ? " · en " + h.cuando + " día(s)" : " · ese día"}`);
        });
      });
      html += `<div class="item"><div class="cab-item"><span class="txt">` +
        `<b>${nombres.map(n => escapaTexto(nombreBonitoTarea(n))).join(" → ")}</b>` +
        `<span class="extra-de">${pasos.length} pasos en cadena · ` +
        `el siguiente nace al tachar el anterior</span></span></div>` +
        `<div class="pasos-cadena">${pasos.map(p => `<span>→ ${p}</span>`).join("")}</div>` +
        `<div class="pasarlo"><button class="btn-borrar" type="button" ` +
        `onclick="quitarCadena(${JSON.stringify(clavesCadena).replace(/"/g, "&quot;")})">` +
        `quitar la cadena</button></div></div>`;
      return;
    }
    (cadena[0].hijos || []).forEach(h=>{
      html += `<div class="item"><div class="cab-item"><span class="txt">` +
        `<b>${escapaTexto(cadena[0].clave)}</b><span class="extra-de">cuando se haga → ` +
        `${escapaTexto(h.que)} · ${NOMBRE_PUESTO[h.p] || h.p}` +
        `${h.turno ? " · " + (h.turno === "tarde" ? "tarde" : "mañana") : ""}` +
        `${Number(h.cuando) ? " · en " + h.cuando + " día(s)" : " · ese día"}</span></span>` +
        `</div><div class="pasarlo"><button class="btn-borrar" type="button" ` +
        `onclick="quitarCascada('${cadena[0].clave.replace(/'/g, "")}')">quitar</button></div></div>`;
    });
  });
  return html + `</div>`;
}

function pintaListaCascadas(){
  const claves = Object.keys(cascadas || {}).sort();
  const c = document.getElementById("cuerpo");
  let html = `<h2 class="bloque">Las cascadas que hay` +
    `<small>${claves.length} ${claves.length === 1 ? "cascada" : "cascadas"}</small></h2>`;
  if(!claves.length){
    c.innerHTML = html + `<div class="lista"><p class="pista" style="padding:14px">` +
      `Todavía no hay ninguna. Se montan desde «Tareas» o desde una tarea del día.</p></div>`;
  } else {
    html += `<div class="lista">`;
    claves.forEach(k=>{
      (cascadas[k] || []).forEach(h=>{
        html += `<div class="item"><div class="cab-item">` +
          `<span class="txt"><b>${k}</b>` +
          `<span class="extra-de">cuando se haga → ${h.que} · ` +
          `${NOMBRE_PUESTO[h.p] || h.p}` +
          `${h.turno ? " · " + (h.turno === "tarde" ? "tarde" : "mañana") : ""}` +
          `${Number(h.cuando) ? " · en " + h.cuando + " día(s)" : " · ese día"}</span></span>` +
          `</div><div class="pasarlo">` +
          `<button class="btn-borrar" type="button" ` +
          `onclick="quitarCascada(${JSON.stringify(k).replace(/"/g, "&quot;")})">quitar</button>` +
          `</div></div>`;
      });
    });
    html += `</div>`;
    c.innerHTML = html;
  }
  const s = document.getElementById("sub");
  if(s) s.textContent = "Cascadas · " + bonito(fechaSel);
}

/* ------------------------------------------------ modificar una tarea extra */
let editando = "";      /* el id de la tarea que se está modificando */

function abrirEdicion(id){
  saltarAlCampo("#ed-t");
  editando = (editando === id) ? "" : id;
  pinta();
  /* el panel sale arriba: si estabas abajo, no lo verias */
  if(editando) window.scrollTo(0, 0);
}

function panelEdicion(){
  if(!editando) return "";
  const e = (encargos || []).find(x => String(x.id) === String(editando));
  if(!e){ editando = ""; return ""; }
  const opc = (v, txt, act) => `<option value="${v}"${act === v ? " selected" : ""}>${txt}</option>`;
  return `<div class="casc-panel">
      <b class="casc-tit">Modificar la tarea</b>
      <div class="nueva-nota">
        <input type="text" id="ed-t" maxlength="300" value="${(e.t || "").replace(/"/g, "&quot;")}">
      </div>
      <div class="nueva-nota">
        <select id="ed-p">${opc("tienda", "Tienda", e.p)}${opc("coordinacion", "Coordinación", e.p)}${opc("gerencia", "Jefa", e.p)}${opc("asador", "Asador", e.p)}</select>
        <select id="ed-turno">${opc("", "Sin turno", e.turno || "")}${opc("manana", "Mañana", e.turno)}${opc("tarde", "Tarde", e.turno)}</select>
        <select id="ed-tipo">${opc("extra", "Extra", e.tipo)}${opc("urgente", "Urgente", e.tipo)}${opc("arreglar", "Para arreglar", e.tipo)}</select>
        <input type="date" id="ed-f" value="${e.f || fechaSel}">
      </div>
      <div class="nueva-nota" style="border:none">
        <button class="btn-add" type="button" onclick="guardarEdicion('${e.id}')">Guardar los cambios</button>
        <button class="btn-add-2" type="button" onclick="abrirEdicion('${e.id}')">Cancelar</button>
      </div></div>`;
}

async function guardarEdicion(id){
  const c = {
    id: id, quien: quien.id,
    t: valorDe("ed-t", ""),
    p: valorDe("ed-p", ""),
    turno: valorDe("ed-turno", ""),
    tipo: valorDe("ed-tipo", ""),
    f: valorDe("ed-f", fechaSel)
  };
  ponerSync("trabajando", "Guardando los cambios…");
  try{
    const r = await fetch("/api/encargo-editar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(c)
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    encargos = d.encargos || encargos;
    editando = "";
    ponerSync("ok", "Tarea modificada");
  }catch(e){
    ponerSync("error", "No se pudo modificar");
  }
  pinta();
}

/* ---------------------------------------- cambiar una tarea del GUION
   Se cambia el texto y la nota. No se mueve de puesto ni de turno: eso toca
   el guion de verdad y se hace aparte, con su prueba. */
let plantilla = {};
let plantA = "";       /* el texto original de la tarea que se está cambiando */

function normTarea(x){
  return String(x || "").toLowerCase().normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "").replace(/\\s+/g, " ").trim();
}

/* se aplican los cambios al guion, al arrancar */
function aplicarPlantilla(){
  const cambios = plantilla || {};
  if(!Object.keys(cambios).length) return;
  const visto = new Set();
  const andar = (x)=>{
    if(!x || typeof x !== "object") return;
    if(Array.isArray(x)){ x.forEach(andar); return; }
    if(typeof x.t === "string"){
      const k = normTarea(x.t);
      const c = cambios[k];
      if(c && !visto.has(x)){
        visto.add(x);
        x.t = c.t;
        if(c.n !== undefined && c.n !== null) x.n = c.n;
        else delete x.n;
        return;
      }
    }
    Object.keys(x).forEach(k => andar(x[k]));
  };
  andar(DATOS);
}

function abrirPlantilla(k){
  saltarAlCampo("#pl-t");
  const t = REG[k];
  if(!t) return;
  plantA = (plantA && normTarea(plantA) === normTarea(t.t)) ? "" : t.t;
  pinta();
  if(plantA) window.scrollTo(0, 0);
}

function panelPlantilla(){
  if(!plantA) return "";
  const t = (function buscar(x){
    if(!x || typeof x !== "object") return null;
    if(Array.isArray(x)){
      for(const y of x){ const r = buscar(y); if(r) return r; }
      return null;
    }
    if(typeof x.t === "string" && normTarea(x.t) === normTarea(plantA)) return x;
    for(const k of Object.keys(x)){ const r = buscar(x[k]); if(r) return r; }
    return null;
  })(DATOS);
  if(!t){ plantA = ""; return ""; }
  return `<div class="casc-panel">
      <b class="casc-tit">Cambiar esta tarea del guion</b>
      <span class="pista">Cambia para todos los días. No la mueve de puesto.</span>
      <div class="nueva-nota">
        <input type="text" id="pl-t" maxlength="300" value="${(t.t || "").replace(/"/g, "&quot;")}">
      </div>
      <div class="nueva-nota">
        <input type="text" id="pl-n" maxlength="300" placeholder="Nota de debajo (si tiene)"
               value="${((t.n || "")).replace(/"/g, "&quot;")}">
      </div>
      <div class="nueva-nota" style="border:none">
        <button class="btn-add" type="button" onclick="guardarPlantilla()">Guardar el cambio</button>
        <button class="btn-add-2" type="button" onclick="plantA=''; pinta()">Cancelar</button>
      </div></div>`;
}

async function guardarPlantilla(){
  const clave = plantA;
  if(!clave) return;
  const nuevo = String(valorDe("pl-t", "") || "").trim();
  const nota = String(valorDe("pl-n", "") || "").trim();
  if(!nuevo){ ponerSync("error", "La tarea no puede quedar vacía"); return; }
  ponerSync("trabajando", "Guardando el cambio…");
  try{
    const r = await fetch("/api/plantilla", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, clave: normTarea(clave), t: nuevo, n: nota })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    plantilla = d.plantilla || {};
    aplicarPlantilla();
    plantA = "";
    ponerSync("ok", "Tarea cambiada para todos los días");
  }catch(e){
    ponerSync("error", "No se pudo guardar el cambio");
  }
  pinta();
}

/* ------------------------------------------------ ZUAZA
   El pan de Zuaza. PRIMERO la devolución —lo que vuelve al proveedor—,
   y después la entrada —lo que llega—. Las dos en la misma pantalla. */
let zuaza = {};

/* ------------------------------- TARIFAS DEL PAN DE ZUAZA (D-425)
   El fichero único es docs/precios/tarifas-pan-zuaza.json. El generador lo
   incrusta arriba, en <script id="tarifas-pan-zuaza" type="application/json">.
   Tarifa vigente = tramo con «desde» más reciente que sea <= el día de hoy
   (DIA, la fecha de la app; si aún no ha llegado, new Date()). Así el
   1/1/2027 los precios nuevos entran solos, sin regenerar ni desplegar.
   PANES_ZUAZA guarda los precios de COMPRA (coste con IVA y recargo ya
   dentro), que es lo que usan la pantalla de Zuaza y el cotejo de facturas.
   Los de VENTA (PVP) son los que aplica el asador; aquí quedan disponibles
   por si el catálogo de panes los necesita. */
const TARIFAS_PAN_ZUAZA = JSON.parse(
  document.getElementById("tarifas-pan-zuaza").textContent);
const ORDEN_PANES_ZUAZA = ["casero", "pasas_nueces", "integral", "txoripan",
                           "molde", "barra_casera", "cereales", "maiz"];
function fechaParaTarifaZuaza(fecha){
  if(/^\d{4}-\d{2}-\d{2}$/.test(String(fecha || ""))) return String(fecha);
  if(/^\d{4}-\d{2}-\d{2}$/.test(String(DIA || ""))) return String(DIA);
  return new Date().toLocaleDateString("en-CA");
}
function tramoPanZuaza(clave, cual, fecha){
  const pan = (TARIFAS_PAN_ZUAZA.panes || {})[clave];
  if(!pan) return null;
  const tramos = (pan[cual || "compra"] || []).slice()
    .sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
  let elegido = null;
  for(const t of tramos) if(String(t.desde) <= fecha) elegido = t;
  return elegido || tramos[0] || null;
}
/* precio de COMPRA vigente (el que usa la pantalla de Zuaza y el cotejo).
   Con cual = "venta" devuelve el PVP vigente. */
function precioPanZuaza(clave, fecha, cual){
  const t = tramoPanZuaza(clave, cual || "compra", fechaParaTarifaZuaza(fecha));
  return t ? Number(t.precio) : 0;
}
function precioConComa(n){ return Number(n).toFixed(2).replace(".", ","); }
/* la MISMA forma de siempre: [[clave, nombre, "precio,con,coma"], ...] */
function construirPanesZuaza(fecha){
  const f = fechaParaTarifaZuaza(fecha);
  return ORDEN_PANES_ZUAZA.map(k => {
    const pan = (TARIFAS_PAN_ZUAZA.panes || {})[k] || {};
    return [k, pan.nombre || k, precioConComa(precioPanZuaza(k, f, "compra"))];
  });
}
let PANES_ZUAZA = construirPanesZuaza();
/* se reconstruye cada vez que cambia el día de la app */
function actualizarPreciosPanZuaza(fecha){
  PANES_ZUAZA = construirPanesZuaza(fecha);
  return PANES_ZUAZA;
}
/* tarifa vigente de todos los panes para un día (pruebas y catálogo) */
function tarifasZuazaDelDia(fecha){
  const f = fechaParaTarifaZuaza(fecha);
  const out = {};
  for(const k of Object.keys(TARIFAS_PAN_ZUAZA.panes || {})){
    out[k] = {
      compra: precioPanZuaza(k, f, "compra"),
      venta: precioPanZuaza(k, f, "venta"),
      tramoCompra: tramoPanZuaza(k, "compra", f),
      tramoVenta: tramoPanZuaza(k, "venta", f)
    };
  }
  return out;
}

/* ------------------------- TARIFAS DEL PAN DE TAHONA Y PANMALATO (D-428)
   Mismos ficheros únicos que usa el asador (docs/precios/tarifas-pan-tahona.json
   y tarifas-pan-panmalato.json), incrustados arriba. La regla de vigencia es
   la misma: el tramo con «desde» más reciente que sea <= la fecha.
   En TAHONA, compra es el precio SIN IVA (base) de PRECIOS_TAHONA (D-369): la
   estimación de la factura le suma IVA 4 % y RE 0,5 %. venta es el PVP (con
   IVA), el que se aplica al asador.
   En PANMALATO no hay precios de compra en Gestión: el fichero solo lleva
   venta (no se inventa compra), que es lo que se aplica al asador. */
const TARIFAS_PAN_TAHONA = JSON.parse(
  document.getElementById("tarifas-pan-tahona").textContent);
const TARIFAS_PAN_PANMALATO = JSON.parse(
  document.getElementById("tarifas-pan-panmalato").textContent);
const ORDEN_PANES_TAHONA = ["txapata", "txapatita", "barra", "cuarto", "txoripan"];
function tramoPanDe(tarifas, clave, cual, fecha){
  const pan = (tarifas.panes || {})[clave];
  if(!pan) return null;
  const tramos = (pan[cual || "venta"] || []).slice()
    .sort((a, b) => String(a.desde).localeCompare(String(b.desde)));
  let elegido = null;
  for(const t of tramos) if(String(t.desde) <= fecha) elegido = t;
  return elegido || tramos[0] || null;
}
function precioPanDe(tarifas, clave, cual, fecha){
  const t = tramoPanDe(tarifas, clave, cual, fechaParaTarifaZuaza(fecha));
  return t ? Number(t.precio) : 0;
}
function precioPanTahona(clave, fecha, cual){
  return precioPanDe(TARIFAS_PAN_TAHONA, clave, cual || "compra", fecha);
}
function precioPanPanmalato(clave, fecha, cual){
  return precioPanDe(TARIFAS_PAN_PANMALATO, clave, cual || "venta", fecha);
}
/* PRECIOS_TAHONA (compra, sin IVA) como objeto, al día según DIA o la fecha dada */
function construirPreciosTahona(fecha){
  const out = {};
  ORDEN_PANES_TAHONA.forEach(k => { out[k] = precioPanTahona(k, fecha, "compra"); });
  return out;
}
let PRECIOS_TAHONA = construirPreciosTahona();
function actualizarPreciosPanTahona(fecha){
  PRECIOS_TAHONA = construirPreciosTahona(fecha);
  return PRECIOS_TAHONA;
}
function tarifasTahonaDelDia(fecha){
  const f = fechaParaTarifaZuaza(fecha);
  const out = {};
  for(const k of Object.keys(TARIFAS_PAN_TAHONA.panes || {})){
    out[k] = {
      compra: precioPanTahona(k, f, "compra"),
      venta: precioPanTahona(k, f, "venta"),
      tramoCompra: tramoPanDe(TARIFAS_PAN_TAHONA, k, "compra", f),
      tramoVenta: tramoPanDe(TARIFAS_PAN_TAHONA, k, "venta", f)
    };
  }
  return out;
}
function tarifasPanmalatoDelDia(fecha){
  const f = fechaParaTarifaZuaza(fecha);
  const out = {};
  for(const k of Object.keys(TARIFAS_PAN_PANMALATO.panes || {})){
    out[k] = {
      venta: precioPanPanmalato(k, f, "venta"),
      tramoVenta: tramoPanDe(TARIFAS_PAN_PANMALATO, k, "venta", f)
    };
  }
  return out;
}
/* último día del mes «AAAA-MM»: la tarifa de un mes es la vigente ese día */
function ultimoDiaMes(mes){
  const p = String(mes || "").split("-").map(Number);
  return mes + "-" + String(new Date(p[0], p[1], 0).getDate()).padStart(2, "0");
}
/* la última tarifa del fichero de Zuaza (para el botón «Ver con costes 20XX») */
function ultimaFechaTarifaZuaza(){
  let max = "";
  for(const k of Object.keys(TARIFAS_PAN_ZUAZA.panes || {})){
    for(const t of ((TARIFAS_PAN_ZUAZA.panes[k] || {}).compra || [])){
      if(String(t.desde) > max) max = String(t.desde);
    }
  }
  return max || "2026-01-01";
}
function anioUltimaTarifaZuaza(){ return ultimaFechaTarifaZuaza().slice(0, 4); }

/* COTEJAR LA FACTURA DE ZUAZA (D-395)
   Se elige una entrega (las facturas vienen por semanas), se teclean las
   cantidades de la factura y la app enseña al momento la diferencia con lo
   que hay apuntado. Y si no cuadra, se pasa la factura a la app en un toque. */
function leerFacturaLocal(){
  try{ zuaFactura = JSON.parse(localStorage.getItem("malato-factura-zuaza") || "{}"); }
  catch(e){ zuaFactura = {}; }
  /* no se guardan los que estén vacíos */
}
function guardarFacturaLocal(){
  try{ localStorage.setItem("malato-factura-zuaza", JSON.stringify(zuaFactura)); }catch(e){}
}
function datoFactura(fecha, k){
  return (zuaFactura[fecha + "|" + k] || { e: "", d: "" });
}
function ponerFactura(fecha, k, cual, valor){
  const claveF = fecha + "|" + k;
  const x = zuaFactura[claveF] || { e: "", d: "" };
  x[cual] = valor;
  zuaFactura[claveF] = x;
  guardarFacturaLocal();
  actualizarCotejo();
}
function numF(x){ const n = Number(String(x).replace(",", ".")); return Number.isFinite(n) ? n : 0; }

function abrirCotejoZuaza(fecha){
  leerFacturaLocal();
  zuaCotejo = true;
  zuaCotejoFecha = fecha || String(zuazaFechaInicial());
  pinta();
}
function zuazaFechaInicial(){ return String(DIA); }

function pintaCotejoZuaza(){
  const f = zuaCotejoFecha || String(DIA);
  const dia = (zuaza || {})[f] || {};
  const ent = dia.entrada || {}, dev = dia.devolucion || {};

  let html = `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="moverCotejo(-1)">◀ entrega anterior</button>` +
    `<button class="btn-add-2" type="button" onclick="zuaCotejoFecha='${String(DIA)}'; pinta()">hoy</button>` +
    `<button class="btn-add-2" type="button" onclick="moverCotejo(1)">entrega siguiente ▶</button>` +
    `<button class="btn-add-2" type="button" onclick="zuaCotejo=false; pinta()">◀ Volver a Zuaza</button>` +
    `</div>` +
    `<h2 class="bloque">Cotejar la factura` +
    `<small>${bonito(f)} · escribe lo que dice la factura</small></h2>` +
    `<div class="lista"><div class="rec-ver">` +
    `<table class="cotejo"><tr><th>Pan</th><th>App E</th><th>Factura E</th>` +
    `<th>App D</th><th>Factura D</th><th>Importe</th></tr>`;

  PANES_ZUAZA.forEach(([k, nombre, precio])=>{
    const fac = datoFactura(f, k);
    html += `<tr data-pan="${k}"><td class="cot-pan">${nombre}</td>` +
      `<td id="cot-ae-${k}">${ent[k] === null || ent[k] === undefined ? "" : ent[k]}</td>` +
      `<td><input type="number" min="0" step="1" inputmode="decimal" id="cot-fe-${k}" ` +
      `value="${fac.e}" oninput="ponerFactura('${f}','${k}','e',this.value)"></td>` +
      `<td id="cot-ad-${k}">${dev[k] === null || dev[k] === undefined ? "" : dev[k]}</td>` +
      `<td><input type="number" min="0" step="1" inputmode="decimal" id="cot-fd-${k}" ` +
      `value="${fac.d}" oninput="ponerFactura('${f}','${k}','d',this.value)"></td>` +
      `<td id="cot-imp-${k}" class="cot-imp"></td></tr>`;
  });

  html += `</table>` +
    `<div class="cot-tot">` +
    `<span>Factura: <b id="cot-total">0,00 €</b></span>` +
    `<span>App: <b id="cot-total-app">0,00 €</b></span>` +
    `<span>Diferencia: <b id="cot-dif">0,00 €</b></span>` +
    `</div>` +
    `<p class="pista">Si la factura no cuadra con lo apuntado, ` +
    `puedes pasar los números de la factura a la app de una vez.</p>` +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add" type="button" onclick="pasarFacturaALaApp()">` +
    `⬇ Pasar la factura a la app</button>` +
    `<button class="btn-add-2" type="button" onclick="limpiarFactura()">🗑 borrar lo tecleado</button>` +
    `</div></div></div>`;
  return html;
}

function moverCotejo(n){
  const f = zuaCotejoFecha || String(DIA);
  /* de domingo a domingo (las entregas de Zuaza) */
  const p = f.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1, p[2] + 7 * n);
  zuaCotejoFecha = d.toLocaleDateString("en-CA");
  pinta();
}

/* recalcula las diferencias sin volver a pintar (no se pierde el cursor) */
function actualizarCotejo(){
  const f = zuaCotejoFecha || String(DIA);
  const dia = (zuaza || {})[f] || {};
  const ent = dia.entrada || {}, dev = dia.devolucion || {};
  let totalFac = 0, totalApp = 0;
  PANES_ZUAZA.forEach(([k, nombre, precio])=>{
    const fac = datoFactura(f, k);
    const fe = numF(fac.e), fd = numF(fac.d);
    const ae = numF(ent[k]), ad = numF(dev[k]);
    const p = Number(String(precio).replace(",", ".")) || 0;
    const impFac = (fe - fd) * p;
    const impApp = (ae - ad) * p;
    totalFac += impFac; totalApp += impApp;
    const cImp = document.getElementById("cot-imp-" + k);
    if(cImp) cImp.textContent = euros(impFac);
    /* se marca lo que no cuadra */
    const dE = document.getElementById("cot-ae-" + k);
    const dD = document.getElementById("cot-ad-" + k);
    if(dE) dE.className = (fe !== ae) ? "cot-mal" : "cot-bien";
    if(dD) dD.className = (fd !== ad) ? "cot-mal" : "cot-bien";
    const iE = document.getElementById("cot-fe-" + k);
    const iD = document.getElementById("cot-fd-" + k);
    if(iE) iE.className = (fe !== ae) ? "cot-mal" : "";
    if(iD) iD.className = (fd !== ad) ? "cot-mal" : "";
  });
  const t1 = document.getElementById("cot-total");
  const t2 = document.getElementById("cot-total-app");
  const t3 = document.getElementById("cot-dif");
  if(t1) t1.textContent = euros(totalFac);
  if(t2) t2.textContent = euros(totalApp);
  if(t3){
    const d = totalFac - totalApp;
    t3.textContent = euros(d);
    t3.className = Math.abs(d) < 0.005 ? "cot-bien" : "cot-mal";
  }
}

/* pasar los números de la factura a la app, de una vez */
async function pasarFacturaALaApp(){
  const f = zuaCotejoFecha || String(DIA);
  const e = {}, d = {};
  PANES_ZUAZA.forEach(([k])=>{
    const fac = datoFactura(f, k);
    e[k] = fac.e === "" || fac.e === undefined ? "" : fac.e;
    d[k] = fac.d === "" || fac.d === undefined ? "" : fac.d;
  });
  ponerSync("trabajando", "Pasando la factura a la app…");
  try{
    for(const [cual, valores] of [["devolucion", d], ["entrada", e]]){
      const r = await fetch("/api/zuaza", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fecha: f, cual: cual, quien: quien.id, valores: valores })
      });
      const j = await r.json();
      if(!r.ok || !j.ok) throw new Error(j.error || ("HTTP " + r.status));
      zuaza = j.zuaza || zuaza;
    }
    ponerSync("ok", "La factura está pasada a la app");
  }catch(err){
    ponerSync("error", "No se pudo: " + err.message);
  }
  pinta();
}

function limpiarFactura(){
  const f = zuaCotejoFecha || String(DIA);
  PANES_ZUAZA.forEach(([k])=>{ delete zuaFactura[f + "|" + k]; });
  guardarFacturaLocal();
  pinta();
}

/* EL RESUMEN DEL MES DE ZUAZA, POR SEMANAS DE LUNES A DOMINGO (D-394)
   Cada semana: una columna por día, y por cada pan DOS filas: Entrada y Devolución. */
function pintaResumenZuaza(){
  const mes = (zuazaMes && /^[0-9]{4}-[0-9]{2}$/.test(zuazaMes)) ? zuazaMes : String(DIA).slice(0, 7);
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  const nombreMes = (MESES[p[1] - 1] || "");
  const bonitoMes = nombreMes.charAt(0).toUpperCase() + nombreMes.slice(1) + " " + p[0];

  /* D-426 · EL COSTE. Por defecto se usa la tarifa del MES que se muestra (la
     vigente el último día del mes): un resumen de 2026 se valora con los
     costes de 2026. El botón «Ver con costes 20XX» cambia TODO el resumen a la
     última tarifa del fichero (la de 2027, de momento), también para meses
     pasados; pulsado otra vez vuelve a la tarifa del mes. El botón solo sale
     si la última tarifa es posterior al último día del mes mostrado. */
  const finDeMes = ultimoDiaMes(mes);
  const ultimaFecha = ultimaFechaTarifaZuaza();
  const hayTarifaMasNueva = ultimaFecha > finDeMes;
  const costeUltima = !!zuazaCosteUltima && hayTarifaMasNueva;
  const fechaCoste = costeUltima ? ultimaFecha : finDeMes;
  const costeDe = (k) => precioPanZuaza(k, fechaCoste, "compra");
  const anioUltima = ultimaFecha.slice(0, 4);
  const fechaBonita = (f) => f.slice(8, 10) + "/" + f.slice(5, 7) + "/" + f.slice(0, 4);
  const leyendaCoste = costeUltima
    ? "con costes " + anioUltima + " (última tarifa, desde " + fechaBonita(ultimaFecha) + ")"
    : "con costes " + finDeMes.slice(0, 4) + " (tarifa del mes, a " + fechaBonita(finDeMes) + ")";

  const valor = (fecha, cual, k) => {
    const d = (zuaza || {})[fecha] || {};
    const v = (d[cual] || {})[k];
    return (v === null || v === undefined || v === "") ? null : Number(v);
  };

  /* el lunes de la semana del día 1 */
  const primero = new Date(p[0], p[1] - 1, 1);
  const w1 = (primero.getDay() + 6) % 7;
  const lunes0 = new Date(p[0], p[1] - 1, 1 - w1);

  const semanas = [];
  for(let s = 0; ; s++){
    const lunes = new Date(lunes0);
    lunes.setDate(lunes0.getDate() + s * 7);
    if(lunes >= new Date(p[0], p[1], 1)) break;
    const fechas = [];
    for(let i = 0; i < 7; i++){
      const d = new Date(lunes);
      d.setDate(lunes.getDate() + i);
      const dentro = (d.getMonth() === p[1] - 1 && d.getFullYear() === p[0]);
      fechas.push({ fecha: d.toLocaleDateString("en-CA"), dia: d.getDate(), dentro: dentro });
    }
    semanas.push({ lunes: lunes.getTime(), fechas: fechas });
  }

  /* los totales del mes por pan, y del mes entero */
  const totMes = {};
  let granE = 0, granD = 0, granCoste = 0;
  PANES_ZUAZA.forEach(([k]) => {
    let e = 0, d = 0;
    for(let d0 = 1; d0 <= dias; d0++){
      const fecha = mes + "-" + String(d0).padStart(2, "0");
      const a = valor(fecha, "entrada", k), b = valor(fecha, "devolucion", k);
      if(a !== null) e += a;
      if(b !== null) d += b;
    }
    const costePan = costeDe(k);
    /* el importe de cada pan se redondea a céntimos antes de sumar, como en
       el ejemplo de la dueña (71 × 3,06 = 217,26 …) */
    const importePan = Math.round((e - d) * costePan * 100) / 100;
    totMes[k] = { e: e, d: d, coste: costePan, importe: importePan };
    granE += e; granD += d;
    granCoste += importePan;
  });
  granCoste = Math.round(granCoste * 100) / 100;

  const n = (x) => (x === null || x === undefined) ? "" : String(x);

  let html = `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="moverMesZuaza(-1)">◀ mes</button>` +
    `<button class="btn-add-2" type="button" onclick="zuazaMes='${String(DIA).slice(0,7)}'; pinta()">este mes</button>` +
    `<button class="btn-add-2" type="button" onclick="moverMesZuaza(1)">mes ▶</button>` +
    (hayTarifaMasNueva
      ? `<button class="btn-add-2${costeUltima ? " activo" : ""}" id="zua-coste-ultima" type="button" ` +
        `aria-pressed="${costeUltima ? "true" : "false"}" ` +
        `onclick="zuazaCosteUltima=${costeUltima ? "false" : "true"}; pinta()">` +
        (costeUltima ? "◀ Ver con costes del mes" : "Ver con costes " + anioUltima) + `</button>`
      : "") +
    `<button class="btn-add-2" type="button" onclick="zuazaResumenMes=false; pinta()">◀ Volver al día</button>` +
    `</div>` +
    `<h2 class="bloque">Zuaza · ${bonitoMes}` +
    `<small>por semanas · de lunes a domingo · ${leyendaCoste}</small></h2>`;

  semanas.forEach((sem, si) => {
    const dentro = sem.fechas.filter(x => x.dentro);
    const desde = dentro[0], hasta = dentro[dentro.length - 1];
    let costeSem = 0;
    html += `<h2 class="bloque">Semana ${si + 1}` +
      `<small>del ${desde.dia} al ${hasta.dia} de ${nombreMes}</small></h2>` +
      `<div class="res-pan-caja"><table class="res-pan res-zua">` +
      `<tr><th class="res-pan-prod"></th><th class="res-pan-et"></th>` +
      sem.fechas.map((x, i) => `<th class="res-pan-dia">${["L","M","X","J","V","S","D"][i]}` +
        `<br><span class="res-zua-num">${x.dia}</span></th>`).join("") +
      `<th class="res-pan-tot">Sem</th></tr>`;
    PANES_ZUAZA.forEach(([k, nombre]) => {
      const corto = nombre;
      let eSem = 0, dSem = 0;
      const fila = (cual) => sem.fechas.map(x => {
        if(!x.dentro) return `<td class="res-pan-vacia"></td>`;
        const v = valor(x.fecha, cual, k);
        if(cual === "entrada" && v !== null) eSem += v;
        if(cual === "devolucion" && v !== null) dSem += v;
        return `<td>${n(v)}</td>`;
      }).join("");
      html += `<tr><th class="res-pan-prod" rowspan="2">${corto}` +
        `<small class="res-pan-coste">coste ${euros(costeDe(k))}</small></th>` +
        `<td class="res-pan-et">E</td>` + fila("entrada") +
        `<td class="res-pan-tot">${eSem || ""}</td></tr>` +
        `<tr><td class="res-pan-et">D</td>` + fila("devolucion") +
        `<td class="res-pan-tot">${dSem || ""}</td></tr>`;
      /* Total Coste de la semana: (entradas − devoluciones) × coste, por pan */
      costeSem += Math.round((eSem - dSem) * costeDe(k) * 100) / 100;
    });
    costeSem = Math.round(costeSem * 100) / 100;
    html += `<tr class="res-pan-costefila"><th class="res-pan-prod" colspan="2">Total Coste</th>` +
      `<td colspan="7"></td>` +
      `<td class="res-pan-tot">${euros(costeSem)}</td></tr>` +
      `</table></div>` +
      `<div class="res-pan-coste-nota">Total coste semana ${si + 1}: ${euros(costeSem)}` +
      ` · <span style="font-weight:600">${leyendaCoste}</span></div>`;
  });

  /* el total del mes, con la entrada y la devolución por separado */
  html += `<h2 class="bloque">Total del mes` +
    `<small>entrada y devolución, por separado · ${leyendaCoste}</small></h2>` +
    `<div class="res-cuatro">` +
    `<div class="res-cuatro-fila res-cuatro-cab"><span>Pan</span>` +
    `<span>Entrada</span><span>Devolución</span><span>Coste</span></div>`;
  PANES_ZUAZA.forEach(([k, nombre]) => {
    html += `<div class="res-cuatro-fila"><span>${nombre} ` +
      `<small style="color:#7A837D">· coste ${euros(totMes[k].coste)}</small></span>` +
      `<span>${totMes[k].e || ""}</span><span>${totMes[k].d || ""}</span>` +
      `<span>${totMes[k].importe ? euros(totMes[k].importe) : ""}</span></div>`;
  });
  html += `<div class="res-cuatro-fila res-cuatro-total"><span>Total</span>` +
    `<span>${granE || ""}</span><span>${granD || ""}</span>` +
    `<span>${euros(granCoste)}</span></div></div>` +
    `<div class="res-pan-texto"><b>Total coste del mes: ${euros(granCoste)}</b>` +
    `<br><small>${leyendaCoste} · Σ (entradas − devoluciones) × coste de compra de cada pan</small></div>`;
  return html;
}

function moverMesZuaza(n){
  const base = (zuazaMes && /^[0-9]{4}-[0-9]{2}$/.test(zuazaMes)) ? zuazaMes : String(DIA).slice(0, 7);
  const p = base.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1 + n, 1);
  zuazaMes = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
  pinta();
}

function moverFechaZuaza(n){
  const d = new Date(fechaSel + "T12:00:00");
  d.setDate(d.getDate() + n);
  fechaSel = d.toISOString().slice(0, 10);
  pinta();
  guardaVista();
}

function hoyZuaza(){
  fechaSel = DIA;
  pinta();
}

function pintaZuaza(){
  const c = document.getElementById("cuerpo");
  if(zuaCotejo){
    c.innerHTML = pintaCotejoZuaza();
    const s0 = document.getElementById("sub");
    if(s0) s0.textContent = "Registro de panes · Zuaza · cotejar la factura";
    return;
  }
  if(zuazaResumenMes){
    c.innerHTML = pintaResumenZuaza();
    const s = document.getElementById("sub");
    if(s) s.textContent = "Registro de panes · Zuaza · resumen por semanas";
    return;
  }
  const f = fechaPan();
  const dia = (zuaza || {})[f] || {};
  const dev = dia.devolucion || {};
  const ent = dia.entrada || {};
  const ped = dia.pedido || {};
  const v = (x)=> (x === null || x === undefined) ? "" : x;

  let html = botonesPan() + `<h2 class="bloque">Zuaza<small>${bonito(f)}</small></h2>` +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="zuazaResumenMes=true; zuazaCosteUltima=false; zuazaMes='${String(f).slice(0,7)}'; pinta()">` +
    `📊 Resumen del mes</button>` +
    `<button class="btn-add-2" type="button" onclick="abrirCotejoZuaza('${String(f)}')">` +
    `🧾 Cotejar con la factura</button></div>`;
  /* pedir el pan de mañana desde aquí, sin esperar al aviso (D-350) */
  html += `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add" type="button" onclick="abrirPedidoPan('zuaza')">` +
    `📞 Pedir el pan de mañana</button></div>`;

  if(quien.puesto !== "tienda"){
    html += `<div style="display:flex;gap:8px;margin:10px 0;flex-wrap:wrap">
      <button class="btn-add-2" type="button" onclick="moverFechaZuaza(-1)">◀ día anterior</button>
      <button class="btn-add-2" type="button" onclick="hoyZuaza()">hoy</button>
      <button class="btn-add-2" type="button" onclick="moverFechaZuaza(1)">día siguiente ▶</button>
    </div>`;
  }

  html += `<div class="lista"><div class="item">
      <div class="cab-item"><span class="txt">
        <b>Primero la devolución. Después la entrada.</b>
        <span class="n">Lo que vuelve al proveedor y lo que llega hoy.</span>
      </span></div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-top:8px">
        <tr>
          <th style="text-align:left;padding:6px 4px">Pan</th>
          <th style="padding:6px 4px">Devolución</th>
          <th style="padding:6px 4px">Entrada</th>
        </tr>`;

  PANES_ZUAZA.forEach(([k, n, precio])=>{
    html += `<tr>
        <td style="padding:6px 4px">${n} <small style="color:#8a938f">${precio} €</small></td>
        <td style="padding:6px 4px;text-align:center">
          <input type="number" min="0" inputmode="decimal" id="z-d-${k}"
                 value="${v(dev[k])}" style="width:78px;text-align:center"></td>
        <td style="padding:6px 4px;text-align:center">
          <input type="number" min="0" inputmode="decimal" id="z-e-${k}"
                 value="${v(ent[k])}" style="width:78px;text-align:center"></td>
      </tr>`;
  });

  html += `</table>
      <div class="nueva-nota">
        <button class="btn-add" type="button" onclick="guardarZuaza()">Guardar el pan de este día</button>
        <span class="pista" style="margin-left:8px">${dia.h ? "apuntado a las " + dia.h : ""}</span>
      </div>

    </div></div>`;

  html += bloqueAjustesProveedor("zuaza");
  c.innerHTML = html;
}

async function guardarZuaza(){
  const f = fechaPan();
  const recoge = (pre)=>{
    const x = {};
    for(const [k] of PANES_ZUAZA){
      const val = valorDe("z-" + pre + k, "");
      x[k] = (val === "" || val === null) ? "" : val;
    }
    return x;
  };
  ponerSync("trabajando", "Guardando el pan de Zuaza…");
  try{
    for(const par of [["devolucion", "d-"], ["entrada", "e-"]]){
      const r = await fetch("/api/zuaza", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fecha: f, cual: par[0], quien: quien.id, valores: recoge(par[1]) })
      });
      if(!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      if(!d.ok) throw new Error(d.error || "no se guardó");
      zuaza = d.zuaza || {};
    }
    ponerSync("ok", "Pan de Zuaza guardado");
  }catch(e){
    ponerSync("error", "No se pudo guardar el pan de Zuaza");
  }
  pinta();
}

/* ------------------------------------------------ LA TAHONA, A DOS COLUMNAS
   Entrada y devolución en la misma hoja, como Zuaza pero al revés:
   primero la entrada, después la devolución.
   Las casillas llevan nombre propio (tahE / tahD) para no confundirse. */
const PANES_TAHONA_DOS = [
  ["txapata", "Txapata"],
  ["txapatita", "Txapatita"],
  ["barra", "Barra de Pan"],
  ["cuarto", "Cuarto de Pan"],
  ["txoripan", "Txoripan Tahona"]
];

/* PanMalato se hace en la tienda: sus productos no van a proveedor. */
const PANES_PANMALATO = [
  ["mediterranea", "Mediterránea"],
  ["premiere", "Premiere"],
  ["baguette", "Baguette"],
  ["txapata_lena", "Txapata Leña"],
  ["trainera_cereales", "Trainera Cereales"],
  ["trainera_maiz", "Trainera Maíz"],
  ["hogaza_sartaceno", "Hogaza Trigo Sartaceno"]
];

/* LOS PRECIOS DE COMPRA DE LA TAHONA (sin IVA) ya NO están escritos aquí:
   salen de docs/precios/tarifas-pan-tahona.json (D-428), igual que los de
   Zuaza. PRECIOS_TAHONA se construye al cargar y en cada pinta() con la
   tarifa vigente (DIA). Todos los artículos llevan IVA del 4 % y recargo de
   equivalencia del 0,5 %: se suman en la estimación de la factura. */
const IVA_TAHONA = 0.04;
const RE_TAHONA = 0.005;

/* EL RESUMEN MENSUAL DEL PAN DE LA TAHONA (D-352)
   Como la hoja de siempre: por cada pan, tres filas (Entr. · Dev. · Total)
   y una columna por día del mes, con el total del mes a la derecha. */
function pintaResumenTahona(){
  const mes = panMes || String(fechaSel || DIA).slice(0, 7);
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  const tituloMes = (MESES[p[1] - 1] || "") + " " + p[0];

  const numero = (dia, cual, k) => {
    const fecha = mes + "-" + String(dia).padStart(2, "0");
    const d = (tahona || {})[fecha] || {};
    const v = ((d[cual] || {})[k]);
    return (v === null || v === undefined || v === "") ? null : Number(v);
  };

  let html = `<h2 class="bloque">Pan de la tahona · ${tituloMes}` +
    `<small>como la hoja de siempre</small></h2>` +
    `<div class="notas-barra">` +
    `<button class="btn-add-2" type="button" onclick="panResumenMes=false; pinta()">◀ Volver al día</button>` +
    `<button class="btn-add-2" type="button" onclick="moverMesPan(-1)">◀ mes</button>` +
    `<button class="btn-add-2" type="button" onclick="panMes=''; pinta()">este mes</button>` +
    `<button class="btn-add-2" type="button" onclick="moverMesPan(1)">mes ▶</button>` +
    `</div>` +
    /* la estimación de la factura del mes (D-369) */
    bloqueFacturaTahona(mes) +
    /* el resumen, como una tabla de Excel (D-358) */
    `<h2 class="bloque">El resumen del mes` +
    `<small>pan · entradas · devoluciones · total</small></h2>` +
    tablaResumenTahona(mes) +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add" type="button" onclick="mandarResumenTahona('${mes}')">` +
    `📤 Mandar el resumen</button>` +
    `<button class="btn-add-2" type="button" onclick="compartirDesgloseTahona('${mes}')">` +
    `📊 Enviar la imagen (eliges a quién)</button>` +
    `<button class="btn-add-2" type="button" onclick="mandarDesgloseTahona('${mes}')">` +
    `📊 Al WhatsApp de la tahona</button></div>`;
  html += `<div class="res-pan-caja"><table class="res-pan"><tr>` +
    `<th class="res-pan-prod"></th>` +
    Array.from({length: dias}, (_, i) =>
      `<th class="res-pan-dia">${String(i + 1).padStart(2, "0")}</th>`).join("") +
    `<th class="res-pan-tot">Total</th></tr>`;

  const filas = [];
  let totalMes = 0;
  PANES_TAHONA_DOS.forEach(([k, nombre]) => {
    const sum = (cual) => {
      let s = 0, hay = false;
      for(let d = 1; d <= dias; d++){
        const v = numero(d, cual, k);
        if(v !== null){ s += v; hay = true; }
      }
      return hay ? s : null;
    };
    const totalPan = (entradas, devoluciones) => {
      let s = 0, hay = false;
      for(let d = 1; d <= dias; d++){
        const e = numero(d, "entrada", k), v = numero(d, "devolucion", k);
        if(e !== null || v !== null){ s += (e || 0) - (v || 0); hay = true; }
      }
      return hay ? s : null;
    };
    const total = totalPan();
    if(total) totalMes += total;
    const celda = (cual, esTotal) => {
      let out = "";
      for(let d = 1; d <= dias; d++){
        const e = numero(d, "entrada", k), v = numero(d, "devolucion", k);
        let x = null;
        if(esTotal) x = (e === null && v === null) ? null : (e || 0) - (v || 0);
        else x = (cual === "entrada") ? e : v;
        out += `<td class="res-pan-c${x === null ? " vacio" : ""}">` +
          (x === null ? "" : x) + `</td>`;
      }
      return out;
    };
    filas.push(`<tr><th class="res-pan-prod" rowspan="3">${nombre}</th>` +
      `<td class="res-pan-et">Entr.</td>` + "" + `</tr>`);  /* se reescribe abajo */
    filas.pop();
    html += `<tr class="res-pan-primera"><th class="res-pan-prod" rowspan="3">${nombre}` +
      `<br><b class="res-pan-tot-prod">${total === null ? "" : total}</b></th>` +
      `<td class="res-pan-et">Entr.</td>` + celda("entrada", false) +
      `<td class="res-pan-tot"></td></tr>`;
    html += `<tr><td class="res-pan-et">Dev.</td>` + celda("devolucion", false) +
      `<td class="res-pan-tot"></td></tr>`;
    html += `<tr class="res-pan-total"><td class="res-pan-et">Total</td>` +
      celda(null, true) +
      `<td class="res-pan-tot">${total === null ? "" : total}</td></tr>`;
  });

  html += `<tr class="res-pan-totalmes"><th class="res-pan-prod">Total</th>` +
    `<td class="res-pan-et"></td>` +
    Array.from({length: dias}, () => `<td></td>`).join("") +
    `<td class="res-pan-tot">${totalMes}</td></tr>`;
  html += `</table></div>`;
  html += `<p class="pista" style="padding:6px 4px">Entr. − Dev. = Total · ` +
    `el total de la derecha es el del mes. Se puede arrastrar de lado para ver todos los días.</p>`;
  return html;
}

/* el mensaje del resumen mensual, con el formato que se manda a la tahona (D-353) */
function textoResumenTahona(mes){
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  const nombreMes = (MESES[p[1] - 1] || "");
  const bonitoMes = nombreMes.charAt(0).toUpperCase() + nombreMes.slice(1);
  const SALTO = String.fromCharCode(10);
  const partes = ["MALATO - LA TAHONA",
                  "Resumen Mensual " + bonitoMes + " (del 1 al " + dias + ")"];
  PANES_TAHONA_DOS.forEach(([k, nombre]) => {
    let ent = 0, dev = 0;
    for(let d = 1; d <= dias; d++){
      const fecha = mes + "-" + String(d).padStart(2, "0");
      const dia = (tahona || {})[fecha] || {};
      const e = (dia.entrada || {})[k], v = (dia.devolucion || {})[k];
      if(Number.isFinite(Number(e))) ent += Number(e);
      if(Number.isFinite(Number(v))) dev += Number(v);
    }
    /* el nombre corto, como en la hoja: «Barra», «Cuarto», «Txoripan» */
    const corto = nombre.replace(" de Pan", "").replace(" Tahona", "");
    partes.push(corto + ": " + (ent - dev) + " ud (" + ent + " entr - " + dev + " devol)");
  });
  return partes.join(SALTO);
}

/* LA TABLA DEL DESGLOSE, DIBUJADA (D-354)
   WhatsApp no respeta las columnas en el texto, así que el desglose se manda
   como imagen: la misma tabla que se ve en pantalla. */
function dibujarDesgloseTahona(mes){
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  const ANCHO_PROD = 150, ANCHO_ET = 44, ANCHO_DIA = 30, ANCHO_TOT = 46;
  const ALTO_FILA = 20, ALTO_CAB = 26;
  const filas = PANES_TAHONA_DOS.length * 3 + 1;
  const ancho = ANCHO_PROD + ANCHO_ET + dias * ANCHO_DIA + ANCHO_TOT + 8;
  const alto = ALTO_CAB + filas * ALTO_FILA + 8;
  const c = document.createElement("canvas");
  const ESCALA = 2;                     /* para que se vea nítida */
  c.width = ancho * ESCALA; c.height = alto * ESCALA;
  const g = c.getContext("2d");
  g.scale(ESCALA, ESCALA);
  g.fillStyle = "#FFFFFF"; g.fillRect(0, 0, ancho, alto);
  g.font = "11px sans-serif"; g.textBaseline = "middle";
  const linea = (x1, y1, x2, y2) => { g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke(); };

  const dato = (dia, cual, k) => {
    const fecha = mes + "-" + String(dia).padStart(2, "0");
    const d = (tahona || {})[fecha] || {};
    const v = (d[cual] || {})[k];
    return (v === null || v === undefined || v === "") ? null : Number(v);
  };

  /* cabecera */
  g.fillStyle = "#EFEBE0"; g.fillRect(0, 0, ancho, ALTO_CAB);
  g.fillStyle = "#1F2A24"; g.font = "bold 11px sans-serif";
  g.textAlign = "center";
  for(let d = 1; d <= dias; d++){
    const x = ANCHO_PROD + ANCHO_ET + (d - 1) * ANCHO_DIA;
    g.fillText(String(d).padStart(2, "0"), x + ANCHO_DIA / 2, ALTO_CAB / 2);
  }
  g.fillText("Total", ANCHO_PROD + ANCHO_ET + dias * ANCHO_DIA + ANCHO_TOT / 2, ALTO_CAB / 2);
  /* el nombre del mes, arriba a la izquierda */
  g.textAlign = "left";
  const nombreMesImg = (MESES[p[1] - 1] || "") + " " + p[0];
  g.fillText("Tahona · " + nombreMesImg, 4, ALTO_CAB / 2);

  let y = ALTO_CAB;
  g.strokeStyle = "#CFCABE"; g.lineWidth = 1;
  PANES_TAHONA_DOS.forEach(([k, nombre]) => {
    const corto = nombre.replace(" de Pan", "").replace(" Tahona", "");
    let ent = 0, dev = 0;
    for(let d = 1; d <= dias; d++){
      const e = dato(d, "entrada", k), v = dato(d, "devolucion", k);
      if(e !== null) ent += e;
      if(v !== null) dev += v;
    }
    const total = ent - dev;
    const filasDatos = [
      ["Entr.", (d) => dato(d, "entrada", k), ""],
      ["Dev.", (d) => dato(d, "devolucion", k), ""],
      ["Total", (d) => {
        const e = dato(d, "entrada", k), v = dato(d, "devolucion", k);
        return (e === null && v === null) ? null : (e || 0) - (v || 0);
      }, total]
    ];
    filasDatos.forEach(([etiq, val, tot], i) => {
      if(i === 0){ g.fillStyle = "#F7F5EE"; g.fillRect(0, y, ancho, ALTO_FILA); }
      if(i === 2){ g.fillStyle = "#FBF9F4"; g.fillRect(0, y, ancho, ALTO_FILA); }
      g.fillStyle = "#1F2A24";
      g.font = "bold 11px sans-serif";
      if(i === 0) g.fillText(corto, 4, y + ALTO_FILA / 2);
      g.font = "11px sans-serif";
      g.fillText(etiq, ANCHO_PROD + 2, y + ALTO_FILA / 2);
      g.textAlign = "center";
      for(let d = 1; d <= dias; d++){
        const v = val(d);
        if(v !== null){
          const x = ANCHO_PROD + ANCHO_ET + (d - 1) * ANCHO_DIA;
          g.fillText(String(v), x + ANCHO_DIA / 2, y + ALTO_FILA / 2);
        }
      }
      if(tot !== "" && tot !== null){
        g.font = "bold 11px sans-serif";
        g.fillText(String(tot), ANCHO_PROD + ANCHO_ET + dias * ANCHO_DIA + ANCHO_TOT / 2,
                   y + ALTO_FILA / 2);
      }
      g.textAlign = "left";
      linea(0, y + ALTO_FILA, ancho, y + ALTO_FILA);
      y += ALTO_FILA;
    });
  });
  /* la línea del total del mes */
  g.fillStyle = "#E7F2E9"; g.fillRect(0, y, ancho, ALTO_FILA);
  g.fillStyle = "#1F2A24"; g.font = "bold 11px sans-serif";
  g.fillText("Total mes", 4, y + ALTO_FILA / 2);
  let granTotal = 0;
  PANES_TAHONA_DOS.forEach(([k]) => {
    for(let d = 1; d <= dias; d++){
      const e = dato(d, "entrada", k), v = dato(d, "devolucion", k);
      if(e !== null || v !== null) granTotal += (e || 0) - (v || 0);
    }
  });
  g.textAlign = "center";
  g.fillText(String(granTotal), ANCHO_PROD + ANCHO_ET + dias * ANCHO_DIA + ANCHO_TOT / 2,
             y + ALTO_FILA / 2);
  g.textAlign = "left";
  /* las rayas verticales */
  g.strokeStyle = "#E1DDD2";
  const x0 = ANCHO_PROD + ANCHO_ET + dias * ANCHO_DIA;
  for(let d = 0; d <= dias; d++){
    const x = ANCHO_PROD + ANCHO_ET + d * ANCHO_DIA;
    linea(x, 0, x, y + ALTO_FILA);
  }
  linea(ANCHO_PROD, 0, ANCHO_PROD, y + ALTO_FILA);
  linea(ANCHO_PROD + ANCHO_ET, 0, ANCHO_PROD + ANCHO_ET, y + ALTO_FILA);
  linea(x0, 0, x0, y + ALTO_FILA);
  return c;
}

function descargarArchivo(blob, nombre){
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url; a.download = nombre;
  document.body.appendChild(a); a.click();
  setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 1500);
}

/* la imagen entera por la hoja de compartir: eliges tú a quién (D-356) */
async function compartirDesgloseTahona(mes){
  const m = mes || panMes || String(DIA).slice(0, 7);
  const canvas = dibujarDesgloseTahona(m);
  const blob = await new Promise(ok => canvas.toBlob(ok, "image/png"));
  if(!blob){ ponerSync("error", "No se pudo dibujar el desglose"); return; }
  const archivo = new File([blob], "desglose-tahona-" + m + ".png", { type: "image/png" });
  if(navigator.canShare && navigator.canShare({ files: [archivo] })){
    try{
      await navigator.share({ files: [archivo], title: "Desglose tahona " + m });
      ponerSync("ok", "Imagen compartida");
      return;
    }catch(e){ /* si se cancela, se sigue por el camino directo */ }
  }
  mandarDesgloseTahona(m);
}

function mandarDesgloseTahona(mes){
  /* directo al WhatsApp de la tahona, como el resumen (D-355).
     OJO: WhatsApp no deja adjuntar una imagen desde un enlace, así que la
     imagen se guarda y se abre el chat justo de la tahona para adjuntarla. */
  const m = mes || panMes || String(DIA).slice(0, 7);
  const p = m.split("-").map(Number);
  const nombreMes = (MESES[p[1] - 1] || "");
  const mesBonito = nombreMes.charAt(0).toUpperCase() + nombreMes.slice(1) + " " + p[0];
  const tel = TELEFONOS_PROVEEDOR["Tahona"];
  /* todo síncrono, para que el móvil no bloquee la descarga ni el WhatsApp */
  const canvas = dibujarDesgloseTahona(m);
  const data = canvas.toDataURL("image/png");
  const a = document.createElement("a");
  a.href = data;
  a.download = "desglose-tahona-" + m + ".png";
  document.body.appendChild(a);
  a.click();
  setTimeout(() => a.remove(), 1200);
  if(!tel){
    ponerSync("error", "No hay teléfono de la Tahona");
    return;
  }
  const texto = "MALATO - LA TAHONA" + String.fromCharCode(10) +
    "Desglose " + mesBonito + " (te lo mando en la imagen)";
  window.open("https://wa.me/" + tel + "?text=" + encodeURIComponent(texto), "_blank");
  ponerSync("ok", "Imagen guardada · adjúntala en el WhatsApp de la tahona");
}

/* el texto del resumen, listo para verlo en la pantalla */
/* la tabla del resumen: pan · entradas · devoluciones · total (D-358) */
/* LA ESTIMACIÓN DE LA FACTURA DE LA TAHONA (D-369)
   unidades netas del mes × precio de compra (sin IVA) + IVA 4 % + RE 0,5 % */
function bloqueFacturaTahona(mes){
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  let filas = "", base = 0, hayDatos = false;
  PANES_TAHONA_DOS.forEach(([k, nombre]) => {
    let ent = 0, dev = 0;
    for(let d = 1; d <= dias; d++){
      const fecha = mes + "-" + String(d).padStart(2, "0");
      const dia = (tahona || {})[fecha] || {};
      const e = (dia.entrada || {})[k], v = (dia.devolucion || {})[k];
      if(Number.isFinite(Number(e))) ent += Number(e);
      if(Number.isFinite(Number(v))) dev += Number(v);
    }
    const ud = ent - dev;
    /* D-428: la tarifa del MES que se muestra (vigente el último día del mes),
       no la de hoy: un resumen de 2026 se estima con los precios de 2026. */
    const precio = precioPanTahona(k, ultimoDiaMes(mes), "compra");
    const importe = ud * precio;
    if(ud) hayDatos = true;
    base += importe;
    const corto = nombre.replace(" de Pan", "").replace(" Tahona", "");
    filas += `<div class="res-cuatro-fila"><span>${corto}</span>` +
      `<span>${ud}</span><span>${euros(precio)}</span>` +
      `<span><b>${euros(importe)}</b></span></div>`;
  });
  const iva = base * IVA_TAHONA;
  const re = base * RE_TAHONA;
  const total = base + iva + re;
  let html = `<h2 class="bloque">Estimación de la factura` +
    `<small>precios de compra · IVA 4 % y recargo 0,5 % · tarifa a ${ultimoDiaMes(mes)}</small></h2>` +
    `<div class="res-cuatro">` +
    `<div class="res-cuatro-fila res-cuatro-cab"><span>Pan</span>` +
    `<span>Unidades</span><span>Precio</span><span>Importe</span></div>` +
    filas +
    `<div class="res-cuatro-fila"><span>Base</span><span></span><span></span>` +
    `<span><b>${euros(base)}</b></span></div>` +
    `<div class="res-cuatro-fila"><span>IVA 4 %</span><span></span><span></span>` +
    `<span>${euros(iva)}</span></div>` +
    `<div class="res-cuatro-fila"><span>Recargo 0,5 %</span><span></span><span></span>` +
    `<span>${euros(re)}</span></div>` +
    `<div class="res-cuatro-fila res-cuatro-total"><span>Total factura</span>` +
    `<span></span><span></span><span><b>${euros(total)}</b></span></div>` +
    `</div>`;
  if(!hayDatos){
    html += `<div class="aviso-item">Este mes todavía no tiene pan apuntado: ` +
      `la estimación saldría a cero.</div>`;
  }
  return html;
}

function tablaResumenTahona(mes){
  const p = mes.split("-").map(Number);
  const dias = new Date(p[0], p[1], 0).getDate();
  let totE = 0, totD = 0;
  let filas = "";
  PANES_TAHONA_DOS.forEach(([k, nombre]) => {
    let ent = 0, dev = 0;
    for(let d = 1; d <= dias; d++){
      const fecha = mes + "-" + String(d).padStart(2, "0");
      const dia = (tahona || {})[fecha] || {};
      const e = (dia.entrada || {})[k], v = (dia.devolucion || {})[k];
      if(Number.isFinite(Number(e))) ent += Number(e);
      if(Number.isFinite(Number(v))) dev += Number(v);
    }
    totE += ent; totD += dev;
    const corto = nombre.replace(" de Pan", "").replace(" Tahona", "");
    filas += `<div class="res-cuatro-fila"><span>${corto}</span>` +
      `<span>${ent}</span><span>${dev}</span><span><b>${ent - dev}</b></span></div>`;
  });
  filas += `<div class="res-cuatro-fila res-cuatro-total"><span>Total</span>` +
    `<span>${totE}</span><span>${totD}</span><span><b>${totE - totD}</b></span></div>`;
  return `<div class="res-cuatro">` +
    `<div class="res-cuatro-fila res-cuatro-cab"><span>Pan</span>` +
    `<span>Entradas</span><span>Devoluciones</span><span>Total</span></div>` +
    filas + `</div>`;
}

function textoResumenHtml(mes){
  return escapaTexto(textoResumenTahona(mes)).split(String.fromCharCode(10)).join("<br>");
}

function mandarResumenTahona(mes){
  const texto = textoResumenTahona(mes || panMes || String(DIA).slice(0, 7));
  const tel = TELEFONOS_PROVEEDOR["Tahona"];
  if(!tel){ ponerSync("error", "No hay teléfono de la Tahona"); return; }
  window.open("https://wa.me/" + tel + "?text=" + encodeURIComponent(texto), "_blank");
  ponerSync("ok", "Resumen preparado para mandar");
}

function moverMesPan(n){
  const base = panMes || String(fechaSel || DIA).slice(0, 7);
  const p = base.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1 + n, 1);
  panMes = d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0");
  pinta();
}

function pintaTahona(){
  const c = document.getElementById("cuerpo");
  const f = fechaPan();
  const dia = (tahona || {})[f] || {};
  const ent = dia.entrada || {};
  const dev = dia.devolucion || {};
  const v = (x)=> (x === null || x === undefined) ? "" : x;

  if(panResumenMes){
    c.innerHTML = pintaResumenTahona();
    const s = document.getElementById("sub");
    if(s) s.textContent = "Registro de panes · resumen del mes";
    return;
  }
  let html = botonesPan() + botonesDia() +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="panResumenMes=true; pinta()">` +
    `📊 Resumen del mes</button></div>` +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add" type="button" onclick="abrirPedidoPan('tahona')">` +
    `📞 Pedir el pan de mañana</button></div>` +
    `<h2 class="bloque">Tahona<small>${bonito(f)}</small></h2>` +
    `<div class="lista"><div class="item">
      <div class="cab-item"><span class="txt">
        <b>Primero la entrada. Después la devolución.</b>
        <span class="n">Lo que llega hoy y lo que vuelve al panadero.</span>
      </span></div>
      <table style="width:100%;border-collapse:collapse;font-size:13px;margin-top:8px">
        <tr>
          <th style="text-align:left;padding:6px 4px">Pan</th>
          <th style="padding:6px 4px">Entrada</th>
          <th style="padding:6px 4px">Devolución</th>
        </tr>`;

  PANES_TAHONA_DOS.forEach(([k, n])=>{
    html += `<tr>
        <td style="padding:6px 4px">${n} <small style="color:#8a938f">${precioConComa(precioPanTahona(k, undefined, "venta"))} €</small></td>
        <td style="padding:6px 4px;text-align:center">
          <input type="number" min="0" inputmode="decimal" id="tahE-${k}"
                 value="${v(ent[k])}" style="width:78px;text-align:center"></td>
        <td style="padding:6px 4px;text-align:center">
          <input type="number" min="0" inputmode="decimal" id="tahD-${k}"
                 value="${v(dev[k])}" style="width:78px;text-align:center"></td>
      </tr>`;
  });

  html += `</table>
      <div class="nueva-nota">
        <button class="btn-add" type="button" onclick="guardarTahonaDos()">Guardar el pan de este día</button>
      </div>
    </div></div>`;

  /* el informe del pan, aquí (la Jefa), no en su día (D-357) */
  if(quien.puesto === "gerencia") html += bloqueTahonaResumen();
  html += bloqueAjustesProveedor("tahona");
  c.innerHTML = html;
}

async function guardarTahonaDos(){
  const f = fechaPan();
  const recoge = (pre)=>{
    const x = {};
    for(const p of PANES_TAHONA_DOS){
      const val = valorDe("tah" + pre + "-" + p[0], "");
      x[p[0]] = (val === "" || val === null) ? "" : val;
    }
    return x;
  };
  ponerSync("trabajando", "Guardando el pan de la tahona…");
  try{
    for(const par of [["entrada", "E"], ["devolucion", "D"]]){
      const r = await fetch("/api/tahona", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ fecha: f, cual: par[0], quien: quien.id, valores: recoge(par[1]) })
      });
      if(!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      if(!d.ok) throw new Error(d.error || "no se guardó");
      tahona = d.tahona || {};
    }
    ponerSync("ok", "Pan de la tahona guardado");
  }catch(e){
    ponerSync("error", "No se pudo guardar el pan de la tahona");
  }
  pinta();
}

function pintaCalendario(){
  const trozos = fechaSel.split("-").map(Number);
  const a = trozos[0], m = trozos[1];
  const cuantos = new Date(a, m, 0).getDate();
  const hueco = (new Date(a, m - 1, 1).getDay() + 6) % 7;

  /* El aviso de pedir NO va aquí: ya sale arriba en la pantalla principal (D-336).
     Primero el calendario, luego los botones y luego lo del día. */
  let html = `<div class="cal-cab">
      <button class="dia-btn" id="cal-ant" type="button">◀</button>
      <span class="cal-mes">${MESES[m-1]} de ${a}</span>
      <button class="dia-btn" id="cal-sig" type="button">▶</button>
      <button class="dia-btn" id="cal-hoy" type="button">Hoy</button>
    </div><div class="mes">`;
  ["L","M","X","J","V","S","D"].forEach(x => { html += `<div class="mes-cab">${x}</div>`; });
  for(let i = 0; i < hueco; i++) html += `<div></div>`;
  for(let d = 1; d <= cuantos; d++){
    const f = a + "-" + String(m).padStart(2, "0") + "-" + String(d).padStart(2, "0");
    const hayNota = notasDelDia(f).length;
    const hayEnc = (encargos || []).some(e => !e.hecho && e.f === f);
    /* el día tiene encargo si ese día hay entrega, o si ese día toca pedirlo */
    const hayEncF = (encargosFecha || []).some(e =>
      esDiaDeEntrega(e, f) ||
      (e.antelacion && esDiaDeEntrega(e, sumarDias(f, e.antelacion))));
    const hay = hayNota || hayEnc || hayEncF;
    const cl = "mes-dia" + (f === DIA ? " hoy" : "") + (f === fechaSel ? " sel" : "") +
               (hay ? " con-nota" : "");
    const punto = hay
      ? `<span class="punto-nota${(hayEnc || hayEncF) ? " es-encargo" : ""}"></span>` : "";
    html += `<div class="${cl}" data-cf="${f}">${d}${punto}</div>`;
  }
  html += `</div>`;

  /* Las tareas extra NO se listan aquí: van a las tareas del día de su
     puesto, que es donde se trabajan. En el calendario solo se AÑADEN.
     (Antes salían en los dos sitios y se trabajaban en ninguno.) */

  /* los tres botones: el calendario primero, y luego lo que se quiera hacer */
  /* el número del botón: todas las que quedan sin hacer, de los dos tipos (D-317) */
  const cuantasNotas = notasPendientesTipo("personal").length + notasPendientesTipo("general").length;
  const botonCal = ([k, n, d]) =>
    `<button class="menu-btn${calBloque === k ? " activo" : ""}" ` +
    `type="button" onclick="abrirCal('${k}')">` +
    `<span class="menu-dibujo">${d}</span><b>${n}</b>` +
    ((k === "notas" && cuantasNotas)
      ? `<span class="menu-num">${cuantasNotas}</span>` : "") +
    `</button>`;
  /* primera fila: los encargos y las tareas */
  html += `<div class="menu-grupo cal-menu cal-fila-2">` +
    [["encargos", "Encargos", "📦"], ["tareas", "Tareas", "✏️"]]
      .map(botonCal).join("") + `</div>`;
  /* segunda fila: cascadas y llamadas (las notas tienen su pantalla, D-409) */
  html += `<div class="menu-grupo cal-menu">` +
    [["cascadas", "Cascadas", "🔗"], ["llamadas", "Llamadas", "📞"]]
      .map(botonCal).join("") + `</div>`;

  if(calBloque === "llamadas") html += bloqueLlamada();
  if(calBloque === "encargos"){
    /* primero el alta (D-338) y debajo los encargos de este día */
    html += bloqueFormEncargo();
    const encPedir = encargosParaPedir(fechaSel);
    /* lo ya entregado se va al final de la lista, para que no moleste (D-414) */
  const encLlegan = encargosParaRecibir(fechaSel).slice().sort((a, b) =>
    (estadoEncargo(a, fechaSel).entregado ? 1 : 0) -
    (estadoEncargo(b, fechaSel).entregado ? 1 : 0));
    if(encPedir.length || encLlegan.length){
      const cuantos = encPedir.length + encLlegan.length;
      html += `<h2 class="bloque">Encargos de este día` +
        `<small>${cuantos} ${cuantos === 1 ? "encargo" : "encargos"}</small></h2>` +
        `<div class="enc-lista-cal">`;
      encLlegan.forEach(e => { html += filaEncargoCal(e, fechaSel, "llega"); });
      encPedir.forEach(({e, para}) => { html += filaEncargoCal(e, para, "pedir"); });
      html += `</div>`;
    }
  }
  if(calBloque === "cascadas") html += bloqueListaCascadas();

  /* anadir una tarea extra a un puesto para este día */
  if(calBloque === "tareas") html += `<div class="nueva-nota fila-tarea">
      <button id="btn-nueva-tarea" class="btn-add-2" type="button" onclick="formTarea=!formTarea; pinta()">+ Añadir una tarea extra</button>
      <span class="pista">Se le añadirá a sus tareas de ese día y turno</span>
    </div>`;
  if(formTarea && calBloque === "tareas"){
    const ops = `<option value="tienda"${puestoTarea==="tienda"?" selected":""}>Tienda</option>` +
      `<option value="coordinacion"${puestoTarea==="coordinacion"?" selected":""}>Coordinación</option>` +
      `<option value="gerencia"${puestoTarea==="gerencia"?" selected":""}>Jefa</option>` +
      `<option value="asador"${puestoTarea==="asador"?" selected":""}>Asador</option>`;
    /* ¿tarea extra normal, o una que lanza una cascada? (D-316) */
    const puedeCasc = (quien.puesto === "coordinacion" || quien.puesto === "gerencia");
    html += `<div class="nueva-nota">
        <button class="btn-add${modoTarea === "extra" ? "" : "-2"}" type="button"
                onclick="ponerModoTarea('extra')">Extra</button>` +
      (puedeCasc
        ? `<button class="btn-add${modoTarea === "cascada" ? "" : "-2"}" type="button"
                onclick="ponerModoTarea('cascada')">En cascada</button>`
        : "") +
      `<span class="pista" style="flex:1 0 100%">${modoTarea === "cascada"
        ? "Se elige de las cascadas que hay guardadas"
        : "Una tarea suelta, sin cadena"}</span>
      </div>`;
    if(modoTarea === "cascada" && puedeCasc){
      const cadenas = cadenasDeCascadas();
      html += `<div class="nueva-nota">
          <select id="tarea-cadena" onchange="usarCadena(this.value)">
            <option value="">Elige una cascada…</option>
            ${cadenas.map((c, i) =>
              `<option value="${i}">${nombresDeCadena(c).map(nombreBonitoTarea).map(escapaTexto).join(" → ")}</option>`).join("")}
          </select>
          <span class="pista">Las mismas del botón «Cascadas»</span>
        </div>`;
    }
    html += `<div class="nueva-nota">
        <input type="text" id="tarea-txt" oninput="alEscribirTarea(this.value)" maxlength="300"
               autocomplete="off" placeholder="Qué hay que hacer…" value="${textoTarea}">
        <div id="tarea-sug" class="sug-caja"></div>
        <select id="tarea-puesto" onchange="puestoTarea=this.value">${ops}</select>
        <span class="pista" style="flex:1 0 100%">Se añade a ${NOMBRE_PUESTO[puestoTarea] || puestoTarea}</span>
        <select id="tarea-turno" onchange="turnoTarea=this.value">
          <option value=""${turnoTarea===""?" selected":""}>Sin turno</option>
          <option value="manana"${turnoTarea==="manana"?" selected":""}>Mañana</option>
          <option value="tarde"${turnoTarea==="tarde"?" selected":""}>Tarde</option>
        </select>
        <select id="tarea-tipo" onchange="tipoTarea=this.value" title="Extra: cuando se pueda · Urgente: hoy y ya">
          <option value="extra"${tipoTarea==="extra"?" selected":""}>Extra</option>
          <option value="urgente"${tipoTarea==="urgente"?" selected":""}>Urgente</option>
        </select>
        <button id="tarea-add" class="btn-add" type="button" onclick="anadirTareaExtra()">Añadir</button>
      </div>` +
      /* los pasos de la cascada, solo si se ha elegido «En cascada» (D-316) */
      ((modoTarea === "cascada" && (quien.puesto === "coordinacion" || quien.puesto === "gerencia"))
        ? `<div class="casc-caja">
             <b class="casc-tit">Cuando se haga, crear…</b>` +
           cascHijos.map((h, i) => filaHijo(h, i)).join("") +
           `<div class="nueva-nota" style="border:none">
              <button class="btn-add-2" type="button" onclick="anadirHijo()">+ otra</button>
              <span class="pista">Se creará sola al tachar esta tarea</span>
            </div></div>`
        : "");
  }

  document.getElementById("cuerpo").innerHTML = html;
  document.getElementById("sub").textContent = "Calendario · " + bonito(fechaSel);
  document.getElementById("ptxt").textContent = "—";
  document.getElementById("ppct").textContent = "";
  document.getElementById("pbar").style.width = "0%";

  document.getElementById("cal-ant").addEventListener("click", ()=>{
    let x = a, y = m - 1;
    if(y < 1){ y = 12; x--; }
    fechaSel = x + "-" + String(y).padStart(2, "0") + "-01";
    pinta();
  });
  document.getElementById("cal-sig").addEventListener("click", ()=>{
    let x = a, y = m + 1;
    if(y > 12){ y = 1; x++; }
    fechaSel = x + "-" + String(y).padStart(2, "0") + "-01";
    pinta();
  });
  document.getElementById("cal-hoy").addEventListener("click", ()=>{ fechaSel = DIA; pinta(); });
  document.querySelectorAll("[data-cf]").forEach(el=>{
    el.addEventListener("click", ()=>{ fechaSel = el.dataset.cf; textoNota = ""; pinta(); });
  });
  /* el Enter guarda la nota; el resto de los campos van por atributo */
  const inpNota = document.getElementById("nota-txt");
  if(inpNota){
    inpNota.addEventListener("keydown", e=>{
      if(e.key === "Enter"){ e.preventDefault(); guardarNota(); }
    });
  }
  document.getElementById("tarea-txt") && (()=>{
    const t = document.getElementById("tarea-txt");
    t.addEventListener("input", ()=>{ textoTarea = t.value; });
    t.addEventListener("keydown", e=>{ if(e.key === "Enter"){ e.preventDefault(); anadirTareaExtra(); }});
  })();
  document.querySelectorAll("[data-borrar-enc]").forEach(b=>{
    b.addEventListener("click", async e=>{ e.stopPropagation(); await encargoBorrar(b.dataset.borrarEnc); });
  });
}

/* ------------------------------------------- EL BLOQUE «NOTAS»
   Las notas del día elegido: las suyas y las que se arrastran de días
   anteriores (notasDelDia hace ese cálculo). */
function notaDelDiaTexto(f){
  const w = semanaDe(f);
  const d = DIAS.find(x => x[0] === w);
  return (d ? d[1] : "") + " " + bonito(f);
}

/* ---------------------------------------------------------- LAS NOTAS (D-317)
   Al entrar se elige PERSONAL o GENERAL. Cada una tiene tres botones:
   Crear nota · Ver notas (las que están sin hacer) · Histórico (las hechas).
   Personal: la ve solo su puesto (la Jefa, todas). General: la ve todo el mundo. */
/* las personas, para las notas personales de uno en uno (D-319) */
const GENTE_NOTAS_BASE = [
  ["op1", "Tienda 1"], ["op2", "Tienda 2"], ["op3", "Tienda 3"],
  ["co1", "Coordinadora 1"], ["co2", "Coordinadora 2"],
  ["ge1", "Jefa"]
];
let GENTE_NOTAS = GENTE_NOTAS_BASE.slice();
function actualizarGenteNotas(){
  /* La lista de personas sigue a las trabajadoras de alta: quita las que ya
     no están y añade las nuevas (también fuera de las plazas de siempre). */
  const ids = Object.keys(INICIALES || {});
  if(!ids.length){ GENTE_NOTAS = GENTE_NOTAS_BASE.slice(); return; }
  const orden = { tienda: 0, coordinacion: 1, gerencia: 2, asador: 3 };
  GENTE_NOTAS = ids.map(id => {
    const p = INICIALES[id] || {};
    const et = p.puesto === "tienda" ? "Tienda " + p.numero
      : p.puesto === "coordinacion" ? "Coordinadora " + p.numero
      : p.puesto === "gerencia" ? "Jefa"
      : (p.ini || ("Asador " + p.numero));
    return { id: id, et: et, orden: orden[p.puesto] === undefined ? 9 : orden[p.puesto],
      numero: Number(p.numero) || 0 };
  }).sort((a, b) => (a.orden - b.orden) || (a.numero - b.numero) || a.id.localeCompare(b.id))
    .map(x => [x.id, x.et]);
}
let notasTipo = "";
let fechaNota = "";   /* la fecha de la nota nueva; vacía = hoy (D-409) */    /* "" = elegir · "personal" · "general" */
let notasPuesto = "";   /* la Jefa: ver las personales de un puesto ("" = todas) */

/* ¿la nota es de ese puesto? Vale tanto si va al puesto como a una persona suya */
function notaDePuesto(n, puesto){
  if(!puesto) return true;
  const para = String((n || {}).para || "");
  if(para === puesto) return true;
  const info = (INICIALES || {})[para];
  if(info && info.puesto) return info.puesto === puesto;
  const g = (GENTE_NOTAS || []).find(x => x[0] === para);
  if(!g) return false;
  return (puesto === "tienda" && para.indexOf("op") === 0) ||
         (puesto === "coordinacion" && para.indexOf("co") === 0) ||
         (puesto === "gerencia" && para.indexOf("ge") === 0);
}
let notasVista = "";   /* "" = los tres botones · "ver" · "historico" */

function notasDeTipo(tipo){
  return (notas || []).filter(n => {
    const esPersonal = n.tipo === "personal";
    if(tipo === "personal" ? !esPersonal : esPersonal) return false;
    if(!notaVisible(n)) return false;
    /* la Jefa puede mirarlas por puesto (D-343) */
    if(esPersonal && quien && quien.puesto === "gerencia" && notasPuesto){
      return notaDePuesto(n, notasPuesto);
    }
    return true;
  });
}
/* las que están sin tickar: la más antigua primero (lleva más esperando) */
function notasPendientesTipo(tipo){
  return notasDeTipo(tipo).filter(n => !n.hecha)
    .sort((a, b) => String(a.fecha || "").localeCompare(String(b.fecha || "")));
}
/* el histórico: la más reciente primero (la última que se tickeó, arriba) */
function notasHechasTipo(tipo){
  return notasDeTipo(tipo).filter(n => n.hecha)
    .sort((a, b) => String(b.fHecha || b.fecha || "")
      .localeCompare(String(a.fHecha || a.fecha || "")));
}
function fechaCorta(f){
  const s = String(f || "");
  if(!/^\\d{4}-\\d{2}-\\d{2}$/.test(s)) return "—";
  return s.slice(8, 10) + "/" + s.slice(5, 7);
}
function abrirNotasTipo(t){
  notasTipo = (t === "personal") ? "personal" : "general";
  notasVista = ""; formNota = false; textoNota = ""; paraNota = ""; notasPuesto = "";
  if(notasTipo === "personal" && quien) paraNota = quien.id;   /* por defecto, para mí */
  pinta();
}
function volverNotas(){
  notasTipo = ""; notasVista = ""; formNota = false; textoNota = "";
  pinta();
}
function verNotas(v){
  notasVista = (notasVista === v) ? "" : v;
  formNota = false;
  pinta();
}
/* contestar a quien puso la nota (D-409) */
async function contestarNota(id){
  const n = (notas || []).find(x => x.id === id);
  if(!n) return;
  const quienPuso = nombreDe(n.quien) || "quien la puso";
  const texto = prompt("Contestar a " + quienPuso + ":");
  if(texto === null) return;
  if(!String(texto).trim()){ toast("Escribe la respuesta", true); return; }
  ponerSync("trabajando", "Mandando la respuesta…");
  try{
    const r = await fetch("/api/nota-contestar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: n.id, quien: quien.id, texto: String(texto).trim() })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    ponerSync("ok", "Respuesta enviada");
  }catch(e){
    ponerSync("error", "No se pudo mandar la respuesta");
  }
  pinta();
}

function crearNota(){
  formNota = !formNota;
  if(!formNota) textoNota = "";
  if(formNota && notasTipo === "personal" && !paraNota && quien && quien.puesto !== "gerencia"){
    paraNota = quien.puesto;
  }
  if(formNota) saltarAlCampo("#nota-txt");
  pinta();
}

function bloqueNotas(){
  if(!notasTipo) return bloqueElegirNotas();
  const tipo = notasTipo;
  const nombre = tipo === "personal" ? "Personal" : "General";
  const pend = notasPendientesTipo(tipo);
  const hechas = notasHechasTipo(tipo);
  let html = `<h2 class="bloque">Notas · ${nombre}` +
    `<small>${pend.length ? pend.length + " sin hacer" : "nada pendiente"}` +
    `${hechas.length ? " · " + hechas.length + " en el histórico" : ""}</small></h2>`;
  html += `<div class="notas-barra">
      <button class="btn-add-2" type="button" onclick="volverNotas()">◀ Personal / General</button>
      <button class="btn-add" type="button" onclick="crearNota()">${formNota ? "Cancelar" : "＋ Crear nota"}</button>
      <button class="btn-add-2" type="button" onclick="verNotas('ver')">Ver notas (${pend.length})</button>
      <button class="btn-add-2" type="button" onclick="verNotas('historico')">Histórico (${hechas.length})</button>
    </div>`;
  /* la Jefa: las personales, separadas por puesto (D-343) */
  if(tipo === "personal" && quien && quien.puesto === "gerencia"){
    const puestos = [["", "Todas"], ["tienda", "Tienda"],
                     ["coordinacion", "Coordinación"], ["gerencia", "Jefa"],
                     ["asador", "Asador"]];
    const cuenta = (p) => (notas || []).filter(n => n.tipo === "personal" &&
      !n.hecha && notaVisible(n) && notaDePuesto(n, p)).length;
    html += `<div class="notas-barra">` + puestos.map(([k, n]) =>
      `<button class="btn-add-2${notasPuesto === k ? " activo" : ""}" type="button" ` +
      `onclick="notasPuesto='${k}'; pinta()">${n}` +
      `${cuenta(k) ? " (" + cuenta(k) + ")" : ""}</button>`).join("") + `</div>`;
  }
  if(formNota) html += formNotaHtml();
  if(notasVista === "ver"){
    html += pend.length
      ? `<div class="notas-lista">` + pend.map(n => filaNota(n, false)).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">No hay notas sin hacer.</div></div>`;
  } else if(notasVista === "historico"){
    html += hechas.length
      ? `<div class="notas-lista">` + hechas.map(n => filaNota(n, true)).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">Todavía no hay nada en el histórico.</div></div>`;
  } else if(!formNota){
    html += `<div class="lista"><p class="pista" style="padding:14px">` +
      `«Ver notas» enseña las que están sin hacer, con la fecha en que se pusieron. ` +
      `«Histórico», las que ya se hicieron y cuándo.</p></div>`;
  }
  return html;
}

function bloqueElegirNotas(){
  const p = notasPendientesTipo("personal"), g = notasPendientesTipo("general");
  return `<h2 class="bloque">Notas<small>¿de quién?</small></h2>` +
    `<div class="notas-barra">
      <button class="btn-add-2" type="button" onclick="abrirNotasTipo('personal')">
        Personal${p.length ? " (" + p.length + ")" : ""}</button>
      <button class="btn-add-2" type="button" onclick="abrirNotasTipo('general')">
        General${g.length ? " (" + g.length + ")" : ""}</button>
    </div>
    <div class="lista"><p class="pista" style="padding:14px">
      <b>Personal</b>: la ve solo el puesto al que va. <b>General</b>: la ve todo el mundo.
    </p></div>`;
}

/* El formulario: el tipo ya se ha elegido antes (personal o general) */
function formNotaHtml(){
  const yo = (quien && quien.id) || "";
  const para = paraNota || yo;
  const gente = GENTE_NOTAS.slice();
  if(yo && !gente.some(x => x[0] === yo)) gente.push([yo, nombreDe(yo) || yo]);
  return `<div class="nota-form">` +
    `<input type="text" id="nota-txt" maxlength="500" autocomplete="off" ` +
      `placeholder="Escribe la nota…" value="${escapaTexto(textoNota)}" ` +
      `oninput="textoNota=this.value">` +
    /* ¿para cuándo? por defecto, el día en que estamos (D-409) */
    `<div class="fila"><span class="pista">¿Para cuándo?</span>` +
      `<input type="date" id="nota-fecha" value="${fechaNota || fechaSel}" ` +
      `onchange="fechaNota=this.value">` +
      `<button class="btn-add-2" type="button" onclick="fechaNota=''; pinta()">Hoy</button></div>` +
    (notasTipo === "personal"
      ? `<div class="fila"><span class="pista">¿Para quién?</span>` +
        `<select id="nota-para" onchange="ponerParaNota(this.value)">` +
          gente.map(([id, n]) =>
            `<option value="${id}"${para === id ? " selected" : ""}>${escapaTexto(n)}</option>`).join("") +
        `</select></div>`
      : "") +
    `<div class="fila">` +
      `<button class="btn-add" type="button" onclick="guardarNota()">Guardar la nota</button>` +
      `<span class="pista">${notasTipo === "personal"
        ? "Solo la verá esa persona (y la Jefa)" : "La verá todo el mundo"}</span>` +
    `</div></div>`;
}
/* una nota en la lista: delante la fecha · después el texto y los datos.
   En el histórico, la fecha de creación y la de tickeo. */
function filaNota(n, esHistorico){
  const hecha = n.hecha === true;
  const fecha = fechaCorta(n.fecha);
  let meta = (n.tipo === "personal")
    ? "personal · " + (nombreDe(n.para) || NOMBRE_DE_PUESTO[n.para] || "sin puesto")
    : "general";
  if(quien && quien.puesto === "gerencia" && n.quien){
    meta += " · la escribió " + (nombreDe(n.quien) || "alguien");
  }
  if(esHistorico){
    meta = "tickada el " + fechaCorta(n.fHecha) +
      (n.qHecha ? " por " + (nombreDe(n.qHecha) || "") : "") + " · " + meta;
  }
  return `<div class="nota-fila${hecha ? " hecha" : ""}">` +
    `<span class="nota-fecha">${esHistorico ? fecha + " → " + fechaCorta(n.fHecha) : fecha}</span>` +
    (esHistorico ? "" :
      `<button class="nota-caja" type="button" data-nota="${n.id}" title="Tickear" ` +
      `aria-pressed="false" onclick="tickNota('${n.id}')">✓</button>`) +
    `<span class="nota-cuerpo">` +
      `<span class="nota-texto">${escapaTexto(n.texto)}</span>` +
      `<span class="nota-meta">${escapaTexto(meta)}</span>` +
      /* contestar a quien la puso (D-409) */
      ((n.respuestas || []).length
        ? `<span class="nota-resps">` + (n.respuestas || []).map(r =>
            `<span class="nota-resp"><b>${escapaTexto(nombreDe(r.q) || r.q || "")}</b> ` +
            `${escapaTexto(r.texto)} <small>${escapaTexto(r.h || "")}</small></span>`).join("") +
          `</span>`
        : "") +
      (!esHistorico && n.quien && n.quien !== (quien && quien.id)
        ? `<button class="btn-add-2 nota-contestar" type="button" ` +
          `onclick="contestarNota('${n.id}')">↩ contestar</button>`
        : "") +
      `</span>` +
    /* en el histórico, «deshacer»: vuelve a pendientes (D-318) */
    (esHistorico
      ? (notaTickeable(n)
          ? `<button class="btn-add-2 nota-deshacer" type="button" ` +
            `title="Volver a pendientes" onclick="tickNota('${n.id}')">↩ deshacer</button>`
          : "")
      : (notaBorable(n)
          ? `<button class="nota-x" type="button" title="Borrar" ` +
            `onclick="borrarNota('${n.id}')">✕</button>`
          : "")) +
    `</div>`;
}
function ponerParaNota(v){
  paraNota = String(v || "");
}

async function guardarNota(){
  const inp = document.getElementById("nota-txt");
  const texto = String((inp ? inp.value : textoNota) || "").trim();
  if(!texto){ ponerSync("error", "La nota está vacía"); return; }
  const tipo = notasTipo === "personal" ? "personal" : "general";
  let para = null;
  if(tipo === "personal"){
    const sel = document.getElementById("nota-para");
    para = String((sel ? sel.value : paraNota) || "");
    /* sin destinatario NO se guarda: lo pidió la propiedad */
    if(!para){
      ponerSync("error", "Elige el puesto de la nota personal");
      const s2 = document.getElementById("nota-para");
      if(s2) s2.focus();
      return;
    }
  }
  ponerSync("trabajando", "Guardando la nota…");
  try{
    const r = await fetch("/api/nota", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, fecha: fechaNota || fechaSel, texto: texto,
                             tipo: tipo, para: para })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    textoNota = ""; paraNota = ""; formNota = false;
    notasVista = "ver";   /* que se vea la que acaba de entrar */
    ponerSync("ok", "Nota guardada");
  }catch(e){
    ponerSync("error", "No se pudo guardar la nota");
  }
  pinta();
}

/* La casilla: NO borra la nota, la tickea (o la destickea). */
async function tickNota(id){
  ponerSync("trabajando", "Guardando…");
  try{
    const r = await fetch("/api/nota-hecha", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    ponerSync("ok", (d.nota && d.nota.hecha === false)
      ? "Vuelta a pendientes" : "Tickeada · al histórico");
  }catch(e){
    ponerSync("error", "No se pudo tickear la nota");
  }
  pinta();
}

/* se lee de la casilla en el momento del clic: asi no depende de que
   el enganche del campo haya funcionado */
function hijoNuevo(){
  return { que: "", p: "tienda", turno: "", cuando: "0" };
}

function ponerHijo(i, campo, valor){
  if(!cascHijos[i]) return;
  cascHijos[i][campo] = valor;
}

/* las mismas sugerencias que el campo de la tarea, pero para un hijo */
let SUGHIJO = {};

async function sugerirHijo(i, v){
  let lista = [];
  if(v && String(v).trim().length >= 2){
    try{
      const r = await fetch("/api/sugerencias", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ q: v })
      });
      const d = await r.json();
      lista = (d.sugerencias || []).slice(0, 8);
    }catch(e){ lista = []; }
  }
  SUGHIJO[i] = lista;
  const caja = document.getElementById("sugh" + i);
  if(!caja) return;
  caja.style.display = lista.length ? "block" : "none";
  caja.innerHTML = lista.map((_, k) =>
    `<div class="sug-linea" onmousedown="elegirHijo(${i},${k})">${lista[k]}</div>`).join("");
}

function elegirHijo(i, k){
  const txt = (SUGHIJO[i] || [])[k];
  if(!txt) return;
  ponerHijo(i, "que", txt);
  SUGHIJO[i] = [];
  const caja = document.getElementById("sugh" + i);
  if(caja){ caja.style.display = "none"; caja.innerHTML = ""; }
  const inp = document.getElementById("hijoq" + i);
  if(inp) inp.value = txt;
}

function quitarHijo(i){
  cascHijos = cascHijos.filter((_, j) => j !== i);
  pinta();
}

function anadirHijo(){
  cascHijos = cascHijos.concat([hijoNuevo()]);
  pinta();
}

/* un trozo del formulario de la cascada, para cada hijo */
function filaHijo(h, i){
  const opc = (v, txt, actual) =>
    `<option value="${v}"${actual === v ? " selected" : ""}>${txt}</option>`;
  return `<div class="nueva-nota casc-fila">
      <div style="flex:1 1 190px; position:relative">
        <input type="text" id="hijoq${i}" maxlength="200" autocomplete="off"
               placeholder="Qué hay que hacer después"
               oninput="ponerHijo(${i},'que',this.value); sugerirHijo(${i}, this.value)"
               value="${h.que}" style="width:100%">
        <div id="sugh${i}" class="sug-caja" style="position:absolute; left:0; right:0"></div>
      </div>
      <select onchange="ponerHijo(${i},'p',this.value)">
        ${opc("tienda","Tienda",h.p)}${opc("coordinacion","Coordinación",h.p)}${opc("gerencia","Jefa",h.p)}${opc("asador","Asador",h.p)}
      </select>
      <select onchange="ponerHijo(${i},'turno',this.value)">
        ${opc("","Sin turno",h.turno)}${opc("manana","Mañana",h.turno)}${opc("tarde","Tarde",h.turno)}
      </select>
      <select onchange="ponerHijo(${i},'cuando',this.value)">
        ${opc("0","Ese día",h.cuando)}${opc("1","Al día siguiente",h.cuando)}
        ${opc("2","En 2 días",h.cuando)}${opc("7","En una semana",h.cuando)}
      </select>
      <button class="btn-borrar" type="button" onclick="quitarHijo(${i})">✕</button>
    </div>`;
}

/* ------------------------------------------------ sugerencias al escribir
   Lo que ya se ha escrito alguna vez se ofrece mientras se escribe.
   Se cambia SOLO el desplegable: la pantalla no se repinta, para no perder el cursor. */
let sugerencias = [], sugTiempo = null;

function pintarSugerencias(){
  const caja = document.getElementById("tarea-sug");
  if(!caja) return;
  if(!sugerencias.length){ caja.innerHTML = ""; caja.style.display = "none"; return; }
  caja.style.display = "block";
  caja.innerHTML = sugerencias.map((s, i) =>
    `<div class="sug-linea" onmousedown="elegirSugerencia(${i})">${s}</div>`).join("");
}

async function buscarSugerencias(txt){
  try{
    const r = await fetch("/api/sugerencias", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ q: txt })
    });
    const d = await r.json();
    sugerencias = d.sugerencias || [];
  }catch(e){ sugerencias = []; }
  pintarSugerencias();
}

function alEscribirTarea(v){
  textoTarea = v;
  clearTimeout(sugTiempo);
  if(!v || v.trim().length < 2){
    sugerencias = []; pintarSugerencias(); return;
  }
  sugTiempo = setTimeout(()=> buscarSugerencias(v), 220);
}

function elegirSugerencia(i){
  const txt = sugerencias[i];
  if(!txt) return;
  textoTarea = txt;
  sugerencias = [];
  const caja = document.getElementById("tarea-sug");
  if(caja){ caja.innerHTML = ""; caja.style.display = "none"; }
  const inp = document.getElementById("tarea-txt");
  if(inp){ inp.value = txt; inp.focus(); }
}

/* ---------------------------------------------------------- LLAMADAS
   Llamar a un proveedor es una tarea extra con más datos: a quién, a qué
   número y por qué. Y si tiene hora límite, se avisa. */
let proveedores = [];
let llamProv = "", llamCont = "", llamMotivo = "", llamTipo = "extra";
let llamResp = "";      /* la respuesta de la llamada (D-340) */
let llamHist = false;    /* ¿se está viendo el histórico de llamadas? (D-341) */
let llamHistMes = "";    /* el mes que se está mirando en el histórico ("" = últimos días) */
let respAbierta = "";    /* la llamada recién tachada, con su casilla abierta */
let llamFuera = false;   /* ¿a alguien que no está en la agenda? */
let llamNombre = "", llamTel = "";
let llamLetra = "";   /* la letra elegida, para no ver los 31 de golpe */
let llamPara = "";    /* para qué puesto es la llamada */
let calBloque = "";   /* qué bloque del calendario está abierto */

function telBonito(x){
  const d = String(x || "").replace(/[^0-9]/g, "");
  if(d.length !== 9) return d;
  return d.slice(0, 3) + " " + d.slice(3, 5) + " " + d.slice(5, 7) + " " + d.slice(7);
}

/* la primera letra del nombre, sin tildes y en mayúscula */
function letraDe(nombre){
  const n = String(nombre || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return (n.trim().charAt(0) || "#").toUpperCase();
}

/* las letras que de verdad tienen proveedores, en orden */
function letrasDisponibles(){
  const vistas = [];
  (proveedores || []).forEach(pv=>{
    const l = letraDe(pv.n);
    if(!vistas.includes(l)) vistas.push(l);
  });
  return vistas.sort();
}

/* todos los contactos (los de una letra, si se ha elegido letra) */
function contactosTodos(){
  const salida = [];
  if(!llamLetra) return salida;      /* primero la letra: sin ella, nada */
  (proveedores || []).forEach((pv, i)=>{
    if(letraDe(pv.n) !== llamLetra) return;
    (pv.cs || []).forEach((c, j)=>{
      salida.push({ i: i, j: j, prov: pv, c: c });
    });
  });
  return salida;
}

function elegirLetra(v){
  llamLetra = v;
  llamProv = ""; llamCont = "";
  pinta();
}

function quienSeLlama(){
  /* si la llamada es a alguien que no está en la agenda (D-340) */
  if(llamFuera){
    const n = String(llamNombre || "").trim();
    const tel = String(llamTel || "").replace(/[^0-9]/g, "");
    if(!n && !tel) return null;
    return { fuera: true, prov: { n: n || "Sin agenda" }, c: { p: "", t: tel } };
  }
  const pv = proveedores[llamProv];
  if(!pv) return null;
  const c = (pv.cs || [])[Number(llamCont) || 0];
  return c ? { prov: pv, c: c } : null;
}

function bloqueLlamada(){
  if(llamHist) return pintaHistoricoLlamadas();
  const letras = letrasDisponibles();
  const opcLetras = `<option value="">— elige la letra —</option>` +
    letras.map(l => `<option value="${l}"${l === llamLetra ? " selected" : ""}>${l}</option>`).join("");
  const lista = contactosTodos();
  const opciones = lista.map(x =>
    `<option value="${x.i}-${x.j}"${(String(x.i) === String(llamProv) && String(x.j) === String(llamCont)) ? " selected" : ""}>` +
    `${x.prov.n} · ${x.c.p} · ${telBonito(x.c.t)}</option>`).join("");
  /* el motivo va PRIMERO: es lo que hay que escribir (D-340) */
  saltarAlCampo("#ll-motivo");
  let html = `<h2 class="bloque">Llamar a un proveedor` +
    `<small>una llamada es una tarea más</small></h2>` +
    `<div class="lista">` +
    `<div class="nueva-nota">` +
    `<input type="text" id="ll-motivo" maxlength="200" placeholder="Para qué es la llamada…" ` +
    `oninput="llamMotivo=this.value" value="${llamMotivo}">` +
    `</div>`;

  /* a quién: de la agenda o de fuera */
  if(!(proveedores || []).length){ llamFuera = true; }
  if(llamFuera){
    html += `<div class="nueva-nota">` +
      `<input type="text" id="ll-nombre" maxlength="80" placeholder="A quién (no está en la agenda)" ` +
      `oninput="llamNombre=this.value" value="${llamNombre}">` +
      `<input type="tel" id="ll-tel" maxlength="15" placeholder="Teléfono" ` +
      `oninput="llamTel=this.value" value="${llamTel}">` +
      `</div>`;
    if((proveedores || []).length){
      html += `<div class="nueva-nota">` +
        `<button class="btn-add-2" type="button" onclick="llamFuera=false; pinta()">` +
        `⌂ Volver a la agenda</button></div>`;
    }
  } else {
    html += `<div class="nueva-nota">` +
      `<select id="ll-letra" onchange="elegirLetra(this.value)">${opcLetras}</select>` +
      (llamLetra
        ? `<select id="ll-prov" onchange="elegirContacto(this.value)" style="flex:1 1 100%">` +
          `<option value="">— elige el contacto —</option>${opciones}</select>`
        : `<span class="pista">Elige la letra y saldrán sus contactos</span>`) +
      `</div>` +
      `<div class="nueva-nota">` +
      `<button class="btn-add-2" type="button" onclick="llamFuera=true; pinta()">` +
      `＋ No está en la agenda</button></div>`;
  }

  /* AÑADIR UN CONTACTO NUEVO a la agenda, sin necesidad de llamar (D-385) */
  if(!llamNuevoAbierto){
    html += `<div class="nueva-nota">` +
      `<button class="btn-add-2" type="button" onclick="llamNuevoAbierto=true; pinta()">` +
      `＋ Añadir contacto nuevo a la agenda</button></div>`;
  } else {
    html += `<div class="nueva-nota">` +
      `<input type="text" id="ll-nuevo-nombre" maxlength="80" placeholder="Nombre (empresa)" ` +
      `oninput="llamNuevoNombre=this.value" value="${llamNuevoNombre}">` +
      `<input type="text" id="ll-nuevo-persona" maxlength="60" placeholder="Persona (si se sabe)" ` +
      `oninput="llamNuevoPersona=this.value" value="${llamNuevoPersona}">` +
      `</div><div class="nueva-nota">` +
      `<input type="tel" id="ll-nuevo-tel" maxlength="15" placeholder="Teléfono" ` +
      `oninput="llamNuevoTel=this.value" value="${llamNuevoTel}">` +
      `<button class="btn-add" type="button" onclick="guardarContactoNuevo()">Guardar</button>` +
      `<button class="btn-add-2" type="button" onclick="llamNuevoAbierto=false; pinta()">Cancelar</button>` +
      `</div>`;
    saltarAlCampo("#ll-nuevo-nombre");
  }

  /* la respuesta NO va aquí: sale al tachar la llamada (D-341) */
  html += `<div class="nueva-nota">` +
    `<select id="ll-tipo" onchange="llamTipo=this.value">` +
    `<option value="extra"${llamTipo === "extra" ? " selected" : ""}>Ordinaria</option>` +
    `<option value="urgente"${llamTipo === "urgente" ? " selected" : ""}>Urgente</option>` +
    `</select>` +
    `</div>` +
    `<div class="nueva-nota">` +
    `<span class="pista">la hace</span>` +
    `<select id="ll-para" onchange="llamPara=this.value">` +
    `<option value="tienda"${(llamPara || quien.puesto) === "tienda" ? " selected" : ""}>Tienda</option>` +
    `<option value="coordinacion"${(llamPara || quien.puesto) === "coordinacion" ? " selected" : ""}>Coordinación</option>` +
    `<option value="gerencia"${(llamPara || quien.puesto) === "gerencia" ? " selected" : ""}>Jefa</option>` +
    `<option value="asador"${(llamPara || quien.puesto) === "asador" ? " selected" : ""}>Asador</option>` +
    `</select>` +
    `<button class="btn-add" type="button" onclick="anadirLlamada()">Añadir la llamada</button>` +
    `</div></div>`;

  /* las llamadas de este día, y el histórico (D-341) */
  const mias = (encargos || []).filter(e => e.tipo === "llamada" &&
    (e.f === fechaSel || e.diario));
  const hechas = mias.filter(e => e.hecho);
  html += `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="llamHist=true; pinta()">` +
    `📁 Histórico${hechas.length ? " (" + hechas.length + ")" : ""}</button>` +
    `</div>`;
  if(mias.length){
    html += `<h2 class="bloque">Llamadas de este día` +
      `<small>${mias.length} ${mias.length === 1 ? "llamada" : "llamadas"}</small></h2>` +
      `<div class="lista">`;
    mias.forEach(e => { html += filaLlamada(e); });
    html += `</div>`;
  }
  return html;
}

/* una llamada: lo que es, el botón de llamar, y —al tacharla— su respuesta */
/* guardar un contacto nuevo en la agenda (D-385) */
async function guardarContactoNuevo(){
  const nombre = String(llamNuevoNombre || "").trim();
  if(!nombre){ ponerSync("error", "Escribe el nombre"); return; }
  ponerSync("trabajando", "Guardando el contacto…");
  try{
    const r = await fetch("/api/contacto", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ nombre: nombre, persona: llamNuevoPersona,
                             telefono: llamNuevoTel, quien: quien.id })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    proveedores = d.proveedores || proveedores;
    llamNuevoAbierto = false; llamNuevoNombre = ""; llamNuevoPersona = ""; llamNuevoTel = "";
    ponerSync("ok", "Contacto guardado en la agenda");
  }catch(e){
    ponerSync("error", "No se pudo guardar: " + e.message);
  }
  pinta();
}

function elegirContacto(v){
  const trozos = String(v).split("-");
  llamProv = trozos[0];
  llamCont = trozos[1];
}

/* añadir la llamada como tarea (con su nombre, su motivo y su teléfono) */
async function anadirLlamada(){
  const q = quienSeLlama();
  if(!q){ ponerSync("error", "Elige a quién llamar (o escribe a quién)"); return; }
  const motivo = String(valorDe("ll-motivo", llamMotivo) || "").trim();
  if(!motivo){ ponerSync("error", "Escribe para qué es la llamada"); return; }
  const urgente = (valorDe("ll-tipo", llamTipo) || "extra") === "urgente";
  const nombre = q.prov.n + (q.c.p ? " · " + q.c.p : "");
  await mandarEncargo({
    t: nombre,
    p: valorDe("ll-para", llamPara) || quien.puesto,
    f: fechaSel,
    tipo: "llamada",          /* SIEMPRE llamada */
    urgente: urgente,
    tel: q.c.t, motivo: motivo,
    /* si es alguien de fuera, se guarda en la agenda para la próxima (D-341) */
    contactoNuevo: q.fuera === true,
    nombreContacto: q.fuera ? q.prov.n : undefined,
    antesDe: (q.prov && q.prov.antes) || undefined,
    clave: "llamada:" + nombre + ":" + fechaSel
  });
  llamMotivo = "";
  ponerSync("ok", "Llamada añadida para el " + bonito(fechaSel));
  pinta();
}

function filaLlamada(e){
  const hecho = !!e.hecho;
  const resp = String(e.respuesta || "").trim();
  const abierta = String(respAbierta) === String(e.id);
  let html = `<div class="item"><div class="cab-item"><span class="txt">` +
    `<b>${e.tel ? "📞 " : ""}${escapaTexto(e.t)}</b>` +
    `<span class="n">${e.motivo ? escapaTexto(e.motivo) : ""}` +
    `${e.antesDe ? " · antes de las " + e.antesDe : ""}` +
    `${hecho ? " · hecha" : ""}${resp ? " · contestada" : ""}</span></span></div>`;
  html += `<div class="pasarlo">`;
  if(e.tel) html += `<a class="btn-llamar" href="tel:${e.tel}" ` +
    `onclick="marcarLlamada('${e.id}')">📞<small>Llamar</small></a>`;
  if(!hecho) html += `<button class="btn-add" type="button" ` +
    `onclick="encargoHecho('${e.id}')">Hecha</button>`;
  html += `</div>`;
  if(hecho && !resp || abierta){
    html += `<div class="extra-pasar"><span class="pista">Respuesta:</span>` +
      `<input type="text" maxlength="500" id="resp-${e.id}" placeholder="Lo que dijeron…" ` +
      `value="${(e.respuesta || "").replace(/"/g, "&quot;")}">` +
      `<button class="btn-add-2" type="button" ` +
      `onclick="guardarRespuesta('${e.id}')">Guardar</button></div>`;
  }
  if(hecho && resp){
    html += `<div class="extra-pasar"><span class="pista">Dijeron: ` +
      `${escapaTexto(resp)}</span></div>`;
  }
  return html + `</div>`;
}

/* el histórico: las llamadas hechas, la última arriba */
function pintaHistoricoLlamadas(){
  /* todas las llamadas hechas, la última arriba (D-342) */
  const todas = (encargos || []).filter(e => e.tipo === "llamada" && e.hecho)
    .map(e => Object.assign({}, e, { _dia: String(e.diaHecho || e.f || "") }))
    .sort((a, b) => (b._dia + (b.hHecho || "")).localeCompare(a._dia + (a.hHecho || "")));

  /* los últimos días (7) y, del resto, un botón por mes */
  const base = new Date(String(DIA) + "T12:00:00");
  const hace7 = new Date(base.getTime() - 6 * 86400000).toISOString().slice(0, 10);
  const recientes = todas.filter(e => e._dia >= hace7);
  const viejas = todas.filter(e => e._dia < hace7);
  const porMes = {};
  viejas.forEach(e => {
    const m = e._dia.slice(0, 7);
    if(!porMes[m]) porMes[m] = [];
    porMes[m].push(e);
  });
  const meses = Object.keys(porMes).sort().reverse();

  const fila = (e) => {
    const cuando = [e._dia, e.hHecho].filter(Boolean).join(" ");
    return `<div class="item"><div class="cab-item"><span class="txt">` +
      `<b>${escapaTexto(e.t)}</b>` +
      `<span class="n">${e.motivo ? escapaTexto(e.motivo) : ""}` +
      `${cuando ? " · " + escapaTexto(cuando) : ""}` +
      `${e.qRespuesta ? " · por " + nombreDe(e.qRespuesta) : ""}</span>` +
      `${e.respuesta ? `<span class="n"><i>“${escapaTexto(e.respuesta)}”</i></span>` : ""}` +
      `</span></div></div>`;
  };

  let html = `<h2 class="bloque">Histórico de llamadas` +
    `<small>${todas.length} ${todas.length === 1 ? "llamada" : "llamadas"}</small></h2>` +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="llamHist=false; llamHistMes=''; pinta()">` +
    `◀ Volver a llamadas</button></div>`;

  /* si se ha elegido un mes, solo ese mes */
  if(llamHistMes){
    const lista = porMes[llamHistMes] || [];
    html += `<div class="nueva-nota fila-tarea">` +
      `<button class="btn-add-2" type="button" onclick="llamHistMes=''; pinta()">` +
      `◀ Últimos días</button>` +
      `<span class="pista">${nombreMesCorto(llamHistMes)} · ${lista.length}</span></div>`;
    html += `<div class="lista">` + (lista.length ? lista.map(fila).join("") :
      `<div class="item"><span class="n">No hay llamadas ese mes.</span></div>`) + `</div>`;
    return html;
  }

  html += `<h2 class="bloque">Últimos días` +
    `<small>${recientes.length}</small></h2>`;
  html += `<div class="lista">` + (recientes.length ? recientes.map(fila).join("") :
    `<div class="item"><span class="n">Todavía no hay llamadas estos días.</span></div>`) + `</div>`;

  if(meses.length){
    html += `<h2 class="bloque">Meses anteriores</h2>` +
      `<div class="menu-grupo cal-menu">` +
      meses.map(m => `<button class="menu-btn llam-mes" type="button" ` +
        `onclick="llamHistMes='${m}'; pinta()">` +
        `<span class="menu-dibujo">📁</span><b>${nombreMesCorto(m)}</b>` +
        `<span class="menu-num">${porMes[m].length}</span></button>`).join("") +
      `</div>`;
  }
  return html;
}

/* «2026-12» -> «diciembre 26» */
function nombreMesCorto(m){
  const trozos = String(m || "").split("-");
  const anio = trozos[0] || "";
  const mes = Number(trozos[1] || 0);
  return (MESES[mes - 1] || m) + " " + anio.slice(2);
}

/* ¿ya se ha pasado la hora límite del proveedor? */
function pasadaLaHora(h){
  if(!h) return false;
  const ahora = horaAhora();
  return ahora > h;
}

/* la respuesta de la llamada: sale al llamar y se queda registrada */
function idDeEncargo(id){
  const caja = document.getElementById("resp-" + id);
  return caja ? caja.value : "";
}

async function marcarLlamada(id){
  try{
    await fetch("/api/encargo-respuesta", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, llamado: true, quien: quien.id })
    });
    const d = await fetch("/api/estado").then(x => x.json());
    encargos = d.encargos || encargos;
  }catch(e){ /* si falla, la llamada se hace igual */ }
  pinta();
}

async function guardarRespuesta(id){
  const txt = String(idDeEncargo(id) || "").trim();
  ponerSync("trabajando", "Guardando la respuesta…");
  try{
    const r = await fetch("/api/encargo-respuesta", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, respuesta: txt, quien: quien.id })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    encargos = d.encargos || encargos;
    ponerSync("ok", txt ? "Respuesta guardada" : "Respuesta borrada");
  }catch(e){
    ponerSync("error", "No se pudo guardar la respuesta");
  }
  pinta();
}

function horaAhora(){
  const d = new Date();
  return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0");
}

function valorDe(id, porDefecto){
  const el = document.getElementById(id);
  return el && el.value !== undefined ? el.value : porDefecto;
}

async function anadirTareaExtra(){
  const t = String(valorDe("tarea-txt", textoTarea) || "").trim();
  if(!t){ ponerSync("error", "Escribe qué hay que hacer"); return; }
  const puesto = valorDe("tarea-puesto", puestoTarea) || "tienda";
  const turno = valorDe("tarea-turno", turnoTarea);
  const tipo = valorDe("tarea-tipo", tipoTarea) || "extra";
  const fecha = fechaSel;
  textoTarea = "";
  formTarea = false;
  await mandarEncargo({ t: t, p: puesto, f: fecha, turno: turno || undefined,
                        tipo: tipo });
  /* la cascada, si se ha montado alguna */
  const hijos = (cascHijos || []).filter(h => (h.que || "").trim());
  if(hijos.length){
    try{
      await fetch("/api/cascada", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          quien: quien.id, tarea: t,
          hijos: hijos.map(h => ({
            que: h.que, p: h.p, turno: h.turno || null, cuando: Number(h.cuando) || 0
          }))
        })
      });
      cascadas[t.toLowerCase().trim()] = hijos;
    }catch(e){ /* si la cascada falla, la tarea ya está puesta */ }
  }
  cascHijos = [];
  /* se dice A DÓNDE ha ido: cada tarea solo se ve en la pantalla de su puesto,
     así que sin esto no hay forma de comprobar que se ha metido bien. */
  tipoTarea = "extra";
  modoTarea = "extra";
  const dondePuesto = NOMBRE_PUESTO[puesto] || puesto;
  const dondeTurno = turno === "tarde" ? " · tarde"
                   : turno === "manana" ? " · mañana" : "";
  ponerSync("ok", "Añadida a " + dondePuesto + dondeTurno + " · " + bonito(fecha));
  pinta();
}

async function borrarNota(id){
  ponerSync("trabajando", "Borrando la nota…");
  try{
    const r = await fetch("/api/nota-borrar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id })
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    notas = Array.isArray(d.notas) ? d.notas : notas;
    ponerSync("ok", "Nota borrada");
  }catch(e){
    ponerSync("error", "No se pudo borrar la nota");
  }
  pinta();
}

/* ---------------------------------------------------- gerencia */
function dosDig(n){ return String(n).padStart(2, "0"); }

function esHabil(f){
  const p = f.split("-").map(Number);
  const wd = new Date(p[0], p[1] - 1, p[2]).getDay();
  if(wd === 0 || wd === 6) return false;
  return !DATOS.gerencia.festivos.includes(f);
}

/* El último día hábil ANTES del día indicado. No vale restar uno:
   si el 16 cae en domingo, la transferencia es el viernes 14. */
function ultimoHabilAntesDe(dia, mes, anio){
  let f = anio + "-" + dosDig(mes) + "-" + dosDig(dia);
  f = sumarDias(f, -1);
  let vueltas = 0;
  while(!esHabil(f) && vueltas < 20){ f = sumarDias(f, -1); vueltas++; }
  return f;
}

function diasHasta(fecha){
  return Math.round((new Date(fecha) - new Date(DIA)) / 86400000);
}

/* Las cuatro ventanas del mes, y si están abiertas hoy. */
function ventanasMes(){
  const p = DIA.split("-").map(Number);
  const a = p[0], m = p[1], d = p[2];
  const ultimo = new Date(a, m, 0).getDate();
  const F = (x, y, z) => x + "-" + dosDig(y) + "-" + dosDig(z);
  const out = [];

  /* 1 · horas: 2 últimos días del mes y 3 primeros del siguiente */
  {
    let plazo, abierta;
    if(d <= 3){ plazo = F(a, m, 3); abierta = true; }
    else if(d >= ultimo - 1){
      const mm = (m === 12) ? 1 : m + 1, aa = (m === 12) ? a + 1 : a;
      plazo = F(aa, mm, 3); abierta = true;
    } else { plazo = F(a, m, 3); abierta = false; }
    out.push({ k: "horas", abierta: abierta, plazo: plazo, dias: diasHasta(plazo) });
  }
  /* 2 · asesoría fiscal: 10 primeros días */
  {
    const plazo = F(a, m, 10);
    out.push({ k: "asesoria", abierta: d <= 10, plazo: plazo, dias: diasHasta(plazo) });
  }
  /* 3 · hipoteca: último hábil antes del 17 */
  {
    const plazo = ultimoHabilAntesDe(17, m, a);
    out.push({ k: "hipoteca", abierta: DIA <= plazo, plazo: plazo, dias: diasHasta(plazo) });
  }
  /* 4 · extracto: del 20 al 30 */
  {
    const fin = (30 > ultimo) ? ultimo : 30;
    const plazo = F(a, m, fin);
    out.push({ k: "extracto", abierta: (d >= 20 && d <= fin), plazo: plazo,
               dias: diasHasta(plazo) });
  }
  return out;
}

const NOMBRE_VENTANA = {
  horas: "Relación de horas",
  asesoria: "Asesoría fiscal",
  hipoteca: "Hipoteca",
  extracto: "Extracto bancario",
};

/* El lunes siguiente a hoy (si hoy es lunes, el de la semana que viene). */
function proximoLunes(){
  const p = DIA.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1, p[2]);
  const w = (d.getDay() + 6) % 7;          // lunes = 0
  d.setDate(d.getDate() + (7 - w));
  return d.toLocaleDateString("en-CA");
}

/* Da de alta las ofertas y lanza la cascada:
   hoy gerencia prepara -> el lunes coordinación cambia los lineales
   y la oficina pega la cartelería grande. */
async function darAltaOfertas(){
  const desde = ofertasDesde || proximoLunes();
  const hasta = ofertasHasta || "";
  const sufijo = "ofertas:" + desde;
  const d = (f) => f ? `${f.slice(8)}/${f.slice(5, 7)}` : "?";
  const fechas = (desde && hasta) ? `del ${d(desde)} al ${d(hasta)}`
                                  : (desde ? `desde el ${d(desde)}` : "");
  /* el título lo pone ella; si no pone nada, se usa el de siempre */
  const titulo = (ofertasTitulo || "").trim() || "Ofertas nuevas";
  const conFechas = (base) => fechas ? `${base} · ${fechas}` : base;

  await mandarEncargo({
    t: conFechas(titulo),
    p: "gerencia",
    f: DIA,
    que: fechas,
    clave: sufijo + ":prep",
    partes: [conFechas("Dar de alta las ofertas y poner el hasta"),
             "Sacar las etiquetas",
             "Organizar los stoppers",
             "Marcar que está preparado"],
    cascada: [
      { t: conFechas(titulo + " · cambiar los lineales"),
        p: "coordinacion", f: desde, clave: sufijo + ":lineales",
        partes: ["Primero: quitar todas las vencidas",
                 "Después: pegar las nuevas en los lineales"] },
      { t: conFechas(titulo + " · cartelería grande"),
        p: "gerencia", f: desde, clave: sufijo + ":cartel" }
    ]
  });
  formOfertas = false;
  ofertasTitulo = "";
  ofertasHasta = "";
  pinta();
}

/* ---------------------------------------------------- los turnos */
function turnoBaseDe(puesto, numero, fecha){
  const T = DATOS.turnos;
  fecha = fechaBuena(fecha);
  /* 25 de diciembre y 1 de enero: la tienda cierra, no trabaja nadie */
  if(diaCerrado(fecha)) return { nombre: "Cerrado", clave: "", horas: 0, trabaja: false };
  const p = fecha.split("-").map(Number);
  const d = new Date(p[0], p[1] - 1, p[2]);
  const dia = (d.getDay() + 6) % 7;

  if(puesto === "tienda"){
    const semanas = Math.floor((new Date(fecha + "T12:00:00") -
                    new Date(T.tiendaAncla + "T12:00:00")) / (7 * 86400000));
    const semana = ((((semanas + (T.tiendaSemanaAncla - 1)) % 3) + 3) % 3) + 1;
    const t = (T.tiendaSemanas[semana] || {})[numero] || "A";
    const turno = T.tienda[t];
    const horas = turno.dias[dia] || 0;
    return { nombre: turno.nombre, clave: t, horas: horas, trabaja: horas > 0 };
  }

  const semanas = Math.floor((new Date(fecha + "T12:00:00") -
                  new Date(T.cicloAncla + "T12:00:00")) / (7 * 86400000));
  const semana = (((semanas % 4) + 4) % 4) + 1;

  if(puesto === "coordinacion"){
    const tabla = ((T.coord[semana] || {})[numero]) || {};
    const horas = tabla[dia] || 0;
    return { nombre: "Semana " + semana + " del ciclo", clave: "S" + semana,
             horas: horas, trabaja: horas > 0 };
  }
  const horas = (T.oficina[semana] || {})[dia] || 0;
  return { nombre: "Semana " + semana + " del ciclo", clave: "S" + semana,
           horas: horas, trabaja: horas > 0 };
}


function turnoDe(puesto, numero, fecha){
  fecha = fechaBuena(fecha);
  const c = celdaCuadro(puesto, numero, fecha);
  if (c){
    const base = turnoBaseDe(puesto, numero, fecha);
    const trabaja = c.estado === 'turno' || c.estado === 'festivo';
    return {
      nombre: c.estado === 'vac' ? 'Vacaciones' : (c.estado === 'festivo' ? 'Festivo' : (base.nombre || (trabaja ? 'Turno' : 'Libre'))),
      clave: base.clave || '',
      horas: Number(c.horas) || 0,
      trabaja: trabaja,
      estado: c.estado,
      tramos: Array.isArray(c.tramos) ? c.tramos : [],
      usaCuadro: true
    };
  }
  return turnoBaseDe(puesto, numero, fecha);
}

const GENTE = [
  { puesto: "tienda", numero: 1, nombre: "Tienda 1" },
  { puesto: "tienda", numero: 2, nombre: "Tienda 2" },
  { puesto: "tienda", numero: 3, nombre: "Tienda 3" },
  { puesto: "coordinacion", numero: 1, nombre: "Coordinadora 1" },
  { puesto: "coordinacion", numero: 2, nombre: "Coordinadora 2" },
  { puesto: "gerencia", numero: 1, nombre: "Jefa" },
];

function ausenciaDe(puesto, numero, fecha){
  return (DATOS.turnos.ausencias || []).find(a =>
    a.puesto === puesto && a.numero === numero &&
    fecha >= a.desde && fecha <= a.hasta) || null;
}

function vacacionDe(puesto, numero, fecha){
  const a = ausenciaDe(puesto, numero, fecha);
  if (a) return a;
  const c = celdaCuadro(puesto, numero, fecha);
  if (c && c.estado === 'vac') {
    return { puesto, numero, desde: fecha, hasta: fecha, cubre: '' };
  }
  return null;
}

/* engancha los clics de las tareas. Antes esto vivía solo dentro de
   pinta(), y la pantalla de la Jefa llamaba a un `enganchar()` que
   no existía: se cortaba y no se podía marcar nada. */
/* UN SOLO ESCUCHADOR, puesto una vez sobre el contenedor.
   Antes se enganchaba tarea por tarea y se perdía al repintar:
   la pantalla se quedaba muerta sin dar ningún error. */
/* De dónde viene una tarea de las de «pasadas a este día».
   Faltaba: el clic la llamaba y reventaba, así que NADA se marcaba. */
function origenDe(k){ return PAS[k] || null; }

function atenderClic(e){
  /* La casilla de una tarea madre marca o desmarca todas sus subtareas.
     La madre se marca sola cuando están todas. */
  const cajaPadre = e.target.closest ? e.target.closest(".caja") : null;
  if(cajaPadre){
    const itemPadre = cajaPadre.closest(".item.con-partes");
    if(itemPadre && cajaPadre.parentElement &&
       cajaPadre.parentElement.classList.contains("cab-item")){
      e.stopPropagation();
      const k = itemPadre.dataset.k;
      const tg = REG[k];
      if(tg && tg.partes && tg.partes.length){
        const todas = tg.partes.every((_, j) => hecha(k + "." + j));
        tg.partes.forEach((_, j) => tocar(k + "." + j, !todas));
      }
      return;
    }
  }
  /* LOS SUB-PASOS, PRIMERO.
     Antes se enganchaban dentro de pinta(), y esa función sale antes de
     llegar ahí cuando entras como Jefa: sus sub-pasos eran botones muertos.
     Aquí valen para todos los perfiles. */
  const pa = e.target.closest(".parte");
  if(pa){
    e.stopPropagation();
    const pk = pa.dataset.parte;
    const duo = pk.startsWith("arr") ? ARR[pk.split(".")[0]]
               : pk.startsWith("pas") ? PAS[pk.split(".")[0]] : null;
    if(duo){
      const k2 = duo.k + "." + pk.split(".")[1];
      tocarEn(duo.f, k2, !hechaEn(duo.f, k2));
      return;
    }
    tocar(pk, !hecha(pk));
    return;
  }

  /* borrar: también para todos. Estos botones se enganchaban en pinta(),
     y la pantalla de la Jefa no pasa por ahí. */
  const bd = e.target.closest("[data-borrar-enc]");
  if(bd){ e.stopPropagation(); encargoBorrar(bd.dataset.borrarEnc); return; }
  const bn2 = e.target.closest("[data-borrar]");
  if(bn2){ e.stopPropagation(); borrarNota(bn2.dataset.borrar); return; }

  /* abrir el menú de «¿para cuándo?», también para todos */
  const bp = e.target.closest(".btn-pasar");
  if(bp){
    e.stopPropagation();
    const kk = bp.dataset.pasar;
    PICK[kk] = !PICK[kk];
    pinta();
    return;
  }

  /* los botones de guardar: van aquí para que valgan en TODOS los puestos.
     Antes vivían en la pantalla de la Jefa, así que en tienda no hacían nada. */
  if(e.target.closest("#rec-guardar")){
    e.stopPropagation(); guardarRecuento(); return;
  }
  if(e.target.closest("#tah-guardar")){
    e.stopPropagation();
    guardarTahona(e.target.closest("#tah-guardar").dataset.cual || "entrada");
    return;
  }
  if(e.target.closest("#arr-add")){
    e.stopPropagation(); anadirArreglo(); return;
  }

  /* lo que no es la tarea (menús, campos, botones) no se toca aquí */
  if(e.target.closest(".menu-pasar") || e.target.closest(".pasarlo") ||
     e.target.closest("select") || e.target.closest("input") ||
     e.target.closest("button")) return;

  const cab = e.target.closest(".cab-item");
  if(!cab) return;
  const it = cab.closest(".item");
  if(!it) return;
  if(it.classList.contains("resumen-venta")) return;
  if(e.target.closest(".partes")) return;
  const k = it.dataset.k;
    /* las de «SIN HACER» se tachan EN SU DÍA, no en el que se está mirando.
       Y si la tarea tiene PARTES, la casilla abre la lista de partes (igual
       que en cualquier bloque): antes marcaba la clave de la tarea madre,
       que no cuenta para nada, y las partes seguían ocultas; parecía que
       las tareas con subtareas no se podían tickear. */
    if(String(k).indexOf("arr") === 0){
      const a = ARR[k];
      if(a){
        if((a.partes || []).length){
          tocarEn(a.f, "ab:" + a.k, !hechaEn(a.f, "ab:" + a.k));
        } else {
          tocarEn(a.f, a.k, !hechaEn(a.f, a.k));
        }
      }
      return;
    }
  if(!k) return;
  if(k.startsWith("enc")){
    const enc = ENC[k];
    if(enc) encargoHecho(enc.id);
    return;
  }
  const a = origenDe(k);
  if(a){
    if(a.partes.length) tocarEn(a.f, "ab:" + a.k, !hechaEn(a.f, "ab:" + a.k));
    else tocarEn(a.f, a.k, !hechaEn(a.f, a.k));
    return;
  }
  const tg = REG[k];
  /* el Recuento Asador: el toque abre su pantalla (D-302) */
  if(tg && tg.recuento){ tocar("ab:" + k, !hecha("ab:" + k)); llevarA("[data-rec]"); return; }
  if(tg && tg.partes && tg.partes.length) tocar("ab:" + k, !hecha("ab:" + k));
  else tocar(k, !hecha(k));
}

document.addEventListener('change', e=>{
  const s = e.target.closest('[data-estado]');
  if(s) cambiarEstado(s.dataset.estado, s.value);
});
document.addEventListener('click', e=>{
  const b = e.target.closest('[data-aviso]');
  if(b){ e.stopPropagation(); configurarAviso(b.dataset.aviso); }
});

function engancharItems(){
  const c = document.getElementById("cuerpo");
    c.querySelectorAll(".item").forEach(it=>{
      if(it.classList.contains("resumen-venta")) return;
      const k = it.dataset.k;
      it.querySelector(".cab-item").addEventListener("click", e=>{
        if(e.target.closest(".partes") || e.target.closest(".pasarlo") || e.target.closest("select") || e.target.closest("button")) return;
        if(k.startsWith("enc")){                        // un encargo: se marca y desaparece
          const enc = ENC[k];
          if(enc) encargoHecho(enc.id);
          return;
        }
        const a = origenDe(k);
        if(a){                                          // de otro día: se marca allí
          if(a.partes.length) tocarEn(a.f, "ab:" + a.k, !hechaEn(a.f, "ab:" + a.k));
          else tocarEn(a.f, a.k, !hechaEn(a.f, a.k));
          return;
        }
        const t = REG[k];
        if(t && t.partes && t.partes.length) tocar("ab:" + k, !hecha("ab:" + k));
        else tocar(k, !hecha(k));
      });
    });
}

function pintaTurnos(){
  const W = semanaDe(fechaSel);
  let cuantos = 0;
  let html = `<div class="ger-cab"><b>${DIAS.find(x=>x[0]===W)[1]} ${bonito(fechaSel)}</b>` +
    `<span>quién trabaja y en qué turno</span></div>` +
    (diaCerrado(fechaSel)
      ? `<div class="lista"><div class="aviso-item"><b>La tienda está cerrada.</b> ` +
        `El 25 de diciembre y el 1 de enero no trabaja nadie.</div></div>`
      : ``) +
    `<div class="lista">`;
  GENTE.forEach(g=>{
    const t = turnoDe(g.puesto, g.numero, fechaSel);
    const aus = vacacionDe(g.puesto, g.numero, fechaSel);
    const marca = aus ? `<span class="tag ausente">de vacaciones</span>`
      : (t.trabaja ? `<span class="tag">${t.horas} h</span>`
                   : `<span class="tag apagado">libre</span>`);
    const quien = aus ? (aus.cubre ? `lo cubre la ${aus.cubre}` : "de vacaciones")
      : (t.trabaja ? t.nombre : "no trabaja");
    if(t.trabaja && !aus) cuantos++;
    html += `<div class="turno-fila ${(!t.trabaja || aus) ? "libre" : ""}">
        <span class="t-nombre">${g.nombre}</span>
        <span class="t-turno">${quien}</span>${marca}</div>`;
  });
  html += `</div><p class="pista" style="margin-top:10px">
    ${cuantos} de ${GENTE.length} trabajan este día.</p>`;

  html += `<h2 class="bloque">Los siete días siguientes</h2><div class="lista">`;
  for(let i = 0; i < 7; i++){
    const f = sumarDias(fechaSel, i);
    const w = semanaDe(f);
    const quien = GENTE.filter(g => turnoDe(g.puesto, g.numero, f).trabaja &&
                                       !vacacionDe(g.puesto, g.numero, f))
      .map(g => g.nombre.replace("Coordinadora ", "Coord. ").replace("Tienda ", "T."))
      .join(" · ");
    html += `<div class="turno-fila ${f === DIA ? "es-hoy" : ""}">
        <span class="t-nombre">${DIAS.find(x=>x[0]===w)[1].slice(0,3)} ${f.slice(8)}</span>
        <span class="t-turno">${quien || "—"}</span></div>`;
  }
  html += `</div>`;

  document.getElementById("cuerpo").innerHTML = html;
  document.getElementById("sub").textContent = "Turnos · " + bonito(fechaSel);
  document.getElementById("ptxt").textContent = "—";
  document.getElementById("ppct").textContent = "";
  document.getElementById("pbar").style.width = "0%";
}

/* D-419 · NÓMINAS PARA LA ASESORÍA (Jefa → pestaña «Turno»): «Crear Excel» descarga
   resumen-mensual-horas.xlsx y «PDF del mes» descarga el PDF del mes elegido. Los ficheros
   (el Excel y los 12 PDF de docs/turnos/pdf-nominas/) van incrustados en base64 en la app,
   en los bloques <script id="nominas-xlsx-b64"> y <script id="nomina-pdf-<mes>-b64">.
   Solo el equipo (OP 1–3 y COORD 1–2): la Jefa (YO) no entra en las nóminas. */
const NOMINA_MESES = [["enero", "Enero 2026"], ["febrero", "Febrero 2026"], ["marzo", "Marzo 2026"],
                      ["abril", "Abril 2026"], ["mayo", "Mayo 2026"], ["junio", "Junio 2026"],
                      ["julio", "Julio 2026"], ["agosto", "Agosto 2026"],
                      ["septiembre", "Septiembre 2026"], ["octubre", "Octubre 2026"],
                      ["noviembre", "Noviembre 2026"], ["diciembre", "Diciembre 2026"]];
const NOMINA_TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

/* El mes que se propone para el PDF: el de la semana que se está viendo en la tabla
   (el que más días tiene de esa semana). Si no se puede leer, agosto de 2026. */
function nominaMesDeSemana(){
  try{
    const d = JSON.parse(localStorage.getItem("malato.turnos.diasA.v1") || "{}");
    const c = DATOS.turnos && DATOS.turnos.cuadrante;
    if(!c || !Array.isArray(c.semanas) || !c.semanas.length) return "agosto";
    let w = (Number.isInteger(d.semana) && d.semana >= 0 && d.semana < c.semanas.length) ? d.semana : -1;
    if(w < 0){
      /* el lunes también es de su semana: se compara en horas locales del
         mismo día (con T12:00:00 el lunes por la mañana no entraba y el PDF
         proponía enero en vez del mes de la semana; D-422) */
      const hoy = new Date(); hoy.setHours(0, 0, 0, 0);
      w = c.semanas.findIndex(s => {
        const ini = new Date(s.inicio + "T00:00:00");
        const fin = new Date(ini); fin.setDate(fin.getDate() + 6); fin.setHours(23, 59, 59, 999);
        return ini <= hoy && hoy <= fin;
      });
      if(w < 0) w = 0;
    }
    const ini = new Date(c.semanas[w].inicio + "T12:00:00");
    const cuenta = {};
    for(let i = 0; i < 7; i++){
      const f = new Date(ini.getFullYear(), ini.getMonth(), ini.getDate() + i);
      cuenta[f.getMonth()] = (cuenta[f.getMonth()] || 0) + 1;
    }
    let mejor = 0, max = -1;
    Object.keys(cuenta).forEach(k => { if(cuenta[k] > max){ max = cuenta[k]; mejor = Number(k); } });
    const mapa = {0: "enero", 1: "febrero", 2: "marzo", 3: "abril", 4: "mayo", 5: "junio",
                  6: "julio", 7: "agosto", 8: "septiembre", 9: "octubre", 10: "noviembre",
                  11: "diciembre"};
    return mapa[mejor] || "agosto";
  }catch(e){ return "agosto"; }
}

/* El base64 de un bloque <script> -> Blob (para descargar el Excel o el PDF del mes). */
function nominaBlob(id, tipo){
  const el = document.getElementById(id);
  if(!el) return null;
  const b64 = String(el.textContent || "").replace(/[^A-Za-z0-9+/=]/g, "");
  if(!b64) return null;
  let bin;
  try { bin = atob(b64); } catch(e){ return null; }
  const bytes = new Uint8Array(bin.length);
  for(let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  return new Blob([bytes], {type: tipo});
}

function nominaAviso(texto, esError){
  const a = document.getElementById("nomina-aviso");
  if(!a) return;
  a.textContent = texto || "";
  a.className = "tp-aviso" + (texto ? (esError ? " error" : " ok") : "");
}

/* «Crear Excel»: descarga el libro resumen-mensual-horas.xlsx (solo el equipo). */
function descargarExcelHoras(){
  const b = nominaBlob("nominas-xlsx-b64", NOMINA_TIPO_XLSX);
  if(!b){ nominaAviso("No se ha podido preparar el Excel. Avisa a quien mantiene la app.", true); return; }
  descargarArchivo(b, "resumen-mensual-horas.xlsx");
  nominaAviso("Excel descargado: resumen-mensual-horas.xlsx (" + Math.round(b.size / 1024) + " KB).", false);
}

/* «PDF del mes»: descarga el PDF del mes elegido, para enviarlo a la asesoría. */
function descargarPdfMes(){
  const sel = document.getElementById("nomina-mes");
  const slug = sel ? String(sel.value || "") : "";
  const etiqueta = (NOMINA_MESES.find(x => x[0] === slug) || [])[1];
  if(!etiqueta){ nominaAviso("Elige un mes en la lista.", true); return; }
  const b = nominaBlob("nomina-pdf-" + slug + "-b64", "application/pdf");
  if(!b){ nominaAviso("No hay PDF para " + etiqueta + ". Prueba con otro mes.", true); return; }
  const nombre = "resumen-nominas-" + slug + "-2026.pdf";
  descargarArchivo(b, nombre);
  nominaAviso("PDF de " + etiqueta + " descargado: " + nombre + " (" + Math.round(b.size / 1024) + " KB).", false);
}

/* D-418 · LA PESTAÑA «TURNO» DE LA JEFA: la tabla semanal (Propuesta A), editable.
   La información antigua (quién trabaja hoy y los siete días siguientes) se retira:
   la sustituye la tabla con el cuadrante 2026-2027, el turno de cada semana, M / T / DyF,
   el editor de casillas (entrada/salida con atajos, turno, libre/vacaciones/festivo,
   segundo tramo y nota) y el modo de varias semanas. Va incrustada en la propia app
   (iframe srcdoc): el borrador se guarda en el servidor y la Jefa lo publica desde la
   propia tabla. No se toca pintaTurnos de tienda/coordinación.
   D-419: encima de la tabla van los botones de nóminas («Crear Excel» y «PDF del mes»). */
function pintaTurnoJefa(){
  const c = document.getElementById("cuerpo");
  const sub = document.getElementById("sub");
  if(!c) return;
  /* si la tabla ya está abierta, no se recarga: conserva semana, scroll y edición */
  if(c.querySelector("#turnosAEmbed")){
    if(sub) sub.textContent = "Turnos · tabla de la semana (M / T / DyF)";
    return;
  }
  if(!TURNOS_A_HTML){
    c.innerHTML = `<div class="lista"><div class="aviso-item">No se ha podido abrir la tabla de turnos.</div></div>`;
    if(sub) sub.textContent = "Turnos";
    return;
  }
  const mesIni = nominaMesDeSemana();
  const opciones = NOMINA_MESES.map(x => `<option value="${x[0]}"${x[0] === mesIni ? " selected" : ""}>${x[1]}</option>`).join("");
  c.innerHTML = `<div class="turno-papeles" id="turno-papeles">
      <div class="tp-titulo"><b>Nóminas para la asesoría</b><span>Solo el equipo (OP 1–3 y COORD 1–2) · sin la Jefa</span></div>
      <div class="tp-botones">
        <button type="button" class="tp-btn" id="btn-nomina-excel" onclick="descargarExcelHoras()">Crear Excel</button>
        <label class="tp-mes" for="nomina-mes">Mes del PDF</label>
        <select id="nomina-mes" class="tp-sel" aria-label="Mes del PDF para la asesoría">${opciones}</select>
        <button type="button" class="tp-btn tp-pdf" id="btn-nomina-pdf" onclick="descargarPdfMes()">PDF del mes</button>
      </div>
      <span class="tp-aviso" id="nomina-aviso" role="status" aria-live="polite">El PDF del mes se descarga para enviarlo a la asesoría.</span>
    </div><div class="turno-marco"><iframe id="turnosAEmbed" title="Turnos de la semana · M / T / DyF" src="about:blank"></iframe></div>`;
  try { document.getElementById("turnosAEmbed").srcdoc = TURNOS_A_HTML; } catch (e) {}
  /* D-419: si cambia la semana en la tabla, se propone el mes de esa semana en el PDF */
  try {
    const fr = document.getElementById("turnosAEmbed");
    fr.addEventListener("load", () => {
      try {
        const doc = fr.contentDocument;
        if(!doc) return;
        let ultimo = nominaMesDeSemana();
        const sigue = () => {
          const m = nominaMesDeSemana();
          if(m === ultimo) return;
          ultimo = m;
          const sel = document.getElementById("nomina-mes");
          if(sel) sel.value = m;
          nominaAviso("Mes propuesto por la semana que estás viendo: " +
                      ((NOMINA_MESES.find(x => x[0] === m) || [])[1] || m) + ".", false);
        };
        doc.addEventListener("change", sigue, true);
        doc.addEventListener("click", sigue, true);
      } catch (e) {}
    });
  } catch (e) {}
  if(sub) sub.textContent = "Turnos · tabla de la semana (M / T / DyF)";
  const pt = document.getElementById("ptxt"); if(pt) pt.textContent = "—";
  const pp = document.getElementById("ppct"); if(pp) pp.textContent = "";
  const pb = document.getElementById("pbar"); if(pb) pb.style.width = "0%";
}

/* El aviso: solo lo ve quien tiene tareas extra hoy. */
/* «para el 3/12» o, si es para arreglar, «desde el 28/11 · hace 3 días» (D-344) */
function etiquetaCuando(e){
  if(e.tipo !== "arreglar") return "para el " + bonito(e.f);
  const d = -diasHasta(e.f);
  return "desde el " + bonito(e.f) +
    (d > 0 ? " · hace " + d + (d === 1 ? " día" : " días") : " · hoy");
}

function avisoExtras(sinTerminadas){
  /* las hechas de hoy NO se esconden: se quedan tachadas, para poder ver qué se hizo.
     Y lo PENDIENTE se ve siempre, aunque sea de días anteriores: una llamada de
     ayer no puede desaparecer por el simple hecho de cambiar el día (D-387). */
  const mias = (encargos || []).filter(e =>
    (e.diario || e.f === DIA || !e.hecho) && (e.p === "todos" || e.p === puestoQueSeHace()));   /* si haces de otro puesto, sus extras (D-416) */
  if(!mias.length) return "";
  /* las urgentes y lo de «arreglar» van las primeras (D-349); el resto, por antigüedad */
  const esUrgente = (e) => e.tipo === "urgente" || e.tipo === "arreglar" || e.urgente === true;
  const pendientesLista = mias.filter(e => !e.hecho)
    .sort((a, b) => {
      const ua = esUrgente(a) ? 0 : 1, ub = esUrgente(b) ? 0 : 1;
      if(ua !== ub) return ua - ub;
      return String(a.f || "").localeCompare(String(b.f || ""));
    });
  const hechasLista = mias.filter(e => e.hecho);
  let html = "";
  if(!pendientesLista.length && !hechasLista.length) return "";
  if(pendientesLista.length){
    html += `<div class="aviso-extra"><b>Tienes ${pendientesLista.length} ` +
      `${pendientesLista.length === 1 ? "tarea extra" : "tareas extra"} hoy</b>`;
  }
  /* cada una se marca tocandola, y se puede pasar a otro dia */
  pendientesLista.forEach(e=>{
    const urgente = e.tipo === "urgente";
    const arreglo = e.tipo === "arreglar";
    const vaPrimero = urgente || arreglo || e.urgente === true;
    const etiqueta = urgente ? `<span class="tag urgente">URGENTE</span>`
                   : arreglo ? `<span class="tag arreglar">PARA ARREGLAR</span>` : "";
    const quienLaPuso = nombreDe(e.q);
    const hecho = e.hecho;
    TXTENC[e.id] = e.t;
    REG["e_" + e.id] = e;
    html += `<div class="extra-linea ${vaPrimero?"es-urgente":""}${hecho?" hecha":""}" ` +
      `onclick="encargoHecho('${e.id}', ${hecho ? "true" : "false"})">` +
      `<span class="caja"></span><span class="extra-txt">` +
      (e.tipo === "llamada" ? "📞 " : "") + `${e.t}</span>${etiqueta}</div>` +
      /* «modificar» es cosa de la Jefa: en tienda y coordinación no sale (D-405) */
      (quien.puesto === "gerencia"
        ? `<div class="casc-linea"><button class="btn-add-2" type="button" ` +
          `onclick="abrirEdicion('${e.id}')">✎ modificar</button></div>`
        : "") +
      lineaCascada("e_" + e.id, e.t) +
      (e.tipo === "llamada" && e.tel
        ? `<div class="extra-pasar"><a class="btn-llamar" href="tel:${e.tel}" ` +
          `onclick="marcarLlamada('${e.id}')">📞<small>Llamar</small></a>` +
          `<span class="pista">${telBonito(e.tel)}${e.motivo ? " · " + e.motivo : ""}</span>` +
          (e.antesDe ? `<span class="pista ${pasadaLaHora(e.antesDe) ? "tarde" : ""}">` +
            `${pasadaLaHora(e.antesDe) ? "⚠ se pasó la hora · " : "⏰ "}antes de las ` +
            `${e.antesDe}</span>` : "") + `</div>` +
          (true
            ? `<div class="extra-pasar"><span class="pista">Respuesta:</span>` +
              `<input type="text" maxlength="500" id="resp-${e.id}" ` +
              `placeholder="Lo que dijeron…" value="${(e.respuesta || "").replace(/"/g, "&quot;")}">` +
              `<button class="btn-add-2" type="button" ` +
              `onclick="guardarRespuesta('${e.id}')">Guardar</button></div>`
              + (e.llamadoEn ? `<span class="pista" style="margin-left:27px">llamada hecha${
                  e.hRespuesta ? " · " + e.hRespuesta : ""}</span>` : "")
            : "")
        : "") +
      `<div class="extra-pasar">` +
      `<span class="pista">${etiquetaCuando(e)} · la puso ${quienLaPuso}` +
      `${e.turno === "tarde" ? " · por la tarde" : e.turno === "manana" ? " · por la mañana" : ""}</span>` +
      (hecho ? `<span class="pista">toca para destacharla</span>`
        : (encMoverAbierto === String(e.id)
          ? `<span class="pista">pasar al…</span>` +
            `<input type="date" class="inp-enc" data-enc="${e.id}" min="${DIA}" ` +
            `onchange="if(this.value){ moverEncargo(this.dataset.enc, this.value); encMoverAbierto=''; }">` +
            `<button class="btn-add-2" type="button" ` +
            `onclick="encMoverAbierto=''; pinta()">✕</button>`
          : `<button class="btn-add-2 mover-dia" type="button" ` +
            `onclick="encMoverAbierto='${e.id}'; pinta()">📅 pasar a otro día</button>`)) +
      `</div>`;
  });
  if(pendientesLista.length) html += `</div>`;

  /* las terminadas, en su propio bloque cerrado: la pantalla se va limpiando */
  if(hechasLista.length && !sinTerminadas){
    const claveH = "extras-hechas";
    const abierto = PLEGADOS[claveH] === false;
    html += `<h2 class="bloque plega hecho" onclick="plegar('${claveH}')">` +
      `<span class="flecha">${abierto ? "▾" : "▸"}</span>` +
      `<span class="bloque-tit">Terminadas</span>` +
      `<small class="bloque-ok">${hechasLista.length} ✓</small></h2>`;
    if(abierto){
      html += `<div class="lista">`;
      hechasLista.forEach(e=>{
        html += `<div class="item"><div class="cab-item">` +
          `<span class="caja hecha"></span><span class="txt"><b>${e.t}</b>` +
          `<span class="extra-de">hecha${e.hHecho ? " · " + e.hHecho : ""}` +
          `${e.turno === "tarde" ? " · por la tarde" : e.turno === "manana" ? " · por la mañana" : ""}` +
          `</span></span></div>` +
          `<div class="casc-linea"><button class="btn-add-2" type="button" ` +
          `onclick="encargoHecho('${e.id}', true)">destachar</button></div></div>`;
      });
      html += `</div>`;
    }
  }
  return html;
}

/* tickear una ventana del mes (D-359) */
async function marcarVentana(clave, hasta){
  ponerSync("trabajando", "Apuntando la ventana…");
  try{
    const r = await fetch("/api/ventana", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clave: clave, hasta: hasta || "", quien: quien.id })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    ventanas = d.ventanas || {};
    ponerSync("ok", "Ventana apuntada");
  }catch(e){
    ponerSync("error", "No se pudo apuntar: " + e.message);
  }
  pinta();
}

async function deshacerVentana(clave){
  ponerSync("trabajando", "Deshaciendo…");
  try{
    const r = await fetch("/api/ventana", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ clave: clave, deshacer: true, quien: quien.id })
    });
    const d = await r.json();
    if(!r.ok) throw new Error(d.error || ("HTTP " + r.status));
    ventanas = d.ventanas || {};
    ponerSync("ok", "Deshecho");
  }catch(e){
    ponerSync("error", "No se pudo deshacer: " + e.message);
  }
  pinta();
}


/* ================================================================ ASADOR */
function pintaAsadorInicio(){
  const c = document.getElementById("cuerpo");
  const s = document.getElementById("sub");
  if(s) s.textContent = "Inicio de jornada · " + bonito(fechaSel);
  if(!esDiaAsador(fechaSel)){
    c.innerHTML = avisoDiaAsadorNoActivo();
    return;
  }
  const lista = diaAsadorLista(fechaSel);
  const D = (DATOS.asador.inicio || {})[lista] || {};
  c.innerHTML = bloque(D.titulo || ("Tareas ordinarias de " + lista), D.tareas || [],
    lista === "sabado" ? "is" : "id", "", true);
}
function pintaAsadorEnAsador(){
  const c = document.getElementById("cuerpo");
  const s = document.getElementById("sub");
  if(s) s.textContent = "En el Asador · " + bonito(fechaSel);
  if(!esDiaAsador(fechaSel)){
    c.innerHTML = avisoDiaAsadorNoActivo();
    return;
  }
  let html = "";
  (DATOS.asador.enAsador || []).forEach((b, i)=>{
    html += bloque(b.titulo || ("Bloque " + (i + 1)), b.tareas || [], "e" + i + "_", "", i === 0);
  });
  c.innerHTML = html;
}
function filaResumenVentas(k, t){
  const m = marcas[clave(k)];
  const hecho = !!m;
  const res = (m && m.resumen && typeof m.resumen === "object") ? m.resumen : {};
  const noOk = Object.keys(res).filter(n => res[n] && res[n].estado === "no").length;
  const sub = hecho
    ? ("Resumen confirmado" + (noOk ? " · " + noOk + " en No OK" : ""))
    : "Revisar los entregados de Cocina y confirmar";
  const quienMarco = (m && m.q) ? `<span class="quien-marco">${nombreDe(m.q)} · ${m.h || ""}</span>` : "";
  return `<div class="item resumen-venta${hecho ? " hecha" : ""}" data-k="${k}">` +
    `<div class="cab-item" onclick="abrirResumenVentas('${k}')">` +
      `<span class="caja"></span>` +
      `<span class="txt"><b>${escapaTexto(t.t)}</b><span class="n">${sub}</span>${quienMarco}</span>` +
      `<button class="btn-add-2" type="button">Ver resumen</button>` +
    `</div></div>`;
}
function borradorResumen(k){
  const c = clave(k);
  if(!resumenVentasBorrador[c]){
    const m = marcas[c];
    const r = (m && m.resumen && typeof m.resumen === "object") ? m.resumen : {};
    resumenVentasBorrador[c] = JSON.parse(JSON.stringify(r));
  }
  return resumenVentasBorrador[c];
}
function productosResumenVentas(){
  return (resumenVentasDatos && Array.isArray(resumenVentasDatos.productos))
    ? resumenVentasDatos.productos : [];
}
function resumenAsadorFaltan(k){
  const prods = productosResumenVentas();
  const b = borradorResumen(k);
  return prods.filter(p=>{
    const x = b[p.nombre];
    return !x || !x.estado || (x.estado === "no" &&
      String(x.contado == null ? "" : x.contado).trim() === "");
  }).length;
}
function actualizarBotonResumenAsador(){
  const b = document.getElementById("res-confirmar");
  if(!b) return;
  const n = resumenAsadorFaltan(resumenVentasK);
  b.disabled = n > 0;
  const f = document.getElementById("res-falta");
  if(f) f.textContent = n
    ? `Faltan ${n} ${n === 1 ? "producto" : "productos"} por marcar o con el número contabilizado sin poner.`
    : "";
}
function resumenAsadorEstado(i, estado){
  const p = productosResumenVentas()[i];
  if(!p) return;
  const b = borradorResumen(resumenVentasK);
  const x = b[p.nombre] || { estado: "", contado: "" };
  x.estado = estado;
  if(estado === "ok") x.contado = "";
  b[p.nombre] = x;
  pinta();
}
function resumenAsadorContado(i, valor){
  const p = productosResumenVentas()[i];
  if(!p) return;
  const b = borradorResumen(resumenVentasK);
  const x = b[p.nombre] || { estado: "no", contado: "" };
  x.estado = "no"; x.contado = valor;
  b[p.nombre] = x;
  actualizarBotonResumenAsador();
}
function tocarResumenVentas(k, resumen){
  const c = clave(k);
  marcas[c] = { q: quien.id, h: new Date().toLocaleTimeString("es-ES",
    { hour: "2-digit", minute: "2-digit" }), resumen: resumen };
  delete estados[c];
  pendientes[c] = { resumen: resumen };
  pinta();
  programarEnvio();
  apuntarEnRegistro(k, true, (REG[k] && REG[k].t) || NOMBRES_K[k] || "Hacer resumen total de ventas");
}
function quitarResumenVentas(k){
  const c = clave(k);
  delete marcas[c];
  delete estados[c];
  pendientes[c] = false;
  pinta();
  programarEnvio();
  apuntarEnRegistro(k, false, (REG[k] && REG[k].t) || NOMBRES_K[k] || "Hacer resumen total de ventas");
}
function confirmarResumenAsador(){
  const k = resumenVentasK;
  if(!k || !resumenVentasDatos) return;
  if(resumenAsadorFaltan(k) > 0){
    ponerSync("error", "Marca OK o No OK en todos los productos");
    return;
  }
  const b = borradorResumen(k);
  const limpio = {};
  productosResumenVentas().forEach(p=>{
    const x = b[p.nombre];
    if(x && x.estado === "ok") limpio[p.nombre] = { estado: "ok" };
    else if(x && x.estado === "no"){
      limpio[p.nombre] = { estado: "no",
        contado: String(x.contado == null ? "" : x.contado) };
    }
  });
  tocarResumenVentas(k, limpio);
}
function abrirResumenVentas(k){
  resumenVentasK = k;
  resumenVentasDatos = null;
  resumenVentasError = "";
  resumenVentasCargando = false;
  tab = "resumen-ventas";
  borradorResumen(k);
  pintaTabs();
  pinta();
  cargarCocinaResumen(k);
}
async function cargarCocinaResumen(k){
  resumenVentasCargando = true;
  resumenVentasError = "";
  resumenVentasDatos = null;
  pinta();
  try{
    const r = await fetch("/api/asador/cocina?fecha=" + encodeURIComponent(fechaSel),
      { cache: "no-store" });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error(d.error || ("HTTP " + r.status));
    resumenVentasDatos = { fecha: fechaSel,
      productos: Array.isArray(d.productos) ? d.productos : [] };
  }catch(e){
    resumenVentasError = e.message || "No se pudo leer Cocina";
  }
  resumenVentasCargando = false;
  if(resumenVentasK === k) pinta();
}
function pintaResumenVentas(){
  const c = document.getElementById("cuerpo");
  const s = document.getElementById("sub");
  if(s) s.textContent = "Resumen total de ventas · " + bonito(fechaSel);
  const k = resumenVentasK;
  if(!k){
    c.innerHTML = `<div class="lista"><div class="aviso-item">` +
      `Abre la tarea «Hacer resumen total de ventas».</div></div>`;
    return;
  }
  const hecho = hecha(k);
  let html = `<h2 class="bloque">Resumen total de ventas<small>${bonito(fechaSel)}</small></h2>` +
    `<p class="res-ayuda">Productos entregados en Cocina. Marca <b>OK</b> o <b>No OK</b> en cada producto; ` +
    `si es No OK, pon el número contabilizado.</p>`;
  if(resumenVentasCargando){
    html += `<div class="lista"><div class="aviso-item">Leyendo los entregados de Cocina…</div></div>`;
  } else if(resumenVentasError){
    html += `<div class="lista"><div class="aviso-item">No se pudieron leer los entregados de Cocina: ` +
      `${escapaTexto(resumenVentasError)}. ` +
      `<button class="btn-add-2" type="button" onclick="cargarCocinaResumen('${k}')">Reintentar</button></div></div>`;
  } else if(resumenVentasDatos){
    const prods = productosResumenVentas();
    const b = borradorResumen(k);
    const faltan = resumenAsadorFaltan(k);
    const filas = prods.map((p, i)=>{
      const n = Number(p.entregados) || 0;
      const x = b[p.nombre] || {};
      const est = x.estado || "";
      let control = "";
      if(hecho){
        if(est === "ok") control = `<span class="res-estado ok">✓ OK</span>`;
        else if(est === "no") control = `<span class="res-estado no">No OK · contabilizado: ` +
          `${escapaTexto(x.contado || "")}</span>`;
        else control = `<span class="res-estado">Sin marcar</span>`;
      }else{
        const botones = `<span class="res-okno">` +
          `<button class="res-btn ok${est === "ok" ? " on" : ""}" type="button" ` +
            `onclick="resumenAsadorEstado(${i},'ok')">OK</button>` +
          `<button class="res-btn no${est === "no" ? " on" : ""}" type="button" ` +
            `onclick="resumenAsadorEstado(${i},'no')">No OK</button></span>`;
        const cont = est === "no"
          ? `<input class="res-num" type="number" min="0" inputmode="numeric" ` +
            `placeholder="Nº contabilizado" value="${escapaTexto(x.contado || "")}" ` +
            `oninput="resumenAsadorContado(${i},this.value)">`
          : "";
        control = botones + cont;
      }
      return `<div class="res-item"><div class="res-cab"><span class="res-prod">` +
        `${escapaTexto(p.nombre)}</span><b class="res-num-ent">${n}</b></div>` +
        `<div class="res-control">${control}</div></div>`;
    }).join("");
    html += `<div class="lista"><div class="res-head"><span>Producto</span><span>Entregados</span></div>` +
      filas + `</div>` +
      `<p class="pista">Entregados que aparecen en Cocina para ese día.</p>`;
    if(hecho){
      const noOk = Object.keys(b).filter(n=>b[n] && b[n].estado === "no").length;
      html += `<div class="confirmado">✓ Resumen total de ventas confirmado` +
        (noOk ? `<small>${noOk} ${noOk === 1 ? "producto" : "productos"} en No OK, ` +
          `con su número contabilizado.</small>` : ``) +
        `<small>La tarea «Hacer resumen total de ventas» queda hecha para este día.</small></div>` +
        `<button class="btn-add-2" type="button" onclick="quitarResumenVentas('${k}')">` +
        `↩ Deshacer confirmación</button>`;
    }else{
      html += `<button id="res-confirmar" class="btn-add" type="button" ` +
        `style="width:100%;margin-top:10px" onclick="confirmarResumenAsador()"` +
        `${faltan ? " disabled" : ""}>Confirmar resumen total de ventas</button>` +
        `<p class="res-nota-falta" id="res-falta">` +
        (faltan ? `Faltan ${faltan} ${faltan === 1 ? "producto" : "productos"} por marcar o con el número contabilizado sin poner.` : ``) +
        `</p>`;
    }
  }
  c.innerHTML = html;
}
function volverAEnElAsador(){
  tab = "asador";
  resumenVentasK = "";
  try{
    const b = (DATOS.asador.enAsador || [])[2];
    if(b) PLEGADOS[claveBloque("e2_", b.titulo)] = false;
  }catch(e){}
  pintaTabs(); pinta(); guardaVista();
}


/* ------------------------------------------------ Trabajadoras (Jefa) */
async function recargarTrabajadores(){
  try{
    const r = await fetch("api/trabajadores", { cache: "no-store" });
    const d = await r.json().catch(() => ({}));
    if(d && d.ok && d.trabajadores){
      INICIALES = d.trabajadores;
      if(typeof actualizarGenteNotas === "function") actualizarGenteNotas();
      if(typeof pintarLogin === "function") pintarLogin();
    }
  }catch(e){}
}
function nuevaTrabajadora(puesto){
  trabEditando = ""; trabNuevoPuesto = puesto || "tienda";
  trabFormIni = ""; trabAviso = ""; pinta();
}
function editarTrabajador(id){
  const p = (INICIALES || {})[id];
  if(!p) return;
  trabEditando = id; trabNuevoPuesto = "";
  trabFormIni = p.ini || ""; trabAviso = ""; pinta();
}
function cancelarTrabajador(){
  trabEditando = ""; trabNuevoPuesto = ""; trabFormIni = ""; trabAviso = ""; pinta();
}
async function guardarTrabajador(editar){
  const ini = String(valorDe("trab-ini", "") || "").trim();
  const clave = String(valorDe("trab-clave", "") || "");
  const puesto = String(valorDe("trab-puesto", "") || "").trim();
  trabAviso = ""; trabFormIni = ini;
  if(!ini){ trabAviso = "Escribe el nombre o las iniciales."; pinta(); return; }
  if(!editar && !clave){ trabAviso = "Pon una contraseña."; pinta(); return; }
  try{
    const r = await fetch("api/trabajadores", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: editar || "", ini: ini, clave: clave, puesto: puesto })
    });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error(d.error || ("HTTP " + r.status));
    trabEditando = ""; trabNuevoPuesto = ""; trabFormIni = "";
    trabAviso = (d.trabajador && d.trabajador.puesto === "asador")
      ? "Guardado. Ya puede entrar como Asador."
      : "Guardado. La trabajadora ya puede entrar con su contraseña.";
    await recargarTrabajadores();
    pinta();
  }catch(e){
    trabAviso = "No se pudo guardar: " + (e.message || "");
    pinta();
  }
}
async function borrarTrabajador(id){
  const p = (INICIALES || {})[id] || {};
  if(!p.puesto || p.puesto === "gerencia") return;
  const nombre = p.ini || id;
  if(!confirm("¿Dar de baja a " + nombre + "? Ya no podrá entrar; lo que haya apuntado se conserva.")) return;
  try{
    const r = await fetch("api/trabajadores/" + encodeURIComponent(id), { method: "DELETE" });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error(d.error || ("HTTP " + r.status));
    if(trabEditando === id) trabEditando = "";
    trabNuevoPuesto = ""; trabFormIni = "";
    trabAviso = "Baja hecha. La trabajadora ya no puede entrar.";
    await recargarTrabajadores();
    pinta();
  }catch(e){
    trabAviso = "No se pudo dar de baja: " + (e.message || "");
    pinta();
  }
}
function etiquetaPuesto(p){
  const x = p || {};
  if(x.puesto === "tienda") return "Tienda " + (Number(x.numero) || 0);
  if(x.puesto === "coordinacion") return "Coordinación " + (Number(x.numero) || 0);
  if(x.puesto === "gerencia") return "Jefa";
  if(x.puesto === "asador") return "Asador " + (Number(x.numero) || 0);
  return String(x.puesto || "Trabajadora");
}
function horasTxt(n){
  const x = Number(n);
  if(!isFinite(x)) return "—";
  return x.toFixed(2).replace(".", ",");
}
function balanceTrabHtml(dif){
  const d = Math.round(Number(dif) * 100) / 100;
  if(Math.abs(d) < 0.005) return '<span class="tc-chip tc-ok">✓ Cuadrado</span>';
  if(d < 0) return '<span class="tc-chip tc-falta">Faltan ' + horasTxt(Math.abs(d)) + ' h</span>';
  return '<span class="tc-chip tc-sobra">Sobran ' + horasTxt(Math.abs(d)) + ' h</span>';
}
/* La ficha de cada trabajadora enseña sus horas de contrato y el balance anual,
   con la misma base y las mismas ediciones que la pestaña «Turno». */
const TRAB_CONTRATO_PERSONA = { op1: "OP 1", op2: "OP 2", op3: "OP 3",
  co1: "COORD 1", co2: "COORD 2", ge1: "YO" };
/* Mismos valores por defecto que Turno (CONTRATO_DEF en propuesta-dias-A.html).
   Si cambian allí, hay que cambiarlos aquí también. */
const TRAB_CONTRATO_DEF = {
  2026: { "OP 1": 938.5, "OP 2": 938.5, "OP 3": 938.5, "COORD 1": 1396.8, "COORD 2": 938.5, "YO": 2060 },
  2027: {}
};
/* Igual que Turno: por defecto; luego lo guardado en este navegador; y por
   encima lo que venga del servidor (si un año viene vacío, se queda vacío). */
function contratosEfectivosTurno(d){
  const out = JSON.parse(JSON.stringify(TRAB_CONTRATO_DEF));
  try{
    const raw = localStorage.getItem("malato.turnos.contratos.v1");
    if(raw){
      const l = JSON.parse(raw);
      if(l && typeof l === "object"){
        for(const y of Object.keys(l)){
          if(l[y] && typeof l[y] === "object") out[y] = Object.assign({}, l[y]);
        }
      }
    }
  }catch(e){}
  const srv = (d && d.contratos && typeof d.contratos === "object") ? d.contratos : {};
  for(const y of Object.keys(srv)){
    if(srv[y] && typeof srv[y] === "object") out[y] = Object.assign({}, srv[y]);
  }
  return out;
}
function datosTurnoBase(){
  if(DATOS_TURNO_BASE) return DATOS_TURNO_BASE;
  try{
    const html = String(TURNOS_A_HTML || "");
    const p0 = html.indexOf('id="datos-reales"');
    const ini = p0 >= 0 ? html.indexOf(">", p0) : -1;
    const fin = ini >= 0 ? html.indexOf("<" + "/scr" + "ipt>", ini) : -1;
    if(ini >= 0 && fin > ini){
      const txt = html.slice(ini + 1, fin);
      DATOS_TURNO_BASE = JSON.parse(txt);
    }
  }catch(e){ DATOS_TURNO_BASE = null; }
  return DATOS_TURNO_BASE;
}
function edicionesResumenTurno(d){
  if(d && d.borrador && d.borrador.ediciones) return d.borrador.ediciones;
  if(d && d.publicado && d.publicado.ediciones) return d.publicado.ediciones;
  try{
    const raw = localStorage.getItem("malato.turnos.diasA.v1");
    if(raw){
      const l = JSON.parse(raw);
      if(l && l.ediciones) return l.ediciones;
    }
  }catch(e){}
  return {};
}
function horasAnualesTurno(persona, anio, datos, ediciones){
  let total = 0;
  for(const s of (datos.semanas || [])){
    if(String(s.inicio || "").slice(0, 4) !== String(anio)) continue;
    const fila = (s.filas || []).find(f => f.persona === persona);
    if(!fila) continue;
    for(let di = 0; di < 7; di++){
      let h = Number((fila.dias && fila.dias[di] || {}).horas) || 0;
      const ed = ediciones && ediciones[s.id] && ediciones[s.id][persona] && ediciones[s.id][persona][di];
      if(ed && isFinite(Number(ed.horas))) h = Number(ed.horas);
      total += h;
    }
  }
  return Math.round(total * 100) / 100;
}
async function cargarResumenTurno(){
  try{
    const r = await fetch("api/turnos", { cache: "no-store" });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    const datos = datosTurnoBase();
    if(!datos) throw new Error("sin cuadrante");
    const ediciones = edicionesResumenTurno(d);
    const contratos = contratosEfectivosTurno(d);
    const anios = (datos.meta && Array.isArray(datos.meta.anios))
      ? datos.meta.anios.map(String) : ["2026", "2027"];
    const estimados = {};
    anios.forEach(anio => {
      estimados[anio] = {};
      Object.entries(TRAB_CONTRATO_PERSONA).forEach(([id, persona]) => {
        estimados[anio][id] = horasAnualesTurno(persona, anio, datos, ediciones);
      });
    });
    RESUMEN_TURNO = { ok: true, contratos: contratos, estimados: estimados, anios: anios };
  }catch(e){
    RESUMEN_TURNO = { ok: false, error: (e && e.message) || "sin conexión" };
  }
}
function resumenContratoFichaHtml(p){
  const persona = TRAB_CONTRATO_PERSONA[p.id];
  if(!persona){
    return '<div class="trab-contrato"><span class="tc-pend">' +
      (p.puesto === "asador"
        ? "Sin horas de contrato en Turno: el Asador no va en el cuadrante."
        : "Sin horas de contrato en Turno: esta plaza no está en el cuadrante.") +
      '</span></div>';
  }
  if(!RESUMEN_TURNO){
    return '<div class="trab-contrato"><span class="tc-pend">Cargando horas de contrato de Turno…</span></div>';
  }
  if(!RESUMEN_TURNO.ok){
    return '<div class="trab-contrato"><span class="tc-pend">No se han podido leer las horas de Turno' +
      (RESUMEN_TURNO.error ? " (" + escapaTexto(RESUMEN_TURNO.error) + ")" : "") + '.</span></div>';
  }
  let html = '<div class="trab-contrato">';
  for(const anio of RESUMEN_TURNO.anios){
    const c = (RESUMEN_TURNO.contratos[anio] || {})[persona];
    const est = (RESUMEN_TURNO.estimados[anio] || {})[p.id];
    const tieneC = c !== null && c !== undefined && c !== "" && isFinite(Number(c));
    const tieneE = est !== null && est !== undefined && isFinite(Number(est));
    html += '<div class="tc-fila"><span class="tc-ano">' + escapaTexto(anio) + '</span>';
    if(tieneC){
      html += '<span>Contrato <b>' + horasTxt(c) + ' h/año</b></span>' +
        '<span>Estimado <b>' + (tieneE ? horasTxt(est) + ' h' : '—') + '</b></span>' +
        '<span>Balance: ' + (tieneE ? balanceTrabHtml(Number(est) - Number(c)) : '—') + '</span>';
    } else {
      html += '<span>Contrato <span class="tc-pend">pendiente</span></span>' +
        '<span>Estimado <b>' + (tieneE ? horasTxt(est) + ' h' : '—') + '</b></span>' +
        '<span class="tc-pend">Balance: falta el contrato</span>';
    }
    html += '</div>';
  }
  html += '</div>';
  return html;
}
function pintaTrabajadoresJefa(){
  const c = document.getElementById("cuerpo");
  const s = document.getElementById("sub");
  if(s) s.textContent = "TrabajadorAs · Jefa";
  const todos = Object.keys(INICIALES || {}).map(id => Object.assign({ id: id }, INICIALES[id] || {}));
  if(trabEditando && !todos.some(x => x.id === trabEditando)) trabEditando = "";
  const edit = trabEditando ? todos.find(x => x.id === trabEditando) : null;
  const nuevo = !edit && !!trabNuevoPuesto;
  const formAbierto = !!edit || nuevo;
  let html = `<h2 class="bloque">TrabajadorAs<small>${todos.length}</small></h2>` +
    `<div class="lista"><div class="item"><div class="cab-item" style="cursor:default"><span class="txt">` +
    `<b>Altas, cambios y bajas</b>` +
    `<span class="n">Todas las trabajadoras por puesto. Solo la Jefa puede cambiar esta lista. ` +
    `Al editar, deja la contraseña vacía si no quieres cambiarla. Las horas de contrato y el balance salen de Turno.</span>` +
    `</span></div></div></div>`;
  if(trabAviso) html += `<div class="lista"><div class="aviso-item">${escapaTexto(trabAviso)}</div></div>`;
  if(!formAbierto){
    html += `<div class="nueva-nota"><button class="btn-add" type="button" onclick="nuevaTrabajadora('tienda')">＋ Nueva trabajadora</button></div>`;
  } else {
    const esJefa = edit && edit.puesto === "gerencia";
    const puesto = edit ? edit.puesto : (trabNuevoPuesto || "tienda");
    html += `<h2 class="bloque">${edit ? "Editar trabajadora" : "Dar de alta una trabajadora"}` +
      `<small>${edit ? escapaTexto(edit.ini || edit.id) : "nueva"}</small></h2>` +
      `<div class="nueva-nota">`;
    if(!edit){
      html += `<select id="trab-puesto" aria-label="Puesto" onchange="trabNuevoPuesto=this.value">` +
        `<option value="tienda"${puesto === "tienda" ? " selected" : ""}>Tienda</option>` +
        `<option value="coordinacion"${puesto === "coordinacion" ? " selected" : ""}>Coordinación</option>` +
        `<option value="asador"${puesto === "asador" ? " selected" : ""}>Asador</option>` +
        `</select>`;
    }
    html += `<input type="text" id="trab-ini" maxlength="40" placeholder="Nombre o iniciales" ` +
      `value="${escapaTexto(trabFormIni || (edit ? edit.ini : ""))}" oninput="trabFormIni=this.value">`;
    if(!esJefa){
      html += `<input type="password" id="trab-clave" autocomplete="new-password" ` +
        `placeholder="${edit ? "Nueva contraseña (opcional)" : "Contraseña"}">`;
    }
    html += `<button class="btn-add" type="button" onclick="guardarTrabajador('${edit ? edit.id : ""}')">` +
      `${edit ? "Guardar" : "Dar de alta"}</button>` +
      `<button class="btn-add-2" type="button" onclick="cancelarTrabajador()">Cancelar</button>` +
      `</div>`;
    if(esJefa){
      html += `<p class="pista">La clave de acceso de la Jefa (la del logo) se cambia en el servidor; aquí solo se cambia el nombre que se muestra.</p>`;
    } else if(edit){
      html += `<p class="pista">Deja la contraseña vacía para conservar la que tenía.</p>`;
    } else {
      html += `<p class="pista">La contraseña es obligatoria al dar de alta. Se pide al entrar.</p>`;
    }
  }
  const secciones = [["tienda", "Tienda"], ["coordinacion", "Coordinación"],
    ["gerencia", "Jefa"], ["asador", "Asadores"]];
  for(const [puesto, nombre] of secciones){
    const lista = trabajadoresDe(puesto);
    if(puesto === "gerencia" && !lista.length) continue;
    html += `<h2 class="bloque">${nombre}<small>${lista.length}</small></h2>`;
    if(!lista.length){
      html += `<div class="lista"><div class="aviso-item">No hay nadie en ${nombre}.</div></div>`;
      continue;
    }
    html += `<div class="lista">` + lista.map(p => {
      const esJefaP = p.puesto === "gerencia";
      return `<div class="item"><div class="cab-item" style="cursor:default"><span class="txt">` +
        `<b>${escapaTexto(p.ini || "Sin nombre")}</b><span class="n">${escapaTexto(etiquetaPuesto(p))}</span></span></div>` +
        resumenContratoFichaHtml(p) +
        `<div style="padding:0 14px 10px;display:flex;gap:6px;flex-wrap:wrap">` +
        `<button class="btn-add-2" type="button" onclick="editarTrabajador('${p.id}')">Editar</button>` +
        (esJefaP ? "" : `<button class="btn-add-2" type="button" onclick="borrarTrabajador('${p.id}')">Baja</button>`) +
        `</div></div>`;
    }).join("") + `</div>`;
  }
  html += `<h2 class="bloque">Festivos del Asador<small>app del Asador</small></h2>` +
    `<div class="lista"><div class="item"><div class="cab-item" style="cursor:default"><span class="txt">` +
    `<b>Los festivos los das de alta en la app del Asador (Cocina) → Festivos.</b>` +
    `<span class="n">${esDiaAsadorHoy() ? "Hoy el Asador está activo." : "Hoy el Asador no está activo."}` +
    (FESTIVOS_ASADOR_INFO.length ? ` Este año: ${FESTIVOS_ASADOR_INFO.filter(x => x.f.slice(0,4) === String(new Date().getFullYear())).map(x => ddmm(x.f) + (x.nombre ? " (" + x.nombre + ")" : "")).join(" · ") || "ninguno"}.` : " No se han podido leer los festivos.") +
    `</span></span></div></div></div>`;
  html += `<p class="pista">El Asador solo puede entrar sábados, domingos y los festivos que estén dados de alta ahí. ` +
    `Si quieres probar hoy, da de alta hoy como festivo en la app del Asador.</p>`;
  c.innerHTML = html;
}

function pintaGerencia(){
  /* sigue al día elegido en el calendario, igual que tienda y coordinación */
  const W = semanaDe(fechaSel);
  const ES_HOY_G = (fechaSel === DIA);
  const V = ventanasMes();
  const abiertas = V.filter(v => v.abierta);
  let total = 0, hechos = 0;
  const sumar2 = (tareas, pre) => (tareas||[]).forEach((t, i)=>{
    const k = pre + i, partes = t.partes || [];
    if(partes.length){ total += partes.length;
      partes.forEach((_, j)=>{ if(hecha(k + "." + j)) hechos++; });
    } else { total += 1; if(hecha(k)) hechos++; }
  });

  const laborable = (W !== "SAB" && W !== "DOM");
  let html = panelPlantilla() + panelCascada() + panelEdicion() + avisoExtras();   /* el panel de la cascada, y las extra */
  html += `<div class="ger-cab">
      <b>${DIAS.find(x=>x[0]===W)[1]} ${bonito(fechaSel)}</b>
      <span>${abiertas.length
        ? abiertas.length + (abiertas.length === 1 ? " ventana abierta" : " ventanas abiertas")
        : "ninguna ventana abierta"}</span>
    </div>`;

  html += bloqueCopias();

  if(!laborable){
    html += `<div class="lista"><div class="aviso-item">
      Es ${DIAS.find(x=>x[0]===W)[1].toLowerCase()}: la gerencia va de lunes a viernes.
      Abajo tienes todo lo que hay, por si quieres adelantar algo.</div></div>`;
  }

  /* lo que la Jefa haya quitado en Actividades («ocultos») no se pinta aquí */
  const ocultos = (DATOS.gerencia && DATOS.gerencia.ocultos) || {};
  if(laborable){
    if(!ocultos.entrada){
      html += bloque("Lo primero", DATOS.gerencia.entrada, "ge");
      sumar2(DATOS.gerencia.entrada, "ge");
    }
    html += "";
    html += bloqueViene(fechaSel);
    html += bloqueRecuentoVer();
    if(!ocultos.hoy){
      html += bloque("Lo de cada día", DATOS.gerencia.hoy, "gh");
      sumar2(DATOS.gerencia.hoy, "gh");
    }
  } else {
    /* las extra van en su bloque, arriba: aqui no se repiten */
    html += bloqueViene(fechaSel);
    html += bloqueRecuentoVer();
  }

  if(W === "LUN"){
    if(!ocultos.lunes){
      html += bloque("Los lunes · los pedidos", DATOS.gerencia.lunes, "gl");
      sumar2(DATOS.gerencia.lunes, "gl");
    }
  } else if(!ocultos.lunes){
    html += `<h2 class="bloque bloque-apagado">Los lunes · los pedidos<small>hoy no toca</small></h2>
      <div class="lista"><div class="aviso-item">Se hace en lunes. Son los cuatro bloques de pedidos,
      uno con hora límite a las 11:00.</div></div>`;
  }

  if(W === "MAR"){
    if(!ocultos.martes){
      html += bloque("Los martes · cerrar lo del lunes",
                      DATOS.gerencia.martes, "gm");
      sumar2(DATOS.gerencia.martes, "gm");
    }
  } else if(!ocultos.martes){
    html += `<h2 class="bloque bloque-apagado">Los martes · cerrar lo del lunes<small>hoy no toca</small></h2>`;
  }

  /* los miércoles y Frutas Tito van en SU día, haya o no ventanas abiertas.
     Antes estaban dentro de «si hay ventanas» y esos días no salían. */
  if(W === "MIE" && !ocultos.miercoles){
    html += bloque("Los miércoles · adelantar los pedidos",
                    DATOS.gerencia.miercoles, "gmi");
    sumar2(DATOS.gerencia.miercoles, "gmi");
  }
  if((W === "LUN" || W === "VIE") && !ocultos.frutas){
    html += bloque("Frutas Tito · precios y etiquetas",
                    DATOS.gerencia.frutas, "gf");
    sumar2(DATOS.gerencia.frutas, "gf");
  }
  if(abiertas.length && !ocultos.mes){
    const tareas = DATOS.gerencia.mes.filter(t => abiertas.some(v => v.k === t.cuando));
    html += bloque("Abierto este mes", tareas, "gv");
    sumar2(tareas, "gv");
  }

  /* bloques nuevos dados de alta para la Jefa en Actividades (gx) */
  (DATOS.gerencia.extra || []).forEach((b, i)=>{
    const pre = "gx" + i + "_";
    html += bloque(b.nombre || "Bloque nuevo", b.tareas || [], pre);
    sumar2(b.tareas || [], pre);
  });

  /* en el mismo bloque de las ofertas van las ya dadas de alta, con su
     título y su fecha, en orden. Pueden convivir varias en las mismas fechas. */
  html += bloqueRecuento(false, true);   /* la Jefa lo mira, no lo apunta */
  if(!ocultos.ofertas) html += bloque("Las ofertas", DATOS.gerencia.ofertas, "go", listaOfertas());

  /* dar de alta las ofertas nuevas y lanzar la cascada */
  const lunes = proximoLunes();
  if(formOfertas){
    html += `<div class="nueva-nota">
        <input type="date" id="of-desde" value="${ofertasDesde || lunes}">
        <span class="pista">empiezan</span>
        <input type="date" id="of-hasta" value="${ofertasHasta || ""}">
        <span class="pista">terminan</span>
      </div>
      <div class="nueva-nota">
        <input type="text" id="of-titulo" maxlength="80"
               placeholder="Título de la oferta (ej.: Vuelta al cole)" value="${ofertasTitulo}">
        <button id="of-add" class="btn-add" type="button">Dar de alta</button>
      </div>`;
  } else {
    html += `<div class="nueva-nota fila-tarea">
        <button id="of-nueva" class="btn-add-2" type="button">
          + Dar de alta las ofertas nuevas</button>
        <span class="pista">Al terminar de prepararlas, la tarea salta a coordinación</span>
      </div>`;
  }
  if(!ocultos.ofertas) sumar2(DATOS.gerencia.ofertas, "go");


  /* el estado de las cuatro ventanas: se tickean y no se cierran hasta hacerlo (D-359) */
  const mesV = String(DIA).slice(0, 7);
  const hechasV = V.filter(v => ventanas[mesV + "|" + v.k]);
  html += `<h2 class="bloque">Las cuatro ventanas del mes` +
    `<small>${hechasV.length} de ${V.length} hechas</small></h2><div class="lista">`;
  V.forEach(v=>{
    const d = v.dias;
    const marca = ventanas[mesV + "|" + v.k] || null;
    const cuando = v.abierta
      ? (d === 0 ? "hoy es el último día" : d === 1 ? "queda 1 día" : "quedan " + d + " días")
      : "fuera de plazo";
    if(marca){
      const hasta = marca.hasta ? " · cotejado hasta el " + fechaCorta(marca.hasta) : "";
      html += `<div class="ventana hecha">
          <span class="v-nombre">✓ ${NOMBRE_VENTANA[v.k]}</span>
          <span class="v-plazo">hecha el ${fechaCorta(String(marca.dia || "").slice(0, 10))}</span>
          <span class="v-estado">${marca.q ? nombreDe(marca.q) : ""}${hasta}</span>
          <button class="btn-add-2 ventana-des" type="button"
                  onclick="deshacerVentana('${mesV}|${v.k}')">↩ deshacer</button></div>`;
      return;
    }
    let extra = "";
    if(v.k === "extracto"){
      extra = `<span class="pista ventana-hasta">cotejado hasta</span>` +
        `<input type="date" class="ventana-fecha" id="ven-hasta-${v.k}" ` +
        `value="${v.plazo}" onchange="marcarVentana('${mesV}|${v.k}', this.value)">` +
        `<button class="btn-add ventana-btn" type="button" ` +
        `onclick="marcarVentana('${mesV}|${v.k}', (document.getElementById('ven-hasta-${v.k}')||{}).value)">✓ Hecho</button>`;
    } else {
      extra = `<button class="btn-add ventana-btn" type="button" ` +
        `onclick="marcarVentana('${mesV}|${v.k}')">✓ Hecho</button>`;
    }
    html += `<div class="ventana ${v.abierta ? "abierta" : ""}">
        <span class="v-nombre">${NOMBRE_VENTANA[v.k]}</span>
        <span class="v-plazo">hasta el ${bonito(v.plazo)}</span>
        <span class="v-estado">${cuando}</span>
        ${extra}</div>`;
  });
  /* el extracto: hasta dónde se cotejó el mes pasado (punto de partida) */
  const antesExtracto = Object.keys(ventanas || {})
    .filter(k => k.indexOf("|extracto") > 0 && k.slice(0, 7) < mesV)
    .sort().reverse()[0] || "";
  if(antesExtracto){
    const vAnt = ventanas[antesExtracto] || {};
    const mesAnt = antesExtracto.slice(0, 7);
    html += `<div class="aviso-item">El extracto de ` +
      `${MESES[Number(mesAnt.slice(5, 7)) - 1]} se cotejó ` +
      `hasta el <b>${fechaCorta(vAnt.hasta || vAnt.dia)}</b>: ` +
      `ese es el punto de partida.</div>`;
  }
  if(V.some(v => v.k === "hipoteca" && v.abierta)){
    html += `<div class="aviso-item">La hipoteca va <b>el último día hábil</b> antes del 17:
      los sábados, domingos y festivos no cuentan.</div>`;
  }
  html += `</div>`;

  document.getElementById("cuerpo").innerHTML = html;
  document.getElementById("sub").textContent = "Bandeja · " + bonito(fechaSel) +
    (ES_HOY_G ? "" : "  (no es hoy)");
  const pct = total ? Math.round(100 * hechos / total) : 0;
  document.getElementById("ptxt").textContent = hechos + " de " + total;
  document.getElementById("ppct").textContent = pct + " %";
  document.getElementById("pbar").style.width = pct + "%";
  /* los botones de las ofertas */
  const at = document.getElementById("arr-txt");
  if(at){
    at.addEventListener("input", ()=>{ textoArreglo = at.value; });
    at.addEventListener("keydown", e=>{ if(e.key === "Enter"){ e.preventDefault(); anadirArreglo(); } });
  }
  const bn = document.getElementById("of-nueva");
  if(bn) bn.addEventListener("click", ()=>{ formOfertas = true; saltarAlCampo("#of-titulo"); pinta(); });
  const ba = document.getElementById("of-add");
  if(ba) ba.addEventListener("click", darAltaOfertas);
  const dd = document.getElementById("of-desde");
  const dt = document.getElementById("of-titulo");
  if(dt) dt.addEventListener("input", ()=>{ ofertasTitulo = dt.value; });
  if(dd) dd.addEventListener("change", ()=>{ ofertasDesde = dd.value; });
  const dh = document.getElementById("of-hasta");
  if(dh) dh.addEventListener("change", ()=>{ ofertasHasta = dh.value; });
}

/* ---------------------------------------------------- copias de seguridad
   Solo se llega aquí desde la bandeja de la Jefa. La lista y la descarga
   pasan por /api/copias y /api/copia/<id>, que exigen la cookie firmada que
   se crea al entrar con la clave de gerencia. */
function escapaTexto(t){
  return String(t == null ? "" : t).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

function formatoBytes(n){
  const v = Number(n);
  if(!Number.isFinite(v) || v < 0) return "?";
  if(v >= 1024 * 1024) return (v / (1024 * 1024)).toFixed(1).replace(".", ",") + " MB";
  if(v >= 1024) return Math.round(v / 1024) + " KB";
  return v + " B";
}

function bloqueCopias(){
  let html = `<div class="copia-acceso">
      <span><b>Copias de seguridad</b><small>Datos de la tienda · todos los días a las 23:00</small></span>
      <button class="btn-add" type="button"
        onclick="${copias === null ? "abrirCopias()" : "cerrarCopias()"}">
        ${copias === null ? "Ver copias" : "Ocultar"}
      </button>
    </div>`;
  if(copias === null) return html;

  html += `<div class="lista">`;
  if(copiasCargando){
    html += `<div class="copia-vacia">Leyendo las copias…</div>`;
  } else if(copiasError){
    html += `<div class="copia-vacia">No se pudieron leer: ${escapaTexto(copiasError)}</div>`;
  } else if(!copias.length){
    html += `<div class="copia-vacia">Todavía no hay copias.</div>`;
  } else {
    html += copias.map(c => `<div class="copia-fila">
        <div class="copia-datos">
          <b>${escapaTexto(c.fecha)}</b>
          <span>${formatoBytes(c.tamano)} · ${c.marcas == null ? "?" : c.marcas} marcas · ${c.encargos == null ? "?" : c.encargos} encargos</span>
        </div>
        <a class="copia-btn" href="api/copia/${encodeURIComponent(c.id)}" download>Descargar</a>
      </div>`).join("");
  }
  html += `</div>`;
  return html;
}

async function abrirCopias(){
  copias = [];
  copiasCargando = true;
  copiasError = "";
  pinta();
  try{
    const r = await fetch("api/copias", { cache: "no-store" });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error(d.error || ("HTTP " + r.status));
    copias = d.copias || [];
  }catch(e){
    copias = [];
    copiasError = e.message || "No se pudo conectar";
  }
  copiasCargando = false;
  pinta();
}

function cerrarCopias(){
  copias = null;
  copiasCargando = false;
  copiasError = "";
  pinta();
}

/* ---------------------------------------------------------- EL MENÚ
   Al entrar en un grupo se ven botones, no la lista de tareas.
   El orden es FIJO (D-324): lo general, después la fila del día
   (Apertura · Día · Cierre, o Mañana · Tarde · Cierre) y al final,
   abajo a la derecha, la AGENDA (el horario de cada una). */
const MENU_POR_PUESTO = {
  tienda: [
    ["calendario", "Agenda", "📅"],
    ["panes", "Registro de panes", "🍞"],
    ["extra", "Tareas extra", "📌"],
    ["manana", "Mañana", "☀️"],
    ["tarde", "Tarde", "🌤"],
    ["cierre", "Cierre", "🌙"],
    ["laboral", "Calendario laboral", "🗓"]
  ],
  coordinacion: [
    ["calendario", "Agenda", "📅"],
    ["panes", "Registro de panes", "🍞"],
    ["extra", "Tareas extra", "📌"],
    ["apertura", "Apertura", "🔑"],
    ["dia", "El día", "📋"],
    ["cierre", "Cierre", "🌙"],
    ["laboral", "Calendario laboral", "🗓"]
  ],
  asador: [
    ["calendario", "Agenda", "📅"],
    ["panes", "Registro de panes", "🍞"],
    ["extra", "Tareas extra", "📌"],
    ["inicio", "Inicio de jornada", "🌅"],
    ["asador", "En el Asador", "🔥"],
    ["laboral", "Calendario laboral", "🗓"]
  ],
  gerencia: [
    ["calendario", "Agenda", "🗓"],
    ["panes", "Registro de panes", "🍞"],
    ["extra", "Tareas", "📌"],
    ["actividades", "Actividades", "🧩"],
    ["informes", "Informes", "📊"],
    ["historial", "Historial", "🕘"],
    ["trabajadores", "TrabajadorAs", "👥"],
    ["general", "El día", "📋"],
    ["turno", "Turno", "📅"],
    ["laboral", "Calendario laboral", "🗓"]
  ]
};

/* los botones que van juntos, en la misma fila */
const FILA_DIA = {
  tienda: ["manana", "tarde", "cierre"],
  coordinacion: ["apertura", "dia", "cierre"],
  asador: ["inicio", "asador"],
  /* la Jefa: «El día» a la izquierda y «Turno» a la derecha (D-347) */
  gerencia: ["general", "turno"]
};

/* cuántas tareas extra quedan sin hacer para este puesto */
function extrasPendientes(){
  /* cuenta TODO lo pendiente, aunque sea de días anteriores (D-387/D-392) */
  return (encargos || []).filter(e => !e.hecho &&
    (e.diario || e.f === DIA || !e.hecho) &&
    (e.p === "todos" || (quien.puesto === "gerencia" ? e.p === "gerencia" : e.p === quien.puesto))).length;
}

/* ------------------------------------------------ EL BOTÓN DE ATRÁS DEL NAVEGADOR
   Cada vez que se cambia de pantalla se avisa al navegador, para que «atrás»
   vuelva al paso anterior y no se salga de la aplicación. */
function guardaVista(){
  try{
    history.pushState(
      { t: tab || "menu", f: fechaSel, p: panCual, e: editando || "", c: tab, pr: prestado },
      ""
    );
  }catch(e){}
}

function vuelveVista(s){
  s = s || {};
  /* atrás es subir un escalón: se cierra el bloque del calendario y encargos vuelve al principio */
  calBloque = "";
  formEncargo = false; encProveedor = ""; resumenEncargos = false;
  tab = s.t || "menu";
  prestado = s.pr || "";
  if(s.f) fechaSel = s.f;
  if(s.p) panCual = s.p;
  editando = s.e || "";
  pintaTabs();
  pinta();
}

window.addEventListener("popstate", function(ev){
  vuelveVista(ev.state);
});

function abrirSeccion(k){
  tab = k;
  prestado = "";
  /* al salir de encargos, el formulario se cierra: al volver, los tres botones */
  /* cada vez que se entra, se empieza por los tres botones */
  formEncargo = false; encProveedor = ""; resumenEncargos = false;
  /* Al entrar desde el menú se ven todos los bloques del tramo, no el que
     quedó abierto la última vez. Así el contador del botón y lo que se ve
     cuadran: El día = Rutina + Lo de hoy. */
  if(k === "manana" || k === "tarde") bloquesAbierto["tienda-" + k] = "";
  if(k === "apertura" || k === "dia" || k === "cierre") bloquesAbierto[k] = "";
  if(k === "novedades"){
    NOV_VISTA = "listado"; NOV_FORM = null; NOV_BORRAR = "";
    cargarNovedades().then(() => pinta());
  }
  /* Retirados/Caducados (D-424): al entrar, siempre «Nueva alta» y el
     formulario limpio (los filtros del listado vuelven a hoy / todos). */
  if(k === "retirados") retEmpezarAlta();
  if(k === "trabajadores"){
    trabEditando = ""; trabNuevoPuesto = ""; trabFormIni = ""; trabAviso = "";
    Promise.all([recargarTrabajadores(), cargarResumenTurno()]).then(() => {
      if(tab === "trabajadores" && !trabEditando && !trabNuevoPuesto) pinta();
    });
  }
  pintaTabs();      /* sin esto no aparece el boton de volver */
  pinta();
  guardaVista();
}

/* ------------------------------------------- HACER DE OTRO PUESTO
   La Jefa hace las tareas de coordinación, coordinación las de tienda, y
   tienda las de coordinación. Las listas son las del puesto que se hace y
   el tick se guarda en SU lista (ver `prefijoPuesto`), con el nombre de
   quien lo ha hecho. */
function abrirDeOtro(p, k){
  prestado = (p === "tienda" || p === "coordinacion") ? p : "";
  tab = k || "menu";
  formEncargo = false; encProveedor = ""; resumenEncargos = false;
  pintaTabs();
  pinta();
  guardaVista();
}

function volverAMiMenu(){
  prestado = "";
  tab = "menu";
  pintaTabs();
  pinta();
  guardaVista();
}

/* el aviso de arriba, para que nadie tickee en la lista que no es */
function bandaPrestado(){
  if(!prestado) return "";
  const n = NOMBRE_PUESTO[prestado] || prestado;
  return `<div class="prestado-banda">
      <span style="font-size:22px; line-height:1">⚠️</span>
      <span class="no-es"><b>HACIENDO DE ${String(n).toUpperCase()}</b><br>
        Lo que tickees queda en la lista de ${n}, con tu nombre.</span>
      <button class="btn-add-2" type="button" onclick="volverAMiMenu()">◀ Salir y volver a mi menú</button>
    </div>` + botonesDia();
}

/* la pantalla de Notas: solo las notas, como la de tareas extra (D-408) */
function pintaNotas(){
  const c = document.getElementById("cuerpo");
  /* al entrar se ven directamente las notas pendientes (D-410): así no parece
     que falte nada; el histórico sigue a un toque */
  if(!notasVista) notasVista = "ver";
  /* el botón de volver ya lo pinta la pantalla (no se duplica) */
  c.innerHTML = bloqueNotas();
  const s = document.getElementById("sub");
  if(s) s.textContent = "Notas · " + bonito(fechaSel);
}

function pintaMenu(){
  const c = document.getElementById("cuerpo");

  /* ---------------------------------------------------------------- avisos
     «Para hoy» (D-363) y el recuento a la vista (D-388) van los primeros. */
  let html = bloqueParaHoyMenu() + bloqueRecuentoVer();
  /* los paneles de siempre y los pedidos que hay que hacer hoy (D-284) */
  html += panelPlantilla() + panelCascada() + panelEdicion() +
    bloqueTiposEncargos();       /* pendientes agrupados por tipo */

  const lista = MENU_POR_PUESTO[quien.puesto] || [];
  const fila = FILA_DIA[quien.puesto] || [];
  const generales = lista.filter(x => x[0] !== "laboral" && fila.indexOf(x[0]) < 0);
  const delDia = fila.map(k => lista.find(x => x[0] === k)).filter(Boolean);
  const agenda = lista.find(x => x[0] === "laboral");

  /* -------------------------------- 1 · las tarjetas (y tareas+notas en columna) */
  const tarjeta = ([k, n, dibujo], cuantas)=>{
    const esAgenda = (k === "calendario");
    const d = new Date(fechaSel + "T12:00:00");
    const numDia = d.getDate();
    const mes = ["ENE","FEB","MAR","ABR","MAY","JUN","JUL","AGO","SEP","OCT","NOV","DIC"][d.getMonth()];
    return `<button class="mn-card${esAgenda ? " mn-agenda" : ""}" type="button" ` +
      `onclick="abrirSeccion('${k}')">` +
      (esAgenda
        ? (fechaSel === DIA ? `<span class="mn-hoy">HOY</span>` : "") +
          `<span class="mn-fecha"><span class="mn-mes">${mes}</span><b>${numDia}</b></span>`
        : `<span class="mn-dib">${dibujo || ""}</span>`) +
      `<b>${n}</b>` +
      (cuantas ? `<span class="mn-num">${cuantas}</span>` : "") +
      `</button>`;
  };
  /* las notas pendientes (generales y las personales que me tocan), como las extra (D-408) */
  const notasPend = (notas || []).filter(n => !n.hecha && notaVisible(n)).length;
  const tarjetaNotas = `<button class="mn-card" type="button" onclick="abrirSeccion('notas')">` +
    `<span class="mn-dib">📝</span><b>Notas</b>` +
    (notasPend ? `<span class="mn-num">${notasPend}</span>` : "") + `</button>`;
  const tarjetaNovedades = `<button class="mn-card" type="button" onclick="abrirSeccion('novedades')">` +
    `<img class="mn-novedad-ico" src="__NOVEDAD_ICONO__" alt=""><b>Novedades</b></button>`;
  /* EL BOTÓN NUEVO (D-424): debajo de Registro de panes, en la columna del medio */
  const tarjetaRetirados = `<button class="mn-retirados" type="button" ` +
    `onclick="abrirSeccion('retirados')"><b>Retirados/<br>Caducados</b></button>`;
  const tarjetaDe = (k, cuantas) => {
    const x = generales.find(y => y[0] === k);
    return x ? tarjeta(x, cuantas || 0) : "";
  };
  /* La fila de arriba, en TRES columnas como la captura (D-424):
       1 · Agenda (la tarjeta de siempre, con HOY y la fecha)
       2 · Registro de panes (grande) y, debajo, Retirados/Caducados (más bajito)
       3 · Tareas extra (con su número) · Notas · Novedades, una debajo de otra */
  html += `<div class="mn-fila mn-fila-arriba">` +
    tarjetaDe("calendario") +
    `<div class="mn-col mn-col-pan">` + tarjetaDe("panes") + tarjetaRetirados + `</div>` +
    `<div class="mn-col mn-col2">` + tarjetaDe("extra", extrasPendientes()) +
      tarjetaNotas + tarjetaNovedades + `</div>` +
    `</div>`;
  /* Lo demás del menú de la Jefa (Actividades · Informes · Historial) sigue
     saliendo, en su propia fila debajo, para no romper nada. */
  const otrosMenu = generales.filter(x => ["calendario", "panes", "extra"].indexOf(x[0]) < 0);
  if(otrosMenu.length){
    html += `<div class="mn-fila mn-otros">` +
      otrosMenu.map(x => tarjeta(x, 0)).join("") + `</div>`;
  }

  /* ------------------------------- 2 · cumplimiento de la jornada + bloques */
  const BOTONES_OTRO = {
    coordinacion: [["apertura", "Apertura", "🔑"], ["dia", "El día", "📋"],
                   ["cierre", "Cierre", "🌙"], ["extra", "Tareas extra", "📌"]],
    tienda: [["manana", "Mañana", "☀️"], ["tarde", "Tarde", "🌤"],
             ["cierre", "Cierre", "🌙"], ["extra", "Tareas extra", "📌"]]
  };
  /* ¿qué bloque toca ahora? (por la hora) */
  const ahora = (() => {
    const h = Number(String(DIA).slice(0, 0) + new Date().getHours());
    if(quien.puesto === "tienda") return h < 15 ? "manana" : (h < 20 ? "tarde" : "cierre");
    if(quien.puesto === "coordinacion") return h < 8 ? "apertura" : (h < 14 ? "dia" : "cierre");
    if(quien.puesto === "asador") return h < 14 ? "inicio" : "asador";
    return "general";
  })();

  const rolClase = quien.puesto === "coordinacion" ? " rol-coordinacion" : (quien.puesto === "gerencia" ? " rol-jefa" : (quien.puesto === "asador" ? " rol-asador" : ""));
  html += `<div class="mn-rejilla${rolClase}">` +
    /* la tarjeta grande: el cumplimiento de la jornada en curso */
    `<button class="mn-cumple" type="button" onclick="verCumplimiento()">` +
    tarjetaCumplimiento() + `</button>` +
    /* la columna de bloques, con «Ahora» en el que toca */
    `<div class="mn-col">`;
  delDia.forEach(([k, n, dibujo])=>{
    const esAhora = (k === ahora);
    const cuenta = cuentaBotonDia(k);
    html += `<button class="mn-bloque${esAhora ? " ahora" : ""}" type="button" ` +
      `onclick="abrirSeccion('${k}')">` +
      `<span class="mn-bloque-top"><span>${n}</span>` +
      `<b class="mn-bloque-num">${cuenta.hec}/${cuenta.tot}</b></span>` +
      `</button>`;
  });
  html += `</div>`;
  html += `</div>`;
  if(cumplimientoVer) html += bloqueCumplimiento();

  /* ------------------------------------- 3 · hacer de…: plegado, en una fila */
  const OTRO = { tienda: "coordinacion", coordinacion: "tienda", gerencia: "coordinacion", asador: "tienda" }[quien.puesto];
  if(OTRO){
    const abierto = PLEGADOS["menu-otro-" + quien.puesto] === false;
    html += `<button class="mn-plegable" type="button" onclick="plegar('menu-otro-${quien.puesto}')">` +
      `<b>Hacer de ${NOMBRE_PUESTO[OTRO]}</b>` +
      `<small>lo que tickees queda en su lista, con tu nombre</small>` +
      `<span class="mn-flecha">${abierto ? "▾" : "▸"}</span></button>`;
    if(abierto){
      html += `<div class="menu-grupo de-otro">`;
      (BOTONES_OTRO[OTRO] || []).forEach(([k, n, dibujo])=>{
        html += `<button class="menu-btn" type="button" onclick="abrirDeOtro('${OTRO}','${k}')">` +
          `<span class="menu-dibujo">${dibujo}</span><b>${n}</b></button>`;
      });
      html += `</div>`;
    }
  }

  /* 4 · el calendario laboral, abajo */
  if(agenda){
    html += `<div class="mn-fila mn-abajo">` +
      `<button class="mn-card" type="button" onclick="abrirSeccion('${agenda[0]}')">` +
      `<span class="mn-dib">${agenda[2] || ""}</span><b>${agenda[1]}</b></button>` +
      `</div>`;
  }

  c.innerHTML = html;
  const s = document.getElementById("sub");
  if(s) s.textContent = NOMBRE_PUESTO[quien.puesto] + " · " + bonito(fechaSel);
  /* la barra de arriba enseña lo mismo que la tarjeta de cumplimiento (D-398) */
  const cu = cumplimientoHoy();
  const pt = document.getElementById("ptxt");
  const pp = document.getElementById("ppct");
  const pb = document.getElementById("pbar");
  if(pt) pt.textContent = cu.hec + " de " + cu.tot;
  if(pp) pp.textContent = cu.pct + " %";
  if(pb) pb.style.width = cu.pct + "%";
}

/* EL CUMPLIMIENTO DEL DÍA: cuántas tareas llevas hechas de las que te tocan */
function cumplimientoHoy(){
  let tot = 0, hec = 0;
  const sumar = (tareas, pre) => {
    const x = cuentaBloque(tareas, pre);
    tot += x.tot; hec += x.hec;
  };
  try{
    if(quien.puesto === "asador"){
      if(!esDiaAsador(fechaSel)) return {pct: 0, hec: 0, tot: 0};
      const x = cuentaPerfilDia(fechaSel, "asador");
      return {pct: x.pct, hec: x.hec, tot: x.tot};
    }
    if(quien.puesto === "gerencia"){
      sumar(DATOS.gerencia.entrada, "ge");
      sumar(DATOS.gerencia.hoy, "gh");
    } else if(quien.puesto === "coordinacion"){
      const pat = DATOS.coordinacion.apertura[patron];
      (pat.bloques || []).forEach((b, bi) => sumar(b.tareas, patron + bi + "_"));
      sumar(DATOS.coordinacion.dia.rutina, "dr");
      sumar(DATOS.coordinacion.dia.porDia[semanaDe(fechaSel)] || [], "dd");
      (DATOS.coordinacion.cierre || []).forEach((s, si) => sumar(s.tareas, "c" + si + "_"));
    } else {
      /* las claves de la pantalla de tienda son mr/md/ma o tr/td/ta (D-398) */
      const esTarde = (tab === "tarde");
      const P = DATOS.tienda[esTarde ? "tarde" : "manana"];
      const pre = esTarde ? "t" : "m";
      sumar(P.rutina, pre + "r");
      sumar(P.porDia[semanaDe(fechaSel)] || [], pre + "d");
      sumar(P.antes || [], pre + "a");
    }
  }catch(e){}
  const pct = tot ? Math.round(100 * hec / tot) : 0;
  return { pct: pct, hec: hec, tot: tot };
}

/* Cumplimiento por perfil: tareas completas / previstas.
   Se lee de las marcas del día (prefijo op = tienda, co = coordinación), igual
   que el informe de actividades. Una tarea con subtareas solo cuenta hecha
   cuando están todas sus subtareas. */
function diaTareasDe(fecha){
  const w = semanaDe(fecha);
  return (w === "DOM" || esFestivo(fecha)) ? "DOM" : w;
}
function bloquesAsadorDia(fecha){
  if(!esDiaAsador(fecha)) return [];
  const lista = diaAsadorLista(fecha);
  const D = DATOS.asador || {};
  const ini = (D.inicio || {})[lista] || {};
  return [
    { k: "inicio", listas: [[ini.tareas || [], lista === "sabado" ? "is" : "id"]] },
    { k: "asador", listas: (D.enAsador || []).map((b, i) => [b.tareas || [], "e" + i + "_"]) }
  ];
}
function bloquesTiendaDia(fecha){
  const W = diaTareasDe(fecha);
  const salida = [];
  ["manana", "tarde"].forEach(tab => {
    const P = DATOS.tienda[tab];
    if(!P) return;
    const p = tab === "manana" ? "m" : "t";
    salida.push({ k: tab, listas: [
      [P.rutina || [], p + "r"],
      [(P.porDia || {})[W] || [], p + "d"],
      [P.antes || [], p + "a"]
    ]});
  });
  salida.push({ k: "cierre", listas: (DATOS.tienda.cierre || []).map((s, i) =>
    [s.tareas || [], i + "_"]) });
  return salida;
}
function bloquesCoordDia(fecha){
  const noLab = (semanaDe(fecha) === "DOM" || esFestivo(fecha));
  const W = noLab ? "DOM" : semanaDe(fecha);
  const pat = noLab ? "B" : "A";
  const AP = (DATOS.coordinacion.apertura || {})[pat] || {};
  const D = DATOS.coordinacion.dia || {};
  return [
    { k: "apertura", listas: (AP.bloques || []).map((b, i) =>
      [b.tareas || [], pat + i + "_"]) },
    { k: "dia", listas: [
      [D.rutina || [], "dr"],
      [(D.porDia || {})[W] || [], "dd"]
    ]},
    { k: "cierre", listas: (DATOS.coordinacion.cierre || []).map((s, i) =>
      [s.tareas || [], "c" + i + "_"]) }
  ];
}
function contarTareasLista(fecha, tareas, pre, prefP){
  let tot = 0, hec = 0;
  (tareas || []).forEach((t, i)=>{
    if(!t || t.aviso || t.activa === false) return;
    const partes = Array.isArray(t.partes) ? t.partes : [];
    /* Si la tarea tiene subtareas, cuenta solo las subtareas; la madre es
       un contenedor y se completa cuando lo están todas. */
    if(partes.length){
      tot += partes.length;
      partes.forEach((_, j) => {
        if(marcas[fecha + "|" + prefP + "|" + pre + i + "." + j]) hec++;
      });
    } else {
      tot++;
      if(marcas[fecha + "|" + prefP + "|" + pre + i]) hec++;
    }
  });
  return {hec: hec, tot: tot};
}
function sumarCumplimiento(fecha, listas, prefP){
  let hec = 0, tot = 0;
  (listas || []).forEach(([tareas, pre])=>{
    const x = contarTareasLista(fecha, tareas, pre, prefP);
    hec += x.hec; tot += x.tot;
  });
  return {hec: hec, tot: tot, pct: tot ? Math.round(100 * hec / tot) : 0};
}
function cuentaPerfilDia(fecha, perfil){
  if(perfil === "asador"){
    if(!esDiaAsador(fecha)) return {hec: 0, tot: 0, pct: 0};
    return sumarCumplimiento(fecha, bloquesAsadorDia(fecha).flatMap(b => b.listas), "as");
  }
  const bloques = perfil === "tienda" ? bloquesTiendaDia(fecha) : bloquesCoordDia(fecha);
  return sumarCumplimiento(fecha, bloques.flatMap(b => b.listas), perfil === "tienda" ? "op" : "co");
}
function diaCumplimientoCorto(fecha){
  const d = new Date(fecha + "T12:00:00");
  return ["Dom","Lun","Mar","Mié","Jue","Vie","Sáb"][d.getDay()] + " " + d.getDate();
}
function historialCumplimiento(perfil, dias){
  const salida = [];
  dias = dias || 5;
  for(let i = dias - 1; i >= 0; i--){
    const f = sumarDias(DIA, -i);
    const x = cuentaPerfilDia(f, perfil);
    salida.push({fecha: f, label: diaCumplimientoCorto(f),
                 pct: x.pct, hechas: x.hec, total: x.tot});
  }
  return salida;
}
function tarjetaCumplimiento(){
  const esAs = quien.puesto === "asador";
  const ht = historialCumplimiento("tienda", 5);
  const hc = historialCumplimiento("coordinacion", 5);
  const ha = esAs ? historialCumplimiento("asador", 5) : null;
  const t = ht[ht.length - 1] || {pct: 0};
  const c = hc[hc.length - 1] || {pct: 0};
  const a = ha ? (ha[ha.length - 1] || {pct: 0}) : null;
  const barras = ht.map((x, i)=>{
    const y = hc[i] || {pct: 0};
    const z = ha ? (ha[i] || {pct: 0}) : null;
    const hoy = i === ht.length - 1;
    const th = Math.max(4, x.pct);
    const ch = Math.max(4, y.pct);
    return `<span class="mn-cumple-dia" title="${escapaTexto(x.label)} · Tienda ${x.pct}% · Coordinadoras ${y.pct}%${z ? ` · Asador ${z.pct}%` : ""}">` +
      `<i class="t${hoy ? " hoy" : ""}" style="height:${th}%"></i>` +
      `<i class="c${hoy ? " hoy" : ""}" style="height:${ch}%"></i>` +
      (z ? `<i class="a${hoy ? " hoy" : ""}" style="height:${Math.max(4, z.pct)}%"></i>` : "") +
      `</span>`;
  }).join("");
  return `<b class="mn-cumple-titulo">Cumplimiento rutinas del día</b>` +
    `<span class="mn-cumple-pcts">` +
    `<span class="mn-cumple-pct t"><b>${t.pct}%</b><em>Tienda</em></span>` +
    `<span class="mn-cumple-pct c"><b>${c.pct}%</b><em>Coordinadoras</em></span>` +
    (a ? `<span class="mn-cumple-pct a"><b>${a.pct}%</b><em>Asador</em></span>` : "") +
    `</span>` +
    `<span class="mn-cumple-barras">${barras}</span>` +
    `<span class="mn-cumple-pie"><span>Últimos 5 días</span>` +
    `<span class="mn-cumple-mas">Ampliar ▸</span></span>`;
}
function cuentaBotonDia(k){
  if(!quien) return {hec: 0, tot: 0};
  if(quien.puesto === "asador"){
    if(!esDiaAsador(fechaSel)) return {hec: 0, tot: 0};
    const bloque = bloquesAsadorDia(fechaSel).find(b => b.k === k);
    if(!bloque) return {hec: 0, tot: 0};
    return sumarCumplimiento(fechaSel, bloque.listas, "as");
  }
  if(quien.puesto !== "tienda" && quien.puesto !== "coordinacion") return {hec: 0, tot: 0};
  const bloque = (quien.puesto === "tienda" ? bloquesTiendaDia(fechaSel) : bloquesCoordDia(fechaSel))
    .find(b => b.k === k);
  if(!bloque) return {hec: 0, tot: 0};
  return sumarCumplimiento(fechaSel, bloque.listas, quien.puesto === "tienda" ? "op" : "co");
}

/* las tareas hechas en los últimos 5 días, para las barritas */
function barrasUltimos5(){
  const pref = prefijoPuesto();
  const salida = [];
  for(let i = 4; i >= 0; i--){
    const f = sumarDias(DIA, -i);
    let n = 0;
    for(const k of Object.keys(marcas || {})){
      const trozos = String(k).split("|");
      if(trozos[0] === f && trozos[1] === pref) n++;
    }
    salida.push(n);
  }
  return salida;
}

/* el detalle del cumplimiento, al pulsar «Ampliar» */
function bloqueCumplimiento(){
  const esAs = quien.puesto === "asador";
  const ht = historialCumplimiento("tienda", 5);
  const hc = historialCumplimiento("coordinacion", 5);
  const ha = esAs ? historialCumplimiento("asador", 5) : null;
  let html = `<h2 class="bloque">Cumplimiento` +
    `<small>jornada en curso · tareas completas sobre las previstas</small></h2>` +
    `<div class="lista"><div class="rec-ver"><div class="mn-cumple-dias">`;
  for(let i = 0; i < ht.length; i++){
    const t = ht[i] || {pct:0, hechas:0, total:0, label:""};
    const c = hc[i] || {pct:0, hechas:0, total:0, label:""};
    const a = ha ? (ha[i] || {pct:0, hechas:0, total:0}) : null;
    html += `<div class="mn-cumple-dcol">` +
      `<div class="mn-cumple-bars-d">` +
      `<span class="bar t" style="height:${Math.max(4, Math.round(72 * t.pct / 100))}px" title="Tienda ${t.pct}%"></span>` +
      `<span class="bar c" style="height:${Math.max(4, Math.round(72 * c.pct / 100))}px" title="Coordinadoras ${c.pct}%"></span>` +
      (a ? `<span class="bar a" style="height:${Math.max(4, Math.round(72 * a.pct / 100))}px" title="Asador ${a.pct}%"></span>` : "") +
      `</div>` +
      `<b>${escapaTexto(t.label)}</b>` +
      `<small>T ${t.hechas}/${t.total} · C ${c.hechas}/${c.total}${a ? `<br>A ${a.hechas}/${a.total}` : ""}</small>` +
      `<em>T ${t.pct}% · C ${c.pct}%${a ? `<br>A ${a.pct}%` : ""}</em>` +
      `</div>`;
  }
  html += `</div><div class="mn-cumple-leyenda" style="margin:4px 0 8px">` +
    `<i class="t"></i> Tienda <i class="c" style="margin-left:8px"></i> Coordinadoras` +
    (esAs ? ` <i class="a" style="margin-left:8px"></i> Asador` : ``) + `</div>` +
    `<p class="pista">Tareas completas sobre las previstas en los últimos 5 días. ` +
    `Una tarea con subtareas cuenta como completa cuando están todas.</p>` +
    `<button class="btn-add-2" type="button" onclick="cumplimientoVer=false; pinta()">` +
    `✕ cerrar</button></div></div>`;
  return html;
}
function verCumplimiento(){
  cumplimientoVer = !cumplimientoVer;
  pinta();
}

/* la sección «Registro de panes»: aquí vive el pan, no dentro de apertura ni cierre */
function pintaPanes(){
  const c0 = document.getElementById("cuerpo");
  if(!panVista){
    c0.innerHTML = botonesPan() +
      '<div class="lista"><div class="item"><p class="pista" style="padding:6px">' +
      '¿Qué pan quieres mirar? Toca Tahona o Zuaza.</p></div></div>';
    return;
  }
  if(panVista === "zuaza"){ pintaZuaza(); return; }
  if(panVista === "tahona"){ pintaTahona(); return; }
  /* la tienda apunta la devolución; coordinación y la Jefa pueden con las dos */
  const esTienda = quien.puesto === "tienda";
  const cual = esTienda ? "devolucion" : (panCual === "devolucion" ? "devolucion" : "entrada");
  const c = document.getElementById("cuerpo");

  let html = botonesPan() + botonesDia();
  if(!esTienda){
    const activo = (q)=> cual === q
      ? "font-weight:800;text-decoration:underline"
      : "opacity:.65";
    html += `<div style="display:flex;gap:8px;margin:10px 0;flex-wrap:wrap">` +
      `<button class="btn-add-2" type="button" style="${activo("entrada")}" ` +
      `onclick="verPan('entrada')">Entrada del pan</button>` +
      `<button class="btn-add-2" type="button" style="${activo("devolucion")}" ` +
      `onclick="verPan('devolucion')">Devolución</button></div>`;
  }
  c.innerHTML = html + bloqueTahona(cual);
  const s = document.getElementById("sub");
  if(s) s.textContent = "Registro de panes · " + bonito(fechaSel);
}

/* la sección «Tareas extra» */
function pintaExtra(){
  const c = document.getElementById("cuerpo");
  c.innerHTML = panelPlantilla() + panelCascada() + panelEdicion() + (avisoExtras() ||
    `<div class="lista"><p class="pista" style="padding:14px">` +
    `No hay tareas extra para hoy.</p></div>`);
  const s = document.getElementById("sub");
  if(s) s.textContent = "Tareas extra · " + bonito(fechaSel);
}

/* pinta() es la de siempre, pero ENVUELTA (D-335): haga lo que haga,
   después se salta al campo que toca rellenar. */
function pinta(){
  /* D-425: si ha cambiado el día (o alguien lo ha forzado), la tarifa al día */
  actualizarPreciosPanZuaza();
  actualizarPreciosPanTahona();
  pintaPantalla();
  aplicarIrACampo();
}

/* EL HISTORIAL: quién hizo cada actividad, con día y hora (D-401) */
function nombreDeQuien(q){
  const n = { op1:"Tienda 1", op2:"Tienda 2", op3:"Tienda 3",
              co1:"Coordinación 1", co2:"Coordinación 2", ge1:"Jefa" };
  return n[q] || (typeof nombreDe === "function" ? nombreDe(q) : q) || q;
}

function pintaHistorial(){
  const c = document.getElementById("cuerpo");
  const lista = (registroActividades || []).slice().sort((a, b) =>
    String(b.fecha + " " + b.hora).localeCompare(String(a.fecha + " " + a.hora)));
  let html = `<h2 class="bloque">Historial de actividades` +
    `<small>${lista.length} apuntes · quién, qué día y a qué hora</small></h2>` +
    `<div class="nueva-nota fila-tarea">` +
    `<button class="btn-add-2" type="button" onclick="registroVer=false; pinta()">` +
    `◀ Volver al menú</button></div>`;
  if(!lista.length){
    html += `<div class="lista"><div class="aviso-item">Todavía no hay nada apuntado. ` +
      `Cada vez que se tica una tarea queda aquí, con su día y su hora.</div></div>`;
  } else {
    let diaVisto = "";
    html += `<div class="lista">`;
    lista.slice(0, 200).forEach(r=>{
      if(r.fecha !== diaVisto){
        diaVisto = r.fecha;
        html += `<div class="hist-dia">${bonito(diaVisto)}</div>`;
      }
      html += `<div class="hist-linea${r.hecho === false ? " hist-quitada" : ""}">` +
        `<span class="hist-hora">${escapaTexto(r.hora || "")}</span>` +
        `<span class="hist-t">${escapaTexto(r.t || r.k || "")}</span>` +
        `<span class="hist-q">${escapaTexto(nombreDeQuien(r.q))}</span>` +
        `${r.hecho === false ? `<span class="hist-x">quitada</span>` : ""}` +
        `</div>`;
    });
    html += `</div>`;
  }
  c.innerHTML = html;
  const s = document.getElementById("sub");
  if(s) s.textContent = "Historial · quién hizo cada actividad";
}

/* las pantallas que pinta el panel de actividades (D-400) */
function pintaGestorActividades(){
  const c = document.getElementById("cuerpo");
  const sub = document.getElementById("sub");
  if(typeof window.pintaActividades === "function"){
    try{
      window.pintaActividades();
      if(sub) sub.textContent = "Actividades · Jefa";
      return;
    }catch(e){}
  }
  c.innerHTML = `<h2 class="bloque">Actividades<small>no se ha podido abrir</small></h2>` +
    `<div class="lista"><div class="aviso-item">El panel de actividades no está cargado en este ` +
    `dispositivo. Recarga la página; si sigue igual, avisa.</div></div>`;
  if(sub) sub.textContent = "Actividades";
}

function pintaInformesJefa(){
  const c = document.getElementById("cuerpo");
  const sub = document.getElementById("sub");
  if(typeof window.pintaInformeJefe === "function"){
    try{
      window.pintaInformeJefe();
      if(sub) sub.textContent = "Informes de actividades · Jefa";
      return;
    }catch(e){}
  }
  c.innerHTML = `<h2 class="bloque">Informes<small>no se ha podido abrir</small></h2>` +
    `<div class="lista"><div class="aviso-item">El informe no está cargado en este ` +
    `dispositivo. Recarga la página; si sigue igual, avisa.</div></div>`;
  if(sub) sub.textContent = "Informes";
}

function pintaPantalla(){
  /* el marco naranja de la pantalla cuando se hacen las tareas de otro puesto */
  try{ document.body.classList.toggle("haciendo-de", !!prestado); }catch(e){}
  /* el rol Asador va en turquesa; si hace de Tienda, vuelve el color de Tienda */
  try{ document.body.classList.toggle("puesto-asador", !!(quien && quien.puesto === "asador" && !prestado)); }catch(e){}
  /* D-418: la pestaña «Turno» de la Jefa (la tabla semanal) va a lo ancho */
  try{ document.body.classList.toggle("turnos-ancho", !!(quien && quien.puesto === "gerencia" && !prestado && tab === "turno")); }catch(e){}
  /* el bocadillo de «¿seguro?» al borrar: va lo primero, porque el calendario
     y el menú se pintan aparte y se vuelven antes de llegar al final */
  pintaConfirmarBorrar();
  pintaPedidoPan();
  /* el menú de botones, para TODOS (D-284): la Jefa también */
  if(!tab || tab === "menu"){ pintaMenu(); return; }
  if(tab === "panes"){ pintaPanes(); return; }
  if(tab === "laboral"){ pintaLaboral(); return; }
  if(tab === "extra"){ pintaExtra(); return; }
  if(tab === "actividades"){ pintaGestorActividades(); return; }
  if(tab === "informes"){ pintaInformesJefa(); return; }
  if(tab === "historial"){ pintaHistorial(); return; }
  if(tab === "notas"){ pintaNotas(); return; }
  if(tab === "novedades"){ pintaNovedades(); return; }
  if(tab === "retirados"){ pintaRetirados(); return; }   /* D-424: nueva alta / listado activo */
  if(tab === "trabajadores" && quien.puesto === "gerencia"){ pintaTrabajadoresJefa(); return; }
  if(tab === "inicio" && quien.puesto === "asador"){ pintaAsadorInicio(); return; }
  if(tab === "asador" && quien.puesto === "asador"){ pintaAsadorEnAsador(); return; }
  if(tab === "resumen-ventas" && quien.puesto === "asador"){ pintaResumenVentas(); return; }
  /* la pestaña «General» es de tienda y coordinación; la Jefa tiene la suya */
  if(tab === "general" && quien.puesto !== "gerencia"){ pintaTurnos(); return; }
  if(tab === "calendario"){ pintaCalendario(); return; }
  if(quien.puesto === "gerencia" && !prestado){
    if(tab === "turno"){ pintaTurnoJefa(); return; }   /* D-418: la tabla semanal, no la info antigua */
    if(tab === "calendario"){ pintaCalendario(); return; }
    pintaGerencia(); return;
  }
  let html = bandaPrestado() + panelPlantilla() + panelCascada() + panelEdicion(), total = 0, hechos = 0;   /* las extra viven en el menú y en su sección */
  const sumar = (tareas, pre) => (tareas||[]).forEach((t, i)=>{
    if(t.aviso) return;
    const k = pre + i, partes = t.partes || [];
    if(partes.length){ total += partes.length;
      partes.forEach((_, j)=>{ if(hecha(k+"."+j)) hechos++; });
    } else { total += 1; if(hecha(k)) hechos++; }
  });

  const W = semanaDe(fechaSel);
  const NOMBRE_DIA = DIAS.find(x=>x[0]===W)[1];
  const ES_HOY = (fechaSel === DIA);

  if(puestoQueSeHace() === "tienda"){
    const P = DATOS.tienda[tab];
    if(tab === "cierre"){
      P.forEach((s, si)=>{ html += bloque(s.sec, s.tareas, si + "_"); sumar(s.tareas, si + "_"); });
      document.getElementById("sub").textContent = "Cierre · " + NOMBRE_DIA + " " + bonito(fechaSel);
    } else {
      const pre = tab[0] + "d";
      html += bloqueArreglar();
      /* las tareas de la tienda, en bloques numerados como la apertura (D-400).
         El Recuento Asador NO se esconde en un bloque: va siempre a la vista. */
      /* el recuento del asador va dentro de su bloque (el lunes, en «Lo de hoy»),
         como una tarea más (D-412) */
      const listaTienda = [
        { sec: "Lo de siempre · en este orden", tareas: P.rutina, pre: tab[0] + "r" },
        { sec: "Lo de hoy · " + NOMBRE_DIA, tareas: P.porDia[W] || [], pre: pre },
        { sec: "Antes de irse", tareas: P.antes, pre: tab[0] + "a" }
      ];
      const vTienda = vistaBloques(listaTienda, "tienda-" + tab);
      html += vTienda.html;
      /* si el recuento del lunes no se hizo, sigue pendiente toda la semana (D-412) */
      html += bloqueRecuentoPendiente();
      html += bloquePasadas();
      html += bloqueSinDia(pre);
      html += bloqueViene(fechaSel);
      html += bloqueRecuentoVer();
      listaTienda.forEach(b => sumar(b.tareas, b.pre));
      document.getElementById("sub").textContent =
        (tab === "manana" ? "Mañana" : "Tarde") + " · " + NOMBRE_DIA + " " + bonito(fechaSel) +
        (ES_HOY ? "" : "  (no es hoy)") +
        (vTienda.abierto ? " · bloque " + (Number(bloquesAbierto["tienda-" + tab]) + 1) : "");
    }
  } else {
    if(tab === "apertura"){
      const P = DATOS.coordinacion.apertura[patron];
      const bloques = P.bloques || [];
      /* los botones numerados y, dentro, su bloque (D-377) */
      const listaAp = bloques.map((b, bi)=>({ sec: b.sec, tareas: b.tareas, pre: patron + bi + "_" }));
      if(P.nota && !bloquesAbierto.apertura){
        html += `<div class="nota-patron"><b>${P.nombre}.</b> ${P.nota}</div>`;
      }
      const vAp = vistaBloques(listaAp, "apertura");
      html += vAp.html;
      listaAp.forEach(b => sumar(b.tareas, b.pre));
      document.getElementById("sub").textContent = "Apertura · " + P.nombre +
        (vAp.abierto ? " · bloque " + (Number(bloquesAbierto.apertura) + 1) : "");
    } else if(tab === "dia"){
      html += bloqueArreglar();
      const listaDia = [
        { sec: "Rutina · todos los días", tareas: DATOS.coordinacion.dia.rutina, pre: "dr" },
        { sec: "Lo de hoy · " + NOMBRE_DIA, tareas: DATOS.coordinacion.dia.porDia[W] || [], pre: "dd" }
      ];
      const vDia = vistaBloques(listaDia, "dia");
      html += vDia.html;
      html += bloquePasadas();
      html += bloqueSinDia("dd");
      html += bloqueViene(fechaSel);
      html += bloqueRecuentoVer();
      sumar(DATOS.coordinacion.dia.rutina, "dr");
      sumar(DATOS.coordinacion.dia.porDia[W], "dd");
      document.getElementById("sub").textContent = "El día · " + NOMBRE_DIA + " " + bonito(fechaSel) +
        (ES_HOY ? "" : "  (no es hoy)");
    } else {
      const listaCierre = DATOS.coordinacion.cierre.map((s, si)=>
        ({ sec: s.sec, tareas: s.tareas, pre: "c" + si + "_" }));
      const vCierre = vistaBloques(listaCierre, "cierre");
      html += vCierre.html;
      listaCierre.forEach(b => sumar(b.tareas, b.pre));
      document.getElementById("sub").textContent = "Cierre de coordinación" +
        (vCierre.abierto ? " · bloque " + (Number(bloquesAbierto.cierre) + 1) : "");
    }
  }

  /* que se lea también en la cabecera, no solo en la banda */
  if(prestado){
    const s = document.getElementById("sub");
    if(s) s.textContent = "TAREAS DE " +
      String(NOMBRE_PUESTO[prestado] || prestado).toUpperCase();
  }

  document.getElementById("cuerpo").innerHTML = html;
  /* el bocadillo de «¿seguro?» al borrar un encargo, encima de todo */
  pintaConfirmarBorrar();
  pintaPedidoPan();
  const pct = total ? Math.round(100 * hechos / total) : 0;
  document.getElementById("ptxt").textContent = hechos + " de " + total;
  document.getElementById("ppct").textContent = pct + " %";
  document.getElementById("pbar").style.width = pct + "%";

  const c = document.getElementById("cuerpo");
  const origenDe = (k) => (k.startsWith("arr") ? ARR[k] : (k.startsWith("pas") ? PAS[k] : null));


  /* los desplegables de opciones (el tipo de bollería) */
  c.querySelectorAll("[data-opciones]").forEach(sel=>{
    const k = sel.dataset.opciones;
    if(OPCIONES[k]) sel.value = OPCIONES[k];
    sel.addEventListener("change", ()=>{ OPCIONES[k] = sel.value; });
  });

  /* borrar un encargo (solo la gerencia) */
  document.querySelectorAll("[data-borrar-enc]").forEach(b=>{
    b.addEventListener("click", async e=>{
      e.stopPropagation();
      await encargoBorrar(b.dataset.borrarEnc);
    });
  });

  c.querySelectorAll(".parte").forEach(p=>{
    p.addEventListener("click", e=>{ e.stopPropagation();
      const pk = p.dataset.parte;
      const dueño = pk.startsWith("arr") ? ARR[pk.split(".")[0]]
                  : pk.startsWith("pas") ? PAS[pk.split(".")[0]] : null;
      if(dueño){
        const k2 = dueño.k + "." + pk.split(".")[1];
        tocarEn(dueño.f, k2, !hechaEn(dueño.f, k2));
        return;
      }
      tocar(pk, !hecha(pk)); });
  });

  /* el menú de «¿para cuándo lo pasas?» */
  c.querySelectorAll(".btn-pasar").forEach(b=>{
    b.addEventListener("click", e=>{
      e.stopPropagation();
      const k = b.dataset.pasar;
      PICK[k] = !PICK[k];
      pinta();
    });
  });
  c.querySelectorAll(".op-pasar").forEach(b=>{
    b.addEventListener("click", async e=>{
      e.stopPropagation();
      const clave = b.dataset.clave;
      let destino = null;
      try{ destino = JSON.parse(b.dataset.destino || "null"); }catch(_){ destino = null; }
      if(!clave || !destino){
        ponerSync("error", "No se pudo pasar: falta el destino");
        return;
      }
      Object.keys(PICK).forEach(x=>delete PICK[x]);
      await trasladar(clave, destino);
      pinta();                      /* el menú se cierra siempre, salga bien o mal */
    });
  });
  c.querySelectorAll(".inp-pasar").forEach(inp=>{
    inp.addEventListener("change", async e=>{
      const clave = inp.dataset.clave;
      if(!clave || !inp.value){
        ponerSync("error", "Elige un día");
        return;
      }
      Object.keys(PICK).forEach(x=>delete PICK[x]);
      await trasladar(clave, { f: inp.value, t: tab });
      pinta();
    });
  });
}

/* Manda el destino al servidor. */
async function trasladar(claveCompleta, destino){
  try{
    const r = await fetch("/api/trasladar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, clave: claveCompleta, destino: destino })
    });
    if(!r.ok) throw new Error("HTTP " + r.status);
    const d = await r.json();
    traslados = d.traslados || {};
    if(typeof d.version === "number") versionVista = d.version;
    ponerSync("ok", "Pasada");
  }catch(e){
    ponerSync("error", "No se pudo pasar · se reintenta");
  }
}

/* ------------------------------------------------------------------ novedades
   La Jefa crea, edita y consulta; tienda y coordinación solo las leen.
   Una novedad se publica cuando llega su fecha de inicio. */
async function cargarNovedades(){
  try{
    const r = await fetch("/api/novedades", {cache: "no-store"});
    if(!r.ok) return false;
    const d = await r.json();
    NOVEDADES = (d && Array.isArray(d.items)) ? d.items : [];
    NOVEDADES_CARGADAS = true;
    return true;
  }catch(e){
    NOVEDADES_CARGADAS = true;
    return false;
  }
}

function novedadOrden(a, b){
  return String(b.fechaInicio || "").localeCompare(String(a.fechaInicio || "")) ||
    String(b.creadoEl || "").localeCompare(String(a.creadoEl || ""));
}
function novedadFecha(f){
  const x = fechaBuena(f);
  return x ? bonito(x) + " de " + x.slice(0, 4) : "";
}
function novedadesPublicadas(){
  return (NOVEDADES || []).filter(n => String(n.fechaInicio || "") <= DIA).sort(novedadOrden);
}
function novCard(n, opciones){
  opciones = opciones || {};
  const futura = String(n.fechaInicio || "") > DIA;
  const img = n.imagen
    ? `<div class="nov-img"><img src="${escapaTexto(n.imagen)}" alt="Imagen de la novedad"></div>`
    : "";
  const badge = (opciones.verFuturas && futura)
    ? `<span class="nov-badge">Programada</span>` : "";
  const boton = opciones.editar
    ? `<div class="nov-card-pie"><button class="nov-btn-editar" type="button" ` +
      `onclick="novEditar('${escapaTexto(n.id)}')">✏️ Editar</button></div>`
    : "";
  return `<article class="nov-card">${img}<div class="nov-body">` +
    `<div class="nov-meta"><span class="nov-fecha">${escapaTexto(novedadFecha(n.fechaInicio))}</span>${badge}</div>` +
    `<h3>${escapaTexto(n.titulo || "Novedad")}</h3>` +
    `<p class="nov-texto">${escapaTexto(n.texto || "")}</p>${boton}</div></article>`;
}

function pintaNovedades(){
  const c = document.getElementById("cuerpo");
  if(quien.puesto === "gerencia" && !prestado){ pintaNovedadesJefa(); return; }
  const items = novedadesPublicadas();
  let html = `<h2 class="bloque">Novedades<small>lo último de Malato</small></h2>`;
  if(!items.length){
    html += `<div class="lista"><div class="aviso-item">Todavía no hay novedades publicadas. ` +
      `Cuando la Jefa publique alguna, aparecerá aquí.</div></div>`;
  } else {
    html += `<div class="nov-lista">` + items.map(n => novCard(n, {})).join("") + `</div>`;
  }
  c.innerHTML = html;
}

function pintaNovedadesJefa(){
  const c = document.getElementById("cuerpo");
  if(NOV_VISTA !== "form") NOV_FORM = null;
  const creando = NOV_VISTA === "form" && NOV_FORM && !NOV_FORM.id;
  const editando = NOV_VISTA === "form" && NOV_FORM && !!NOV_FORM.id;
  let html = `<h2 class="bloque">Novedades<small>lo que se cuenta al equipo</small></h2>` +
    `<div class="nov-acciones">` +
    `<button class="nov-accion${creando ? " activo" : ""}" type="button" onclick="novAbrirCrear()">` +
      `<span class="nov-accion-ico">✏️</span><b>Crear novedad</b></button>` +
    `<button class="nov-accion${(NOV_VISTA === "editar" || editando) ? " activo" : ""}" type="button" onclick="novAbrirEditar()">` +
      `<span class="nov-accion-ico">📝</span><b>Editar novedad</b></button>` +
    `<button class="nov-accion${NOV_VISTA === "listado" ? " activo" : ""}" type="button" onclick="novVerListado()">` +
      `<span class="nov-accion-ico">📋</span><b>Listado de novedades</b></button>` +
    `</div>`;

  if(NOV_VISTA === "listado"){
    const items = (NOVEDADES || []).slice().sort(novedadOrden);
    html += items.length
      ? `<div class="nov-lista">` + items.map(n => novCard(n, {verFuturas: true})).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">Todavía no hay novedades. Crea la primera ` +
        `para que el equipo la vea.</div></div>`;
  } else if(NOV_VISTA === "editar"){
    const items = (NOVEDADES || []).slice().sort(novedadOrden);
    html += items.length
      ? `<div class="nov-lista">` + items.map(n => novCard(n, {verFuturas: true, editar: true})).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">No hay novedades para editar.</div></div>`;
  } else if(NOV_VISTA === "form" && NOV_FORM){
    const f = NOV_FORM;
    const img = f.imagen
      ? `<img src="${escapaTexto(f.imagen)}" alt="Imagen de la novedad">`
      : `<span class="nov-sin-img">Sin imagen</span>`;
    html += `<div class="nov-form">` +
      `<label>Título<input id="nov-titulo" type="text" maxlength="120" ` +
        `value="${escapaTexto(f.titulo || "")}" placeholder="Ej.: Cesta de Navidad" ` +
        `oninput="novCampo('titulo', this.value)"></label>` +
      `<label>Texto descriptivo<textarea id="nov-texto" maxlength="5000" ` +
        `placeholder="Cuenta la novedad con el detalle que quieras..." ` +
        `oninput="novCampo('texto', this.value)">${escapaTexto(f.texto || "")}</textarea></label>` +
      `<label>Fecha de inicio<input id="nov-fecha" type="date" value="${escapaTexto(f.fechaInicio || DIA)}" ` +
        `onchange="novCampo('fechaInicio', this.value)"></label>` +
      `<div class="nov-img-campo"><span class="nov-etiqueta">Imagen</span>` +
        `<div class="nov-img-preview" id="nov-img-preview">${img}</div>` +
        `<div class="nov-file-botones"><label class="nov-file-btn">${f.imagen ? "Cambiar imagen" : "Subir imagen"}` +
          `<input type="file" accept="image/*" onchange="novLeerImagen(this)"></label>` +
          (f.imagen ? `<button class="nov-btn-quitar" type="button" onclick="novQuitarImagen()">Quitar imagen</button>` : "") +
        `</div></div>` +
      `<div class="nov-form-botones">` +
        `<button class="btn-add-2" type="button" onclick="novGuardar()">${f.id ? "Guardar cambios" : "Publicar novedad"}</button>` +
        `<button class="btn-add-2" type="button" onclick="novCancelar()">Cancelar</button>` +
        (f.id ? `<button class="nov-btn-quitar-novedad" type="button" onclick="novPedirQuitar()">Quitar novedad</button>` : "") +
      `</div>` +
      `<span class="nov-aviso" id="nov-aviso"></span>` +
      `</div>`;
  }
  const modal = NOV_BORRAR
    ? `<div class="conf-fondo" onclick="novCancelarQuitar()">` +
        `<div class="conf-caja" onclick="event.stopPropagation()">` +
          `<b class="conf-tit">¿Quitar esta novedad?</b>` +
          `<p class="conf-texto">Vas a quitar <b>${escapaTexto((NOV_FORM && NOV_FORM.titulo) || "esta novedad")}</b>.</p>` +
          `<p class="conf-aviso">No se puede deshacer.</p>` +
          `<div class="conf-botones">` +
            `<button class="conf-si" type="button" onclick="novConfirmarQuitar()">Sí, quitarla</button>` +
            `<button class="conf-no" type="button" onclick="novCancelarQuitar()">No, dejarla</button>` +
          `</div>` +
        `</div>` +
      `</div>`
    : "";
  c.innerHTML = html + modal;
}

function novAbrirCrear(){
  NOV_VISTA = "form";
  NOV_FORM = {id: "", titulo: "", texto: "", fechaInicio: DIA, imagen: ""};
  pinta();
}
function novAbrirEditar(){ NOV_VISTA = "editar"; NOV_FORM = null; pinta(); }
function novVerListado(){ NOV_VISTA = "listado"; NOV_FORM = null; pinta(); }
function novEditar(id){
  const n = (NOVEDADES || []).find(x => String(x.id) === String(id));
  if(!n) return;
  NOV_FORM = {id: n.id, titulo: n.titulo || "", texto: n.texto || "",
              fechaInicio: n.fechaInicio || DIA, imagen: n.imagen || ""};
  NOV_VISTA = "form";
  pinta();
}
function novCampo(campo, valor){ if(NOV_FORM) NOV_FORM[campo] = valor; }
function novCancelar(){ NOV_VISTA = "listado"; NOV_FORM = null; NOV_BORRAR = ""; pinta(); }
function novPedirQuitar(){
  if(!NOV_FORM || !NOV_FORM.id) return;
  NOV_BORRAR = NOV_FORM.id;
  pinta();
}
function novCancelarQuitar(){ NOV_BORRAR = ""; pinta(); }
async function novConfirmarQuitar(){
  const id = NOV_BORRAR || (NOV_FORM && NOV_FORM.id);
  if(!id) return;
  NOV_BORRAR = "";
  try{
    const r = await fetch("/api/novedades/borrar", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({quien: quien.id, id: id})
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || "No se pudo quitar");
    await cargarNovedades();
    NOV_VISTA = "listado"; NOV_FORM = null;
    pinta();
    ponerSync("ok", "Novedad quitada");
  }catch(e){
    pinta();
    novAviso("No se pudo quitar: " + e.message, true);
  }
}
function novAviso(msg, malo){
  const a = document.getElementById("nov-aviso");
  if(a){ a.textContent = msg || ""; a.classList.toggle("malo", !!malo); }
}
function novLeerImagen(input){
  const file = input && input.files && input.files[0];
  if(!file || !NOV_FORM) return;
  if(!/^image\//.test(file.type)){ novAviso("El archivo no es una imagen.", true); input.value = ""; return; }
  if(file.size > 12 * 1024 * 1024){ novAviso("La imagen es demasiado grande (máximo 12 MB).", true); input.value = ""; return; }
  const lector = new FileReader();
  lector.onload = function(){
    const img = new Image();
    img.onload = function(){
      const max = 1200;
      let w = img.naturalWidth || img.width, h = img.naturalHeight || img.height;
      if(w > max || h > max){ const k = Math.min(max / w, max / h); w = Math.round(w * k); h = Math.round(h * k); }
      try{
        const cv = document.createElement("canvas");
        cv.width = w; cv.height = h;
        const ctx = cv.getContext("2d");
        ctx.fillStyle = "#fff"; ctx.fillRect(0, 0, w, h);
        ctx.drawImage(img, 0, 0, w, h);
        NOV_FORM.imagen = cv.toDataURL("image/jpeg", 0.84);
      }catch(e){ NOV_FORM.imagen = String(lector.result || ""); }
      pinta();
    };
    img.onerror = function(){ novAviso("No se pudo leer la imagen.", true); };
    img.src = String(lector.result || "");
  };
  lector.onerror = function(){ novAviso("No se pudo leer la imagen.", true); };
  lector.readAsDataURL(file);
}
function novQuitarImagen(){
  if(NOV_FORM){ NOV_FORM.imagen = ""; pinta(); }
}
async function novGuardar(){
  if(!NOV_FORM) return;
  const titulo = String(NOV_FORM.titulo || "").trim();
  const texto = String(NOV_FORM.texto || "").trim();
  const fechaInicio = String(NOV_FORM.fechaInicio || "").trim();
  if(!titulo){ novAviso("Pon un título a la novedad.", true); return; }
  if(!texto){ novAviso("Escribe el texto descriptivo.", true); return; }
  if(!/^\d{4}-\d{2}-\d{2}$/.test(fechaInicio)){ novAviso("Elige una fecha de inicio válida.", true); return; }
  novAviso("Guardando...", false);
  try{
    const r = await fetch("/api/novedades", {
      method: "POST", headers: {"Content-Type": "application/json"},
      body: JSON.stringify({quien: quien.id, id: NOV_FORM.id || "", titulo, texto,
                            fechaInicio, imagen: NOV_FORM.imagen || ""})
    });
    const d = await r.json();
    if(!r.ok || !d.ok) throw new Error((d && d.error) || "No se pudo guardar");
    await cargarNovedades();
    NOV_VISTA = "listado";
    NOV_FORM = null;
    pinta();
    ponerSync("ok", "Novedad guardada");
  }catch(e){
    novAviso("No se pudo guardar: " + e.message, true);
  }
}

/* ------------------------------------------------------- RETIRADOS/CADUCADOS (D-424)
   Registro aparte de los productos que se sacan de la venta (caducados,
   rotos, retirados por el proveedor...). No descuenta stock ni toca marcas,
   recuentos ni el resto de la app.

   · La pantalla tiene DOS pestañas, para todo el mundo: «Nueva alta» (el
     formulario; la activa por defecto) y «Listado activo» (los no archivados).
   · Cualquier trabajadora apunta un retirado. Editar y archivar solo la Jefa
     y las coordinadoras, por su PUESTO REAL (quien.puesto), no por el
     «prestado» de «hacer de» otro puesto.
   · «Archivar» sustituye a «borrar»: el registro sigue guardado pero deja de
     salir en el «Listado activo» (archivado: true, con quién y cuándo), y el
     servidor le BORRA LA FOTO en el mismo acto.
   · La foto se elige con la cámara del móvil y se comprime en el cliente con
     canvas (lado mayor ~1000 px, JPEG ~0,6) antes de mandarla.
   · La lista llega del servidor del más viejo al más nuevo: se pinta al revés.
   · La Jefa y las coordinadoras tienen filtros: día (hoy / ayer / fecha),
     motivo y dónde se deja, con el total de apuntes y de unidades que se ven. */
const RET_MOTIVOS = [["caducado", "Caducado"], ["roto", "Roto"],
                     ["proveedor", "Retirado por proveedor"], ["otro", "Otro"]];
const RET_DESTINOS = [["camara", "Cámara"], ["fregadera", "Fregadera"], ["basura", "Basura"]];
const RET_MOTIVO_CLASE = { caducado: "cad", roto: "roto", proveedor: "prov", otro: "otro" };
const RET_LADO_FOTO = 1000;       /* lado mayor de la foto comprimida, en px */
const RET_CALIDAD_FOTO = 0.6;     /* calidad JPEG de la foto comprimida */

function retiradosGestion(){
  /* por el puesto de quien está en la app, NO por el «prestado» */
  return !!(quien && (quien.puesto === "gerencia" || quien.puesto === "coordinacion"));
}
function retMotivoTxt(c){
  const x = RET_MOTIVOS.find(m => m[0] === c);
  return x ? x[1] : String(c || "");
}
function retDestinoTxt(c){
  const x = RET_DESTINOS.find(m => m[0] === c);
  return x ? x[1] : String(c || "");
}
function retCantTxt(n){
  const v = Math.round((Number(n) || 0) * 100) / 100;
  return String(v).replace(".", ",");
}
function retFotoBuena(f){
  return (typeof f === "string" && /^data:image\/(jpeg|jpg|png);base64,/i.test(f)) ? f : "";
}
/* «2» o «2,5» o «2.5» -> 2 / 2.5. Cualquier otra cosa (0, negativa, texto) -> null */
function retNumero(v){
  const s = String(v == null ? "" : v).trim().replace(",", ".");
  if(!/^\d+(\.\d+)?$/.test(s)) return null;
  const n = Number(s);
  return (Number.isFinite(n) && n > 0) ? n : null;
}
/* D-427: coste unitario. Acepta 0 (a diferencia de la cantidad); vacío o
   texto no numérico → null. Se redondea a 2 decimales, como el servidor. */
function retCosteNumero(v){
  const s = String(v == null ? "" : v).trim().replace(",", ".");
  if(!/^\d+(\.\d+)?$/.test(s)) return null;
  const n = Number(s);
  return (Number.isFinite(n) && n >= 0) ? Math.round(n * 100) / 100 : null;
}
/* el coste unitario como se escribe en el formulario: «2» · «1,5» · «1,56» */
function retCosteTxt(n){
  return (n === null || n === undefined || n === "") ? "" : retCantTxt(n);
}
/* D-427: Total Coste de un retirado = cantidad × coste unitario. Devuelve
   null si el registro no lleva coste unitario (entonces no se enseña). */
function retCosteTotal(r){
  if(!r || r.costeUnitario === null || r.costeUnitario === undefined || r.costeUnitario === "") return null;
  const c = Number(r.costeUnitario);
  if(!Number.isFinite(c) || c < 0) return null;
  return Math.round((Number(r.cantidad) || 0) * c * 100) / 100;
}

/* ------------------------------------------------ el formulario (estado) */
function retLimpiarCampos(){
  retEditando = "";
  retProducto = ""; retCi = ""; retCantidad = "";
  retProveedor = ""; retCoste = "";
  retMotivo = "caducado"; retDestino = ""; retObs = "";
  retFoto = ""; retFotoOriginal = ""; retFotoQuitar = false;
  retAviso = ""; retGuardando = false;
}
/* al entrar en la pantalla: siempre «Nueva alta», limpia, filtros por defecto */
function retEmpezarAlta(){
  retLimpiarCampos();
  retPestana = "alta";
  retVolverA = "listado";
  retVerFoto = ""; retAArchivar = ""; retAQuitar = "";
  retRecAbierto = ""; retRecAviso = ""; retRecGuardando = false;
  retRecFecha = ""; retRecHechoPor = ""; retRecMotivo = ""; retRecRespuesta = ""; retRecPrevista = "";
  retFiltroMotivo = ""; retFiltroDestino = "";
}
function retCampo(campo, valor){
  if(campo === "producto") retProducto = valor;
  else if(campo === "ci") retCi = valor;
  else if(campo === "cantidad") retCantidad = valor;
  else if(campo === "motivo") retMotivo = valor;
  else if(campo === "obs") retObs = valor;
  else if(campo === "proveedor") retProveedor = valor;
  else if(campo === "coste") retCoste = valor;
  retAviso = "";
  /* que el aviso de error desaparezca en cuanto se empieza a corregir */
  const a = document.getElementById("ret-aviso");
  if(a){ a.hidden = true; a.textContent = ""; }
}

/* ------------------------------------------------ las tres pestañas:
   «Nueva alta» · «Listado activo» · «Reclamados» */
function retVerPestana(p){
  /* al salir de una edición sin guardar, el formulario vuelve a estar limpio */
  if(retEditando) retLimpiarCampos();
  retPestana = (p === "listado" || p === "reclamados") ? p : "alta";
  retVerFoto = ""; retAArchivar = ""; retAQuitar = "";
  retRecAbierto = ""; retRecAviso = ""; retRecGuardando = false;
  retAviso = "";
  pinta();
  try{ window.scrollTo(0, 0); }catch(e){}
}

/* ------------------------------------------------ destinos y foto */
function retElegirDestino(c){
  if(!RET_DESTINOS.some(d => d[0] === c)) return;
  retDestino = c;
  retAviso = "";
  pinta();
}
/* La foto se comprime EN EL CLIENTE: lado mayor ~1000 px y JPEG ~0,6.
   Así una foto de cámara de varios MB cabe de sobra en el registro. */
function retLeerFoto(input){
  const file = input && input.files && input.files[0];
  if(!file) return;
  if(!/^image\//.test(String(file.type || ""))){
    retAviso = "El archivo no es una imagen.";
    pinta();
    return;
  }
  const lector = new FileReader();
  lector.onload = function(){
    const img = new Image();
    img.onload = function(){
      let w = img.naturalWidth || img.width || 0;
      let h = img.naturalHeight || img.height || 0;
      if(!w || !h){ retAviso = "No se pudo leer la imagen."; pinta(); return; }
      const lado = Math.max(w, h);
      if(lado > RET_LADO_FOTO){
        const k = RET_LADO_FOTO / lado;
        w = Math.max(1, Math.round(w * k));
        h = Math.max(1, Math.round(h * k));
      }
      try{
        const cv = document.createElement("canvas");
        cv.width = w; cv.height = h;
        const ctx = cv.getContext("2d");
        ctx.fillStyle = "#fff";             /* fondo blanco: los PNG con transparencia no salen negros */
        ctx.fillRect(0, 0, w, h);
        ctx.drawImage(img, 0, 0, w, h);
        retFoto = cv.toDataURL("image/jpeg", RET_CALIDAD_FOTO);
        retFotoQuitar = false;               /* si se había quitado la vieja, ahora hay una nueva */
        retAviso = "";
      }catch(e){
        retAviso = "No se pudo preparar la foto: " + (e.message || "error");
      }
      pinta();
    };
    img.onerror = function(){ retAviso = "No se pudo leer la imagen."; pinta(); };
    img.src = String(lector.result || "");
  };
  lector.onerror = function(){ retAviso = "No se pudo leer la imagen."; pinta(); };
  lector.readAsDataURL(file);
}
function retQuitarFoto(){
  retFoto = "";
  retFotoQuitar = true;     /* al guardar la edición se manda foto: null */
  retAviso = "";
  pinta();
}

/* ------------------------------------------------ editar (Jefa y coordinación) */
function retEditar(id){
  if(!retiradosGestion()) return;
  const r = (retirados || []).find(x => String(x.id) === String(id));
  if(!r || r.archivado){
    toast("Ese retirado ya no está en el listado activo", true);
    return;
  }
  retEditando = String(r.id);
  retProducto = r.producto || "";
  retCi = r.ci || "";
  retCantidad = retCantTxt(r.cantidad);
  retProveedor = r.proveedor || "";
  retCoste = retCosteTxt(r.costeUnitario);
  retMotivo = RET_MOTIVOS.some(m => m[0] === r.motivo) ? r.motivo : "otro";
  retDestino = RET_DESTINOS.some(d => d[0] === r.destino) ? r.destino : "";
  retObs = r.obs || "";
  retFotoOriginal = retFotoBuena(r.foto);
  retFoto = retFotoOriginal;
  retFotoQuitar = false;
  retVerFoto = ""; retAArchivar = ""; retAQuitar = ""; retAviso = "";
  retRecAbierto = ""; retRecAviso = "";
  retVolverA = (r.reclamado === true) ? "reclamados" : "listado";
  retPestana = "alta";
  pinta();
  llevarA("#ret-form");
  setTimeout(function(){ try{ const el = document.getElementById("ret-producto"); if(el) el.focus(); }catch(e){} }, 140);
}
function retCancelarEdicion(){
  const volver = retVolverA || "listado";
  retLimpiarCampos();
  retVolverA = "listado";
  retPestana = volver;
  pinta();
}

/* ------------------------------------------------ archivar (Jefa y coordinación)
   «Archivar» sustituye a «borrar»: el registro deja de salir en el listado
   activo y el servidor le borra la foto. Antes de hacerlo se pregunta. */
function retPedirArchivar(id){
  if(!retiradosGestion()) return;
  retAArchivar = String(id || "");
  retAviso = "";
  pinta();
}
function retCancelarArchivar(){
  retAArchivar = "";
  pinta();
}
function retConfirmarArchivarHtml(){
  const r = (retirados || []).find(x => String(x.id) === String(retAArchivar));
  if(!r) return "";
  return `<div class="conf-fondo" id="ret-confirmar" onclick="retCancelarArchivar()">` +
    `<div class="conf-caja" onclick="event.stopPropagation()">` +
      `<b class="conf-tit">¿Archivar este retirado?</b>` +
      `<p class="conf-texto">Vas a archivar <b>${escapaTexto(r.producto)}</b>` +
        `${r.cantidad !== undefined ? " (" + retCantTxt(r.cantidad) + ")" : ""}.</p>` +
      `<p class="conf-aviso">Dejará de salir de ${r.reclamado === true ? "Reclamados" : "el Listado activo"}` +
        `${r.foto ? " y se borrará su foto" : ""}. No se puede deshacer.</p>` +
      `<div class="conf-botones">` +
        `<button class="conf-si" type="button" onclick="retConfirmarArchivar()">Sí, archivarlo</button>` +
        `<button class="conf-no" type="button" onclick="retCancelarArchivar()">No, dejarlo</button>` +
      `</div>` +
    `</div></div>`;
}
async function retConfirmarArchivar(){
  if(!retiradosGestion()) return;
  const id = retAArchivar;
  if(!id) return;
  retAArchivar = "";
  retAviso = "";
  ponerSync("trabajando", "Archivando el retirado…");
  try{
    const r = await fetch("/api/retirado-archivar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: id, quien: quien.id })
    });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    if(Array.isArray(d.retirados)) retirados = d.retirados;
    else if(d.retirado){
      retirados = (retirados || []).map(x => String(x.id) === String(id) ? d.retirado : x);
    }
    if(retEditando === id) retLimpiarCampos();
    if(retVerFoto === id) retVerFoto = "";
    if(String(retRecAbierto) === String(id)) { retRecAbierto = ""; retRecAviso = ""; }
    ponerSync("ok", "Retirado archivado");
  }catch(e){
    retAviso = "No se pudo archivar: " + (e.message || "error");
    ponerSync("error", "No se pudo archivar: " + (e.message || "error"));
  }
  pinta();
}

/* ------------------------------------------------ listado: filtros y filas */
/* Los retirados se ordenan por el momento en que se apuntaron (fecha de
   entrada): el más nuevo arriba. `creadoEl` es el momento exacto; si un
   registro antiguo no lo tuviera, se usa la fecha y la hora. */
function retOrdenEntrada(r){
  const c = String((r && r.creadoEl) || "");
  if(c) return c;
  return String((r && r.fecha) || "") + "T" + String((r && r.hora) || "00:00") + ":00";
}
/* Listado activo: todos los retirados activos (de cualquier día), sin
   reclamar, ordenados por fecha de entrada (más nuevo arriba). */
function retiradosVisibles(){
  const gestion = retiradosGestion();
  return (retirados || []).filter(r => {
    if(!r || r.archivado === true) return false;
    if(r.reclamado === true) return false;   /* los reclamados van a su pestaña */
    if(gestion){
      if(retFiltroMotivo && r.motivo !== retFiltroMotivo) return false;
      if(retFiltroDestino && r.destino !== retFiltroDestino) return false;
    }
    return true;
  }).sort((a, b) => retOrdenEntrada(b).localeCompare(retOrdenEntrada(a)));
}
/* Reclamados: todos los reclamados (de cualquier día), también por fecha de
   entrada, más nuevo arriba. */
function retiradosReclamados(){
  return (retirados || []).filter(r => r && r.reclamado === true && r.archivado !== true)
    .sort((a, b) => retOrdenEntrada(b).localeCompare(retOrdenEntrada(a)));
}
function retFiltroCampo(cual, v){
  if(cual === "motivo") retFiltroMotivo = RET_MOTIVOS.some(m => m[0] === v) ? v : "";
  else retFiltroDestino = RET_DESTINOS.some(d => d[0] === v) ? v : "";
  retVerFoto = ""; retAArchivar = "";
  pinta();
}
function retVerLaFoto(id){
  retVerFoto = (String(retVerFoto) === String(id)) ? "" : String(id);
  pinta();
}
function retFiltrosHtml(){
  const motivos = `<option value="">Todos los motivos</option>` +
    RET_MOTIVOS.map(m => `<option value="${m[0]}"${retFiltroMotivo === m[0] ? " selected" : ""}>${m[1]}</option>`).join("");
  const destinos = `<option value="">Dónde sea</option>` +
    RET_DESTINOS.map(d => `<option value="${d[0]}"${retFiltroDestino === d[0] ? " selected" : ""}>${d[1]}</option>`).join("");
  return `<div class="ret-filtros" id="ret-filtros">` +
    `<div class="ret-filtro-fila">` +
      `<select id="ret-filtro-motivo" aria-label="Filtrar por motivo" onchange="retFiltroCampo('motivo', this.value)">${motivos}</select>` +
      `<select id="ret-filtro-destino" aria-label="Filtrar por dónde se deja" onchange="retFiltroCampo('destino', this.value)">${destinos}</select>` +
    `</div>` +
    `</div>`;
}
/* ------------------------------------------------ reclamar un retirado (D-428)
   La casilla «Reclamado» del Listado activo abre la ficha. Al guardarla, el
   retirado pasa a la pestaña Reclamados. Cualquier trabajador puede apuntar
   la reclamación (igual que el alta); después solo la Jefa, coordinación o
   quien la apuntó (`recPor`) pueden cambiarla o quitarla. */
function retFechaTxt(f){
  const s = String(f || "");
  if(!/^\d{4}-\d{2}-\d{2}$/.test(s)) return s || "—";
  return s.slice(8, 10) + "/" + s.slice(5, 7) + "/" + s.slice(0, 4);
}
function retPuedeEditarReclamo(r){
  if(!r || r.reclamado !== true) return false;
  /* La reclamación es de gestión: Jefa o coordinación. Tienda solo apunta. */
  return retiradosGestion();
}
function retRecMarcaHtml(r){
  const abierta = String(retRecAbierto) === String(r.id);
  const idAttr = escapaTexto(r.id);
  return `<label class="ret-rec-marca">` +
    `<input type="checkbox" data-id="${idAttr}" ` +
      `onchange="retAbrirReclamo(this.dataset.id, this.checked)"${abierta ? " checked" : ""}>` +
    `<span>Reclamado</span></label>`;
}
function retRecInfoHtml(r){
  const prevista = r.recPrevista ? retFechaTxt(r.recPrevista) : "Sin fecha prevista";
  const audit = `Apuntada por ${escapaTexto(nombreDe(r.recPor) || r.recPor || "—")}` +
    (r.recDia ? ` el ${retFechaTxt(r.recDia)}` : "") +
    (r.recHora ? ` a las ${escapaTexto(r.recHora)}` : "") +
    (r.recEditadoPor ? ` · cambiada por ${escapaTexto(nombreDe(r.recEditadoPor) || r.recEditadoPor)}` : "");
  return `<div class="ret-rec-info">` +
    `<div class="ret-rec-info-tit"><b>Reclamación</b><span class="ret-chip recl">Reclamado</span></div>` +
    `<div class="ret-rec-grid">` +
      `<div><span>Fecha</span><b>${escapaTexto(retFechaTxt(r.recFecha))}</b></div>` +
      `<div><span>Quién la realizó</span><b>${escapaTexto(r.recHechoPor || "—")}</b></div>` +
      `<div><span>Fecha prevista de cobro/devolución</span><b>${escapaTexto(prevista)}</b></div>` +
    `</div>` +
    `<div class="ret-rec-linea"><span>Motivo</span><p>${escapaTexto(r.recMotivo || "—")}</p></div>` +
    `<div class="ret-rec-linea"><span>Respuesta del proveedor</span>` +
      `<p>${r.recRespuesta ? escapaTexto(r.recRespuesta) : "Todavía sin respuesta."}</p></div>` +
    `<div class="ret-rec-aud">${audit}</div>` +
  `</div>`;
}
function retRecFormHtml(r){
  const editando = !!(r && r.reclamado === true);
  const aviso = `<div id="ret-rec-aviso" class="ret-aviso"${retRecAviso ? "" : " hidden"}>${escapaTexto(retRecAviso)}</div>`;
  return `<div class="ret-reclamo" id="ret-rec-form">` +
    `<b class="ret-rec-tit">${editando ? "Editar la reclamación" : "Ficha de la reclamación"}</b>` +
    `<p class="ret-rec-ayuda">Al guardarla, el retirado pasa a la pestaña <b>Reclamados</b>.</p>` +
    `<div class="ret-dos">` +
      `<div class="ret-campo"><label for="ret-rec-fecha">Fecha de la reclamación</label>` +
        `<input type="date" id="ret-rec-fecha" value="${escapaTexto(retRecFecha)}" ` +
          `oninput="retCampoRec('fecha', this.value)" onchange="retCampoRec('fecha', this.value)"></div>` +
      `<div class="ret-campo"><label for="ret-rec-hecho-por">Quién la realizó</label>` +
        `<input type="text" id="ret-rec-hecho-por" maxlength="80" autocomplete="off" ` +
          `placeholder="Nombre" value="${escapaTexto(retRecHechoPor)}" ` +
          `oninput="retCampoRec('hechoPor', this.value)"></div>` +
    `</div>` +
    `<div class="ret-campo"><label for="ret-rec-motivo">Breve descripción del motivo</label>` +
      `<textarea id="ret-rec-motivo" rows="2" maxlength="300" ` +
        `placeholder="Qué pasó y por qué se reclama" ` +
        `oninput="retCampoRec('motivo', this.value)">${escapaTexto(retRecMotivo)}</textarea></div>` +
    `<div class="ret-campo"><label for="ret-rec-respuesta">Respuesta del proveedor</label>` +
      `<textarea id="ret-rec-respuesta" rows="2" maxlength="300" ` +
        `placeholder="Opcional · lo que conteste el proveedor" ` +
        `oninput="retCampoRec('respuesta', this.value)">${escapaTexto(retRecRespuesta)}</textarea></div>` +
    `<div class="ret-campo"><label for="ret-rec-prevista">Fecha prevista de cobro/devolución</label>` +
      `<input type="date" id="ret-rec-prevista" value="${escapaTexto(retRecPrevista)}" ` +
        `oninput="retCampoRec('prevista', this.value)" onchange="retCampoRec('prevista', this.value)"></div>` +
    aviso +
    `<div class="ret-rec-botones">` +
      `<button class="ret-guardar" id="ret-rec-guardar" type="button" ` +
        `onclick="retGuardarReclamo()"${retRecGuardando ? " disabled" : ""}>` +
        `${editando ? "Guardar la reclamación" : "Guardar y marcar como reclamado"}</button>` +
      `<button class="ret-cancelar" type="button" onclick="retCerrarReclamo()">Cancelar</button>` +
    `</div>` +
  `</div>`;
}
function retAbrirReclamo(id, abierto){
  if(!retiradosGestion()) return;
  const r = (retirados || []).find(x => String(x.id) === String(id));
  if(!r || r.archivado === true || r.reclamado === true){
    retRecAbierto = ""; pinta(); return;
  }
  if(!abierto){
    retRecAbierto = ""; retRecAviso = ""; retRecGuardando = false; pinta(); return;
  }
  retRecAbierto = String(r.id);
  retRecFecha = DIA || new Date().toLocaleDateString("en-CA");
  retRecHechoPor = nombreDe(quien.id) || (quien.ini || "");
  retRecMotivo = ""; retRecRespuesta = ""; retRecPrevista = "";
  retRecAviso = ""; retRecGuardando = false;
  pinta();
  llevarA("#ret-rec-form");
}
function retCerrarReclamo(){
  retRecAbierto = ""; retRecAviso = ""; retRecGuardando = false;
  pinta();
}
function retCampoRec(campo, valor){
  if(campo === "fecha") retRecFecha = valor;
  else if(campo === "hechoPor") retRecHechoPor = valor;
  else if(campo === "motivo") retRecMotivo = valor;
  else if(campo === "respuesta") retRecRespuesta = valor;
  else if(campo === "prevista") retRecPrevista = valor;
  retRecAviso = "";
  const a = document.getElementById("ret-rec-aviso");
  if(a){ a.hidden = true; a.textContent = ""; }
}
async function retGuardarReclamo(){
  if(retRecGuardando || !quien) return;
  if(!retiradosGestion()){ toast("Solo la Jefa y las coordinadoras pueden reclamar.", true); return; }
  const id = retRecAbierto;
  const r = (retirados || []).find(x => String(x.id) === String(id));
  if(!r){ retRecAbierto = ""; pinta(); return; }
  const fecha = String(retRecFecha || "").trim();
  const hechoPor = String(retRecHechoPor || "").trim();
  const motivo = String(retRecMotivo || "").trim();
  const respuesta = String(retRecRespuesta || "").trim();
  const prevista = String(retRecPrevista || "").trim();
  const avisa = (msg) => {
    retRecAviso = msg;
    toast(msg, true);
    pinta();
    const a = document.getElementById("ret-rec-aviso");
    if(a) llevarA(a);
  };
  if(!/^\d{4}-\d{2}-\d{2}$/.test(fecha)) return avisa("Pon la fecha de la reclamación.");
  if(!hechoPor) return avisa("Escribe quién realizó la reclamación.");
  if(!motivo) return avisa("Escribe el motivo de la reclamación.");
  if(prevista && !/^\d{4}-\d{2}-\d{2}$/.test(prevista)) return avisa("La fecha prevista no es válida.");
  if(r.reclamado === true && !retPuedeEditarReclamo(r)){
    return avisa("Solo la Jefa, coordinación o quien la apuntó pueden cambiar la reclamación.");
  }
  retRecGuardando = true; retRecAviso = "";
  pinta();
  ponerSync("trabajando", "Guardando la reclamación…");
  try{
    const resp = await fetch("/api/retirado-reclamar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id, fecha: fecha, hechoPor: hechoPor,
                             motivo: motivo, respuesta: respuesta, prevista: prevista })
    });
    const d = await resp.json().catch(() => ({}));
    if(!resp.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + resp.status));
    if(Array.isArray(d.retirados)) retirados = d.retirados;
    else if(d.retirado){
      const i = (retirados || []).findIndex(x => String(x.id) === String(d.retirado.id));
      if(i >= 0) retirados[i] = d.retirado;
      else retirados = (retirados || []).concat([d.retirado]);
    }
    retRecGuardando = false; retRecAbierto = "";
    retRecFecha = ""; retRecHechoPor = ""; retRecMotivo = ""; retRecRespuesta = ""; retRecPrevista = "";
    retRecAviso = "";
    retVerFoto = ""; retAArchivar = ""; retAQuitar = "";
    ponerSync("ok", "Reclamación guardada");
    toast("Reclamado: ya está en la pestaña Reclamados");
  }catch(e){
    retRecGuardando = false;
    retRecAviso = "No se pudo guardar la reclamación: " + (e.message || "error");
    ponerSync("error", "No se pudo guardar la reclamación");
  }
  pinta();
}
function retEditarReclamo(id){
  const r = (retirados || []).find(x => String(x.id) === String(id));
  if(!r || r.reclamado !== true) return;
  if(!retPuedeEditarReclamo(r)){
    toast("Solo la Jefa, coordinación o quien la apuntó pueden cambiar la reclamación.", true);
    return;
  }
  retRecAbierto = String(r.id);
  retRecFecha = r.recFecha || DIA || new Date().toLocaleDateString("en-CA");
  retRecHechoPor = r.recHechoPor || "";
  retRecMotivo = r.recMotivo || "";
  retRecRespuesta = r.recRespuesta || "";
  retRecPrevista = r.recPrevista || "";
  retRecAviso = ""; retRecGuardando = false; retAQuitar = "";
  pinta();
  llevarA("#ret-rec-form");
}
function retPedirQuitarReclamo(id){
  const r = (retirados || []).find(x => String(x.id) === String(id));
  if(!r || r.reclamado !== true) return;
  if(!retPuedeEditarReclamo(r)){
    toast("Solo la Jefa, coordinación o quien la apuntó pueden quitar la reclamación.", true);
    return;
  }
  retRecAbierto = ""; retRecAviso = ""; retAQuitar = String(r.id); retAviso = "";
  pinta();
}
function retCancelarQuitarReclamo(){
  retAQuitar = "";
  pinta();
}
function retQuitarReclamoHtml(){
  const r = (retirados || []).find(x => String(x.id) === String(retAQuitar));
  if(!r) return "";
  return `<div class="conf-fondo" id="ret-confirmar-quitar" onclick="retCancelarQuitarReclamo()">` +
    `<div class="conf-caja" onclick="event.stopPropagation()">` +
      `<b class="conf-tit">¿Quitar la reclamación?</b>` +
      `<p class="conf-texto"><b>${escapaTexto(r.producto)}</b> volverá al Listado activo.</p>` +
      `<p class="conf-aviso">Se borrarán los datos de la reclamación (motivo, respuesta y fecha prevista).</p>` +
      `<div class="conf-botones">` +
        `<button class="conf-si" type="button" onclick="retConfirmarQuitarReclamo()">Sí, quitarla</button>` +
        `<button class="conf-no" type="button" onclick="retCancelarQuitarReclamo()">No, dejarla</button>` +
      `</div>` +
    `</div></div>`;
}
async function retConfirmarQuitarReclamo(){
  if(!quien) return;
  const id = retAQuitar;
  if(!id) return;
  retAQuitar = ""; retAviso = "";
  ponerSync("trabajando", "Quitando la reclamación…");
  try{
    const resp = await fetch("/api/retirado-desreclamar", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quien: quien.id, id: id })
    });
    const d = await resp.json().catch(() => ({}));
    if(!resp.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + resp.status));
    if(Array.isArray(d.retirados)) retirados = d.retirados;
    else if(d.retirado){
      retirados = (retirados || []).map(x => String(x.id) === String(id) ? d.retirado : x);
    }
    if(String(retRecAbierto) === String(id)) { retRecAbierto = ""; retRecAviso = ""; }
    ponerSync("ok", "Reclamación quitada");
    toast("Vuelve al Listado activo");
  }catch(e){
    retAviso = "No se pudo quitar la reclamación: " + (e.message || "error");
    ponerSync("error", "No se pudo quitar la reclamación");
  }
  pinta();
}

function retFila(r, conFecha){
  const gestion = retiradosGestion();
  const idAttr = escapaTexto(r.id);
  const motivoCl = RET_MOTIVO_CLASE[r.motivo] || "otro";
  const foto = retFotoBuena(r.foto);
  const cu = (r.costeUnitario === null || r.costeUnitario === undefined || r.costeUnitario === "")
    ? null : Number(r.costeUnitario);
  const totalCoste = retCosteTotal(r);
  const nombreApunto = nombreDe(r.quien) || escapaTexto(r.quien || "");
  const editado = r.qEdit
    ? ` · editado por ${escapaTexto(nombreDe(r.qEdit) || r.qEdit)}` +
      (r.hEdit ? " " + escapaTexto(r.hEdit) : "")
    : "";
  const esReclamado = r.reclamado === true;
  const recAbierta = String(retRecAbierto) === String(r.id);
  const fotoHtml = foto
    ? `<button class="ret-foto-btn" type="button" data-id="${idAttr}" ` +
        `onclick="retVerLaFoto(this.dataset.id)" title="Ver la foto" aria-label="Ver la foto">` +
        `<img class="ret-foto-thumb" src="${escapaTexto(foto)}" alt="Foto de ${escapaTexto(r.producto)}">` +
        `<span>📷 foto</span></button>` +
      (String(retVerFoto) === String(r.id)
        ? `<div class="ret-foto-ver"><img src="${escapaTexto(foto)}" ` +
          `alt="Foto de ${escapaTexto(r.producto)}"></div>`
        : "")
    : "";
  const acciones = gestion
    ? `<div class="ret-acc">` +
        `<button class="ret-editar" type="button" data-id="${idAttr}" ` +
          `onclick="retEditar(this.dataset.id)">✎ Editar</button>` +
        `<button class="ret-archivar" type="button" data-id="${idAttr}" ` +
          `onclick="retPedirArchivar(this.dataset.id)">🗄 Archivar</button>` +
      `</div>`
    : "";
  let reclamo = "";
  if(esReclamado){
    reclamo = retRecInfoHtml(r) +
      (recAbierta ? retRecFormHtml(r) : "") +
      (!recAbierta && retPuedeEditarReclamo(r)
        ? `<div class="ret-rec-acc">` +
            `<button type="button" class="ret-rec-editar" data-id="${idAttr}" ` +
              `onclick="retEditarReclamo(this.dataset.id)">✎ Editar reclamación</button>` +
            `<button type="button" class="ret-rec-quitar" data-id="${idAttr}" ` +
              `onclick="retPedirQuitarReclamo(this.dataset.id)">↩ Quitar reclamación</button>` +
          `</div>`
        : "");
  } else if(gestion){
    /* La casilla Reclamado solo la ven y la usan Jefa y coordinación. */
    reclamo = retRecMarcaHtml(r) + (recAbierta ? retRecFormHtml(r) : "");
  }
  const cuando = (conFecha && r.fecha ? retFechaTxt(r.fecha) + " · " : "") +
    escapaTexto(r.hora || "") + " · " + nombreApunto + editado;
  return `<article class="ret-reg${String(retEditando) === String(r.id) ? " ret-editando" : ""}` +
      `${esReclamado ? " ret-reclamado" : ""}" data-id="${idAttr}">` +
    `<div class="ret-top"><b class="ret-prod">${escapaTexto(r.producto)}</b>` +
      (r.ci ? `<span class="ret-ci">C.I. ${escapaTexto(r.ci)}</span>` : "") +
      `<span class="ret-cant">${retCantTxt(r.cantidad)}</span></div>` +
    `<div class="ret-chips">` +
      `<span class="ret-chip ${motivoCl}">${escapaTexto(retMotivoTxt(r.motivo))}</span>` +
      `<span class="ret-chip dest">→ ${escapaTexto(retDestinoTxt(r.destino))}</span></div>` +
    (r.obs ? `<div class="ret-obs">${escapaTexto(r.obs)}</div>` : "") +
    (r.proveedor ? `<div class="ret-prov">Proveedor: <b>${escapaTexto(r.proveedor)}</b></div>` : "") +
    (totalCoste === null ? "" :
      `<div class="ret-coste">` +
        `<span>Coste unitario: <b>${euros(cu)}</b></span> ` +
        `<span class="ret-total-coste">Total Coste: <b>${euros(totalCoste)}</b></span>` +
      `</div>`) +
    `<div class="ret-meta">${cuando}</div>` +
    reclamo +
    fotoHtml + acciones +
    `</article>`;
}
/* ------------------------------------------------ el formulario (pintado) */
function retFormHtml(){
  const editando = !!retEditando;
  const rEdit = editando ? (retirados || []).find(x => String(x.id) === String(retEditando)) : null;
  const foto = retFotoBuena(retFoto);
  const destinos = RET_DESTINOS.map(d =>
    `<button class="ret-dest${retDestino === d[0] ? " on" : ""}" type="button" data-dest="${d[0]}" ` +
      `aria-pressed="${retDestino === d[0] ? "true" : "false"}" ` +
      `onclick="retElegirDestino('${d[0]}')">${d[1]}</button>`).join("");
  const motivos = RET_MOTIVOS.map(m =>
    `<option value="${m[0]}"${retMotivo === m[0] ? " selected" : ""}>${m[1]}</option>`).join("");
  /* el input de la foto: en el móvil abre la cámara (capture="environment") */
  const inputFoto = `<input type="file" id="ret-foto" accept="image/*" capture="environment" ` +
    `aria-label="Foto (opcional)" onchange="retLeerFoto(this)">`;
  const fotoCampo = foto
    ? `<img class="ret-foto-prev" id="ret-foto-prev" src="${escapaTexto(foto)}" alt="Foto elegida">` +
      `<label class="ret-cam">📷 Cambiar foto${inputFoto}</label>` +
      `<button class="ret-quitar-foto" id="ret-quitar-foto" type="button" ` +
        `onclick="retQuitarFoto()">Quitar foto</button>`
    : `<label class="ret-cam">📷 Hacer foto${inputFoto}</label>` +
      `<small>desde la cámara del móvil · se comprime sola</small>`;
  const aviso = `<div id="ret-aviso" class="ret-aviso"${retAviso ? "" : " hidden"}>${escapaTexto(retAviso)}</div>`;
  return `<div class="ret-form" id="ret-form">` +
    (editando
      ? `<div class="ret-editando-aviso">✎ Editando el retirado de ` +
        `${escapaTexto((rEdit && rEdit.producto) || retProducto || "")} · ` +
        `lo apuntó ${escapaTexto(nombreDe((rEdit && rEdit.quien) || "") || "—")}. ` +
        `El registro seguirá siendo suyo.</div>`
      : "") +
    `<div class="ret-dos">` +
      `<div class="ret-campo"><label for="ret-producto">Producto</label>` +
        `<input type="text" id="ret-producto" maxlength="120" autocomplete="off" ` +
          `placeholder="Ej.: Pechuga de pollo" value="${escapaTexto(retProducto)}" ` +
          `oninput="retCampo('producto', this.value)"></div>` +
      `<div class="ret-campo"><label for="ret-ci">C.I.</label>` +
        `<input type="text" id="ret-ci" maxlength="40" autocomplete="off" ` +
          `placeholder="01933" value="${escapaTexto(retCi)}" ` +
          `oninput="retCampo('ci', this.value)"></div>` +
    `</div>` +
    `<div class="ret-dos">` +
      `<div class="ret-campo"><label for="ret-cantidad">Cantidad</label>` +
        `<input type="text" id="ret-cantidad" inputmode="decimal" autocomplete="off" ` +
          `placeholder="2 o 1,5" value="${escapaTexto(retCantidad)}" ` +
          `oninput="retCampo('cantidad', this.value)"></div>` +
      `<div class="ret-campo"><label for="ret-motivo">Motivo</label>` +
        `<select id="ret-motivo" onchange="retCampo('motivo', this.value)">${motivos}</select></div>` +
    `</div>` +
    `<div class="ret-campo"><label>¿Dónde se deja?</label>` +
      `<div class="ret-destinos">${destinos}</div></div>` +
    `<div class="ret-campo"><label for="ret-obs">Observaciones</label>` +
      `<textarea id="ret-obs" rows="2" maxlength="500" placeholder="Lo que haga falta saber" ` +
        `oninput="retCampo('obs', this.value)">${escapaTexto(retObs)}</textarea></div>` +
    /* D-427: proveedor y coste unitario, debajo de las observaciones y antes
       de la foto. Son opcionales: lo normal es que los complete la Jefa o
       coordinación con «Editar»; tienda puede apuntar sin ellos. */
    `<div class="ret-dos">` +
      `<div class="ret-campo"><label for="ret-proveedor">Proveedor</label>` +
        `<input type="text" id="ret-proveedor" maxlength="60" autocomplete="off" ` +
          `placeholder="Opcional · ej.: Zuaza" value="${escapaTexto(retProveedor)}" ` +
          `oninput="retCampo('proveedor', this.value)"></div>` +
      `<div class="ret-campo"><label for="ret-coste">Coste unitario (€)</label>` +
        `<input type="text" id="ret-coste" inputmode="decimal" autocomplete="off" ` +
          `placeholder="Opcional · ej.: 1,50" value="${escapaTexto(retCoste)}" ` +
          `oninput="retCampo('coste', this.value)"></div>` +
    `</div>` +
    `<p class="ret-nota">Proveedor y coste unitario son <b>opcionales</b>: ` +
      `lo normal es que los complete la Jefa o coordinación con «Editar».</p>` +
    `<div class="ret-campo"><label>Foto (opcional)</label>` +
      `<div class="ret-foto-campo">${fotoCampo}</div></div>` +
    aviso +
    `<button class="ret-guardar" id="ret-guardar" type="button" onclick="retGuardar()"` +
      (retGuardando ? " disabled" : "") + `>` +
      `${editando ? "Guardar cambios" : "Guardar el retirado"}</button>` +
    (editando
      ? `<button class="ret-cancelar" id="ret-cancelar" type="button" ` +
        `onclick="retCancelarEdicion()">Cancelar la edición</button>`
      : "") +
    `</div>`;
}

/* ------------------------------------------------ guardar (alta o cambios) */
async function retGuardar(){
  if(retGuardando || !quien) return;
  const editando = !!retEditando;
  const producto = String(retProducto || "").trim();
  const ci = String(retCi || "").trim();
  const obs = String(retObs || "").trim();
  const proveedor = String(retProveedor || "").trim();
  const costeTxt = String(retCoste || "").trim();
  const cantidad = retNumero(retCantidad);
  const avisa = (msg) => {
    retAviso = msg;
    toast(msg, true);
    pinta();
    const a = document.getElementById("ret-aviso");
    if(a) llevarA(a);
  };
  if(!producto) return avisa("Escribe el producto.");
  if(cantidad === null) return avisa("La cantidad tiene que ser un número mayor que 0 (con coma o con punto).");
  if(!RET_MOTIVOS.some(m => m[0] === retMotivo)) return avisa("Elige un motivo de la lista.");
  if(!RET_DESTINOS.some(d => d[0] === retDestino)) return avisa("Elige dónde se deja: Cámara, Fregadera o Basura.");
  if(editando && !retiradosGestion()) return avisa("Solo la Jefa y las coordinadoras pueden editar retirados.");
  /* D-427: el coste unitario es opcional; si se escribe, número >= 0 */
  let coste = null;
  if(costeTxt){
    coste = retCosteNumero(costeTxt);
    if(coste === null) return avisa("El coste unitario tiene que ser un número mayor o igual que 0 (con coma o con punto).");
  }

  const cuerpo = { quien: quien.id, producto, ci, cantidad, motivo: retMotivo,
                   destino: retDestino, obs, proveedor, costeUnitario: coste };
  if(editando){
    cuerpo.id = retEditando;
    /* foto: null la quita; si no viene, el servidor conserva la que hubiera */
    if(retFotoQuitar) cuerpo.foto = null;
    else if(retFoto && retFoto !== retFotoOriginal) cuerpo.foto = retFoto;
  } else if(retFoto){
    cuerpo.foto = retFoto;
  }

  retGuardando = true;
  retAviso = "";
  pinta();
  ponerSync("trabajando", editando ? "Guardando los cambios…" : "Guardando el retirado…");
  try{
    const r = await fetch(editando ? "/api/retirado-editar" : "/api/retirado", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cuerpo)
    });
    const d = await r.json().catch(() => ({}));
    if(!r.ok || !d.ok) throw new Error((d && d.error) || ("HTTP " + r.status));
    if(Array.isArray(d.retirados)) retirados = d.retirados;
    else if(d.retirado){
      const i = (retirados || []).findIndex(x => String(x.id) === String(d.retirado.id));
      if(i >= 0) retirados[i] = d.retirado;
      else retirados = (retirados || []).concat([d.retirado]);
    }
    retGuardando = false;
    const volver = retVolverA || "listado";
    retLimpiarCampos();
    retVolverA = "listado";
    /* al guardar se va al listado (o a Reclamados si se editó uno reclamado),
       en hoy y sin filtros, para ver el resultado */
    retPestana = volver;
    retVerFoto = ""; retAArchivar = ""; retAQuitar = "";
    retRecAbierto = ""; retRecAviso = "";
    retFiltroMotivo = ""; retFiltroDestino = "";
    ponerSync("ok", editando ? "Cambios guardados" : "Retirado apuntado");
  }catch(e){
    retGuardando = false;
    retAviso = "No se pudo guardar: " + (e.message || "error");
    ponerSync("error", "No se pudo guardar: " + (e.message || "error"));
  }
  pinta();
  if(!retAviso){ try{ window.scrollTo(0, 0); }catch(e){} }
}

/* ------------------------------------------------ la pantalla */
function pintaRetirados(){
  const c = document.getElementById("cuerpo");
  const gestion = retiradosGestion();
  const activos = retiradosVisibles();
  const reclamados = retiradosReclamados();
  const cuantos = activos.length;
  const pestana = (retPestana === "listado") ? "listado"
    : (retPestana === "reclamados" ? "reclamados" : "alta");
  const esReclamados = pestana === "reclamados";

  let html = `<div class="ret-tabs" role="tablist" aria-label="Retirados/Caducados">` +
    `<button class="ret-tab${pestana === "alta" ? " activo" : ""}" id="ret-tab-alta" type="button" ` +
      `role="tab" aria-selected="${pestana === "alta" ? "true" : "false"}" ` +
      `onclick="retVerPestana('alta')">Nueva alta</button>` +
    `<button class="ret-tab${pestana === "listado" ? " activo" : ""}" id="ret-tab-listado" type="button" ` +
      `role="tab" aria-selected="${pestana === "listado" ? "true" : "false"}" ` +
      `onclick="retVerPestana('listado')">Listado activo` +
      (cuantos ? `<span class="ret-tab-num">${cuantos}</span>` : "") + `</button>` +
    `<button class="ret-tab${esReclamados ? " activo" : ""}" id="ret-tab-reclamados" type="button" ` +
      `role="tab" aria-selected="${esReclamados ? "true" : "false"}" ` +
      `onclick="retVerPestana('reclamados')">Reclamados` +
      (reclamados.length ? `<span class="ret-tab-num">${reclamados.length}</span>` : "") + `</button>` +
    `</div>`;

  if(pestana === "alta"){
    html += retFormHtml() +
      `<p class="ret-nota">El retirado queda apuntado con tu nombre y la hora. ` +
      `La foto es opcional: se comprime en el móvil antes de guardarse.</p>`;
  } else if(esReclamados){
    if(retAviso) html += `<div id="ret-aviso" class="ret-aviso">${escapaTexto(retAviso)}</div>`;
    const ru = reclamados.reduce((s, r) => s + (Number(r.cantidad) || 0), 0);
    const rc = Math.round(reclamados.reduce((s, r) => s + (retCosteTotal(r) || 0), 0) * 100) / 100;
    html += `<h2 class="bloque">Reclamados<small>${reclamados.length} ` +
      `${reclamados.length === 1 ? "reclamado" : "reclamados"}</small></h2>`;
    html += reclamados.length
      ? `<div class="ret-lista">` + reclamados.map(r => retFila(r, true)).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">Todavía no hay retirados reclamados. ` +
        `Marca la casilla <b>Reclamado</b> en un retirado del Listado activo para pasarlo aquí.</div></div>`;
    if(reclamados.length && gestion){
      html += `<div class="ret-totales" id="ret-totales">Total: <b>${reclamados.length}</b> ` +
        `${reclamados.length === 1 ? "reclamado" : "reclamados"} · <b>${retCantTxt(ru)}</b> ` +
        `${ru === 1 ? "unidad" : "unidades"} · <b>${euros(rc)}</b></div>`;
    }
    html += `<p class="ret-nota">Aquí salen todos los retirados que ya se han reclamado, de cualquier día, ` +
      `ordenados por fecha de entrada (el más nuevo arriba). ` +
      `La casilla <b>Reclamado</b> del Listado activo abre la ficha; se puede cambiar mientras el retirado siga aquí. ` +
      `La Jefa y las coordinadoras pueden cambiar la ficha, quitar la reclamación o archivar el retirado.</p>`;
  } else {
    /* Listado activo: todos los no archivados y sin reclamar, de cualquier día */
    if(retAviso) html += `<div id="ret-aviso" class="ret-aviso">${escapaTexto(retAviso)}</div>`;
    if(gestion) html += retFiltrosHtml();
    const unidades = activos.reduce((s, r) => s + (Number(r.cantidad) || 0), 0);
    const costeVisible = Math.round(activos.reduce((s, r) => s + (retCosteTotal(r) || 0), 0) * 100) / 100;
    html += `<h2 class="bloque">Retirados activos<small>${cuantos} ` +
      `${cuantos === 1 ? "apunte" : "apuntes"}</small></h2>`;
    html += cuantos
      ? `<div class="ret-lista">` + activos.map(r => retFila(r, true)).join("") + `</div>`
      : `<div class="lista"><div class="aviso-item">` +
        (reclamados.length
          ? `No hay retirados activos; los que ya están reclamados están en la pestaña <b>Reclamados</b>.`
          : "Todavía no hay retirados activos.") + `</div></div>`;
    if(gestion){
      html += `<div class="ret-totales" id="ret-totales">Total: <b>${cuantos}</b> ` +
        `${cuantos === 1 ? "apunte" : "apuntes"} · <b>${retCantTxt(unidades)}</b> ` +
        `${unidades === 1 ? "unidad" : "unidades"} · <b>${euros(costeVisible)}</b></div>`;
    }
    html += `<p class="ret-nota">` +
      (gestion
        ? `La casilla <b>Reclamado</b> abre la ficha y pasa el retirado a la pestaña Reclamados. ` +
          `Los botones <b>Editar</b> y <b>Archivar</b> son de la Jefa y las coordinadoras; al archivar, el retirado sale de este listado y se borra su foto. `
        : `La reclamación la hacen la Jefa y las coordinadoras; en Tienda solo se apunta el retirado. `) +
      `Todo el mundo puede apuntar. Aquí salen todos los retirados activos que no se han reclamado todavía, ` +
      `de cualquier día, ordenados por fecha de entrada (el más nuevo arriba); los reclamados están en su pestaña ` +
      `y los archivados ya no salen.</p>`;
  }
  if(retAQuitar) html += retQuitarReclamoHtml();
  if(retAArchivar) html += retConfirmarArchivarHtml();
  c.innerHTML = html;
  const s = document.getElementById("sub");
  if(s) s.textContent = "Retirados/Caducados";
}

/* ------------------------------------------------------------------ arrancar */
async function entrar(){
  document.getElementById("login").hidden = true;
  document.getElementById("app").hidden = false;
  const bp = document.getElementById("banda-prueba");
  if(bp) bp.hidden = !MODO_PRUEBA;
  /* el nombre de quien entra: antes solo había dos casos y la Jefa
     caía en «Coordinadora». Ahora tiene el suyo. */
  const COMO_SE_LLAMA = { tienda: "Tienda ", coordinacion: "Coordinadora ", gerencia: "Jefa", asador: "Asador " };
  const COMO_SE_LLAMA_PUESTO = { tienda: "Tienda", coordinacion: "Coordinación", gerencia: "Jefa", asador: "Asador" };
  document.getElementById("q-nombre").textContent =
    quien.ini ? quien.ini
    : quien.puesto === "gerencia"
      ? "Jefa"
      : COMO_SE_LLAMA[quien.puesto] + quien.numero;
  document.getElementById("titulo").textContent =
    COMO_SE_LLAMA_PUESTO[quien.puesto] || "";
  tab = "";
  prestado = "";
  await cargar();
  await cargarConfigProveedores();
  await cargarTurnosPublicados();
  await cargarNovedades();
  fechaSel = DIA || new Date().toLocaleDateString("en-CA");   // se empieza en hoy
  pintaTabs();
  pinta();
  /* ya no se apunta la hora: la app ya sabe el turno por la plantilla */
}

/* NADA DE FALLOS CALLADOS: si algo revienta, se ve aquí. */
function ensenarFallo(que){
  try{
    const c = document.getElementById("fallo");
    c.style.display = "block";
    c.querySelector("span").textContent = String(que).slice(0, 220);
  }catch(e){}
}
window.addEventListener("error", e => ensenarFallo((e.message||"error") +
  (e.filename ? "  (linea " + e.lineno + ")" : "")));
window.addEventListener("unhandledrejection", e =>
  ensenarFallo("promesa: " + (e.reason && e.reason.message || e.reason)));

/* La tabla de la Jefa (iframe) avisa al publicar. El calendario recarga las
   ediciones publicadas y se repinta; así no hace falta recargar la app. */
window.addEventListener("message", (ev) => {
  if (ev.data && ev.data.tipo === "turno-semana") {
    const barra = document.getElementById("turno-papeles");
    if (barra) barra.hidden = !String(ev.data.inicio || "").startsWith("2026");
    return;
  }
  if (!ev.data || ev.data.tipo !== "turnos-publicados") return;
  cargarTurnosPublicados().then(() => { if (typeof pinta === "function") pinta(); });
});

/* el escuchador de las tareas: se pone UNA vez y no se vuelve a tocar */
document.getElementById("cuerpo").addEventListener("click", atenderClic);

/* ------------------------------------------ QUE SE VEA EL PASO SIGUIENTE
   Al tocar un botón, si se abre un formulario más abajo, la pantalla baja
   sola hasta él: antes había que deslizar a mano para encontrarlo. */
function llevarA(sel){
  try{
    const el = (typeof sel === "string") ? document.querySelector(sel) : sel;
    if(!el) return;
    /* un respiro a que la pantalla esté pintada, y se baja de golpe
       (el desplazamiento suave no siempre llega) */
    setTimeout(function(){
      const r = el.getBoundingClientRect();
      if(r.top >= 0 && r.bottom <= window.innerHeight - 20) return;  /* ya se ve */
      window.scrollTo(0, Math.max(0, window.scrollY + r.top - 110));
    }, 50);
  }catch(e){}
}
document.addEventListener("click", function(ev){
  if(!ev.target || !ev.target.closest || !ev.target.closest("button")) return;
  const antes = {
    enc: formEncargo, tar: formTarea, not: formNota,
    res: resumenEncargos, pla: !!plantA, cas: !!cascPara, edi: !!editando
  };
  setTimeout(function(){
    if(!antes.enc && formEncargo){
      llevarA("#enc-form");
      /* y el cursor, en la primera casilla: un toque menos */
      const primero = document.getElementById("enc-que") || document.getElementById("enc-prod-0");
      if(primero) setTimeout(function(){ try{ primero.focus(); }catch(e){} }, 120);
      return;
    }
    if(!antes.tar && formTarea) return llevarA("#tarea-txt");
    if(!antes.not && formNota) return llevarA("#nota-txt");
    if(!antes.res && resumenEncargos) return llevarA("#resumen-enc");
    /* los paneles que salen arriba ya hacen su propio scrollTo(0,0) */
    if((!antes.pla && plantA) || (!antes.cas && cascPara) || (!antes.edi && editando)){
      return llevarA(".casc-panel");
    }
  }, 140);
}, true);

/* -------------------------------------------------- SIN TOCAR CASILLA A CASILLA
   El formulario del encargo va solo: al elegir el producto salta a la
   cantidad, y con Enter pasa a la siguiente casilla (en la última, al botón
   de guardar). */
function saltarA(id){
  try{
    const el = document.getElementById(id);
    if(!el) return;
    el.focus();
    if(el.select) el.select();
    llevarA(el);
  }catch(e){}
}
document.addEventListener("keydown", function(ev){
  if(ev.key !== "Enter") return;
  const el = ev.target;
  if(!el || !el.closest || !el.closest("#enc-form")) return;
  if(el.tagName === "BUTTON") return;         /* un botón, con Enter, se pulsa */
  const form = el.closest("#enc-form");
  const campos = [...form.querySelectorAll("input, select")]
    .filter(x => !x.disabled && !x.hidden && x.offsetParent !== null);
  const i = campos.indexOf(el);
  if(i < 0) return;
  ev.preventDefault();
  if(i + 1 < campos.length){
    const sig = campos[i + 1];
    if(sig.id) saltarA(sig.id);
    else { sig.focus(); llevarA(sig); }
  } else {
    const b = form.querySelector("#enc-add");
    if(b) b.focus();
  }
}, true);

/* arranque */
const VERSION = "v-2026-12-29-185";   /* TrabajadorAs: altas, edición, bajas y horas de contrato */
try{ document.getElementById("version").textContent = VERSION; }catch(e){}

pintarLogin();
/* los festivos que activan el Asador (app del Asador) */
festivosAsadorListos = cargarFestivosAsador();
/* cómo se llama cada uno, para los botones (D-367) */
(async () => {
  try{
    const r = await fetch("api/trabajadores", { cache: "no-store" });
    if(!r.ok) return;
    const d = await r.json();
    if(d && d.trabajadores){
      INICIALES = d.trabajadores;
      if(typeof actualizarGenteNotas === "function") actualizarGenteNotas();
      pintarLogin();
    }
  }catch(e){}
})();
/* Si se da de alta un Asador mientras el login está abierto (en otro
   dispositivo o en otra pestaña), el botón aparece sin recargar: se refresca
   la lista al volver a la página y cada 12 s mientras no haya nadie dentro. */
async function refrescarTrabajadoresLogin(){
  if(quien) return;
  try{
    const r = await fetch("api/trabajadores", { cache: "no-store" });
    if(!r.ok) return;
    const d = await r.json();
    if(!d || !d.trabajadores) return;
    const antes = JSON.stringify(INICIALES);
    INICIALES = d.trabajadores;
    if(typeof actualizarGenteNotas === "function") actualizarGenteNotas();
    if(JSON.stringify(INICIALES) !== antes) pintarLogin();
  }catch(e){}
}
window.addEventListener("focus", () => { if(!quien) refrescarTrabajadoresLogin(); });
document.addEventListener("visibilitychange", () => {
  if(!document.hidden && !quien) refrescarTrabajadoresLogin();
});
setInterval(() => { if(!quien) refrescarTrabajadoresLogin(); }, 12000);
/* si este dispositivo ya entró esta semana, no se pide la contraseña (D-365) */
(async () => {
  try{
    const r = await fetch("api/sesion", { cache: "no-store" });
    if(!r.ok) return;
    const d = await r.json();
    if(!d || !d.ok) return;
    MODO_PRUEBA = !!d.prueba;
    quien = { puesto: d.puesto, numero: d.numero, id: d.id, ini: d.ini || "", prueba: !!d.prueba };
    if(!MODO_PRUEBA){ try { localStorage.setItem("tienda-quien", JSON.stringify(quien)); } catch(e){} }
    if(festivosAsadorListos) await festivosAsadorListos;
    entrar();
    guardaVista();
  }catch(e){}
})();
(async () => {
  try{
    const g = localStorage.getItem("tienda-quien");
    if(g){
      const q = JSON.parse(g);
      /* la Jefa, solo si su semana sigue abierta; si no, se le pide la clave */
      if(q && q.puesto === "gerencia" && !gerenciaAbierta()){
        localStorage.removeItem("tienda-quien");
      } else if(q && q.puesto){
        selPuesto = q.puesto; selNumero = q.numero;
        selTrabajadorId = q.id || null;
        if(q.puesto === "asador") selAsadorId = q.id;
        if(q.puesto === "asador" && festivosAsadorListos) await festivosAsadorListos;
        pintarLogin(); quien = q; entrar();
      }
    }
  }catch(e){}
})();
</script>
</body>
</html>
"""

_LOGO_VERDE = "data:image/png;base64," + __import__("base64").b64encode(
    open("docs/marca/logo-o-verde.png", "rb").read()).decode()
_NOVEDAD_ICONO = "data:image/png;base64," + __import__("base64").b64encode(
    open("docs/marca/novedades.png", "rb").read()).decode()
# Cuadrante base de 2026 (rotación + verano real). La app lo usa para el calendario
# y para aplicar encima las ediciones publicadas por la Jefa.
_CUAD = json.loads(open("docs/turnos/datos-cuadrante-2026-2027.json", encoding="utf-8").read())
DATOS["turnos"]["cuadrante"] = _CUAD

# D-425 · TARIFAS DEL PAN DE ZUAZA. Fichero único, compartido con el asador:
#   docs/precios/tarifas-pan-zuaza.json
# Se incrusta tal cual en la página y el JavaScript elige el tramo vigente según
# el día (DIA). No hay que regenerar ni desplegar el 1/1/2027.
_RUTA_TARIFAS = "docs/precios/tarifas-pan-zuaza.json"
try:
    with open(_RUTA_TARIFAS, encoding="utf-8") as _ft:
        TARIFAS_ZUAZA = json.load(_ft)
except FileNotFoundError:
    sys.exit("Falta %s (D-425)" % _RUTA_TARIFAS)
_PANES_ZUAZA = TARIFAS_ZUAZA.get("panes") or {}
_ORDEN_PANES_ZUAZA = ["casero", "pasas_nueces", "integral", "txoripan",
                      "molde", "barra_casera", "cereales", "maiz"]
for _clave in _ORDEN_PANES_ZUAZA:
    _pan = _PANES_ZUAZA.get(_clave)
    if not _pan:
        sys.exit("A %s le falta el pan %s" % (_RUTA_TARIFAS, _clave))
    for _cual in ("compra", "venta"):
        if not _pan.get(_cual):
            sys.exit("A %s le falta la tarifa de %s de %s" % (_RUTA_TARIFAS, _cual, _clave))
_TARIFAS_ZUAZA_JSON = json.dumps(TARIFAS_ZUAZA, ensure_ascii=False).replace("</", "<\\/")

# D-428 · TARIFAS DEL PAN DE TAHONA Y PANMALATO. Los mismos ficheros únicos que
# usa el asador (docs/precios/tarifas-pan-*.json). Se incrustan tal cual y el
# JavaScript elige el tramo vigente por fecha, igual que con Zuaza.
_ORDEN_PANES_TAHONA = ["txapata", "txapatita", "barra", "cuarto", "txoripan"]
_ORDEN_PANES_PANMALATO = ["mediterranea", "premiere", "baguette", "txapata_lena",
                          "trainera_cereales", "trainera_maiz", "hogaza_sartaceno",
                          "panmalato_4_puntas"]
def _leer_tarifas_pan(ruta, grupo, claves, exige_compra=False):
    try:
        with open(ruta, encoding="utf-8") as ft:
            datos = json.load(ft)
    except FileNotFoundError:
        sys.exit("Falta %s (D-428)" % ruta)
    if (datos.get("grupo") or "") != grupo:
        sys.exit("%s debe llevar \"grupo\": \"%s\" (D-428)" % (ruta, grupo))
    panes = datos.get("panes") or {}
    for clave in claves:
        pan = panes.get(clave)
        if not pan:
            sys.exit("A %s le falta el pan %s (D-428)" % (ruta, clave))
        if not pan.get("venta"):
            sys.exit("A %s le falta la tarifa de venta de %s (D-428)" % (ruta, clave))
        if exige_compra and not pan.get("compra"):
            sys.exit("A %s le falta la tarifa de compra de %s (D-428)" % (ruta, clave))
    return datos
_TARIFAS_TAHONA = _leer_tarifas_pan(
    "docs/precios/tarifas-pan-tahona.json", "tahona", _ORDEN_PANES_TAHONA, exige_compra=True)
_TARIFAS_PANMALATO = _leer_tarifas_pan(
    "docs/precios/tarifas-pan-panmalato.json", "panmalato", _ORDEN_PANES_PANMALATO)
_TARIFAS_TAHONA_JSON = json.dumps(_TARIFAS_TAHONA, ensure_ascii=False).replace("</", "<\\/")
_TARIFAS_PANMALATO_JSON = json.dumps(_TARIFAS_PANMALATO, ensure_ascii=False).replace("</", "<\\/")

html = (HTML.replace("__LOGO_VERDE__", _LOGO_VERDE)
            .replace("__LOGO__", LOGO)
            .replace("__NOVEDAD_ICONO__", _NOVEDAD_ICONO)
            .replace("__TARIFAS_ZUAZA__", _TARIFAS_ZUAZA_JSON)
            .replace("__TARIFAS_TAHONA__", _TARIFAS_TAHONA_JSON)
            .replace("__TARIFAS_PANMALATO__", _TARIFAS_PANMALATO_JSON)
            .replace("__DATOS__", json.dumps(DATOS, ensure_ascii=False)))
# D-418: la tabla de turnos de la Jefa (Propuesta A, autónoma) va incrustada en el HTML
with open("docs/turnos/propuesta-dias-A.html", "rb") as _ft:
    _turnos_b64 = base64.b64encode(_ft.read()).decode("ascii")
html = html.replace("__TURNOS_A_B64__", _turnos_b64)
# D-419: el Excel y los 12 PDF de nóminas para la asesoría van incrustados en la app
# (botones «Crear Excel» y «PDF del mes» de la pestaña «Turno» de la Jefa). Se leen de
# docs/turnos/; si faltan, para con un aviso claro. Orden para actualizarlos:
#   generar-resumen-mensual.py -> generar-pdfs-nominas.py -> generar-nube.py -> subir-pi.ps1
_NOMINAS_B64 = {"__NOMINAS_XLSX_B64__": "docs/turnos/resumen-mensual-horas.xlsx"}
for _slug in ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
              "septiembre", "octubre", "noviembre", "diciembre"):
    _NOMINAS_B64["__NOMINA_%s_B64__" % _slug.upper()] = (
        "docs/turnos/pdf-nominas/resumen-nominas-%s-2026.pdf" % _slug)
for _marca, _ruta in _NOMINAS_B64.items():
    try:
        with open(_ruta, "rb") as _fn:
            _b64 = base64.b64encode(_fn.read()).decode("ascii")
    except FileNotFoundError:
        sys.exit("Falta %s: ejecuta antes docs/turnos/generar-resumen-mensual.py y "
                 "docs/turnos/generar-pdfs-nominas.py" % _ruta)
    html = html.replace(_marca, _b64)
open("docs/nube/public/index.html", "w", encoding="utf-8").write(html)
