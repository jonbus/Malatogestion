# Simulador de la propuesta

Prototipo navegable de la propuesta de usabilidad. **No toca la app real, ni la base de datos, ni el perfil de DSH.** Son datos inventados.

## Abrir

Con el servidor local que ya está levantado:

```
http://127.0.0.1:3098/
```

O desde esta carpeta:

```
python3 -m http.server 3098 --bind 127.0.0.1
```

También se puede abrir `index.html` directamente en el navegador.

## Atajos

- `/#dia` — Mi día (Tienda)
- `/#cocina` — Mi día (Cocina)
- `/#gestion` — Gestión (Gerencia)
- `/#pedidos` — Pedidos
- `/#antes` — comparación con la app actual

## Qué probar

1. Entra con el PIN de prueba (cualquier PIN de 4 cifras; hay un botón para poner `1234`).
2. Mira **Mi día**: dos tarjetas en «Ahora», el resto en «Después», y un solo aviso arriba.
3. Abre **Reponer fruta y verdura**, marca partes y pulsa **Hecho**. El progreso sube.
4. Cambia el sombrero a **Cocina** y luego a **Gerencia** desde la cabecera.
5. En **Pedidos**, llama a Cofresa y guarda la respuesta.
6. En **Gestión → Productos**, da de alta un producto y búscalo.
7. Cambia a **Antes** y compara: seis botones, seis avisos y una tarea con «✎ cambiar».
8. Usa **Toques** para comparar el esfuerzo del recorrido; **Reiniciar** lo pone a cero.

## Qué demuestra

- Una sola pantalla de trabajo («Mi día») en lugar de un menú de funciones.
- Una acción principal por tarea; la gestión de coordinación detrás de «⋯».
- Sombreros que se cambian sin cerrar sesión; la cocina no necesita otro menú.
- Pedidos y proveedores orientados al día, no a la agenda por letras.
- Productos, proveedores, equipo y reglas en **Gestión**, fuera de la operación.
- El modo **Antes** enseña el punto de partida para comparar.

## Límites

- Los datos y las acciones son una simulación: no se guarda nada.
- No es una prueba de usabilidad con personas; es el material para hacerla.
- Algunos flujos están simplificados para poder probar la idea en pocos minutos.
