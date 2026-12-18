# Tesorería de Cotiza

El menú privado de Cotiza abre `/tesoreria/`. El libro es único para esta instalación.
El encabezado se configura en el panel y se aplica también a reimpresiones. Guarda
una copia PDF de los comprobantes emitidos si necesitas conservar el aspecto original.

## Instalación en cPanel

1. Respalda la base y los archivos. Sube la carpeta completa `tesoreria/` junto a
   `manage.py`. Actualiza `almacen_app/context_processors.py`, `almacen_app/views.py`
   y `almacen_app/templates/almacen/includes/sidebar.html`.
2. En la configuración de producción añade `'tesoreria',` a `INSTALLED_APPS`.
   En `upcv_app/urls.py` incluye `path('tesoreria/', include('tesoreria.urls')),`.
   Conserva los datos de conexión del servidor. En MariaDB comprueba que
   `auth_user` use InnoDB para las relaciones de auditoría.
3. Activa el entorno virtual y ejecuta desde la carpeta de `manage.py` los comandos siguientes.

```sh
python manage.py check
python manage.py migrate tesoreria
python manage.py collectstatic --noinput
```

Reinicia la aplicación de Python. No hay dependencias nuevas.

## Acceso

Los superusuarios y las cuentas de los grupos Administrador y Tesorería
pueden consultar, registrar y anular movimientos de todos los fondos.
La migración crea el grupo Tesorería. Asígnalo en la administración de usuarios
a una cuenta de Cotiza. El grupo Iglesia sigue restringido al portal público.
Las cuentas con el grupo Tesorería entran directamente al panel y quedan
limitadas a este módulo y al cierre de sesión, incluso si son administradoras.
Para administrar ambos módulos utiliza Administrador sin añadir Tesorería.

## Primer mes

- Configura el nombre, la dirección y el responsable. Registra un saldo inicial
  por fondo con fecha del primer día del mes de arranque. Si comienza en cero,
  escribe 0. Deja en blanco los fondos pendientes. Los saldos se trasladan automáticamente cada mes.
- Registra un ingreso por persona para emitir un recibo individual. Puedes usar
  una categoría sugerida o escribir otra. Para distinguir homónimos, añade un
  identificador al nombre. Para un importe global usa cantidad 1.
- En Purificadora registra cantidad y precio unitario. Los garrafones donados
  se cuentan sin afectar el dinero. Para trasladar dinero entre fondos registra
  un egreso y un ingreso del mismo importe con una referencia común.
- Guarda el efectivo contado y el saldo del estado bancario. La diferencia
  es la suma de fondos menos efectivo y banco. El informe general
  incluye la conciliación de todos los fondos. La conciliación no bloquea el mes.
- Para corregir un error abre el comprobante, anúlalo indicando el motivo y
  crea el movimiento correcto. La anulación conserva el folio y actualiza
  los cálculos del mes original y de los siguientes.

## Fondos adicionales

En **Nuevo fondo** escribe el nombre y continúa a **Saldos iniciales**.
La migración 0003 conserva los códigos de los tres fondos originales.
El nuevo fondo aparece en movimientos, conciliación e informes. Los garrafones
donados siguen siendo exclusivos de Purificadora.

Para emitir un recibo elige Ingreso. Para Diezmos escribe el mes o meses en
Concepto o referencia. Si lo dejas vacío se imprime el mes de la fecha del ingreso.
El folio corresponde al número del movimiento y se conserva al anular.
El logotipo usa el recurso estático existente `iglesia/ienpg.svg`.

## Descargas

- El resumen general muestra saldos y conciliación. El informe general añade
  los movimientos vigentes por fondo y categoría. Purificadora tiene su propio
  informe independiente. Los PDF de informes usan oficio de 8½ × 13 pulgadas.
  El tamaño del texto y las columnas se ajustan a una página. En meses muy
  cargados conviene consultar el PDF con zoom o imprimir cada fondo por separado.
- En Descargas por fecha selecciona el rango inclusivo y la distribución. Los
  ingresos generan recibos. Los egresos, saldos iniciales y garrafones donados
  generan comprobantes. Los lotes excluyen anulaciones y abarcan todos los fondos.
- Imprime al 100 % en carta horizontal para cortar por las guías o selecciona
  una página de 5½ × 4¼ pulgadas por documento. El JPG individual tiene
  1650 × 1275 píxeles. Los documentos anulados conservan su marca en el JPG.
- Se utilizan Pillow y ReportLab, ya incluidos en las dependencias del proyecto,
  y el logotipo existente en `iglesia/ienpg.png`.

## Presentación e impresión

El listado permite elegir 10, 20, 50 o 100 filas por página. En cada tabla larga
de un informe puedes elegir también «Todas». Los totales y los archivos siempre
incluyen todos los registros del informe. Los documentos usan el nombre y la
dirección de «Configurar encabezado y firma». Las fuentes Lato y su licencia
se incluyen en `static/tesoreria/fonts/`. Al actualizar en cPanel, conserva esta
carpeta dentro del módulo y ejecuta `python manage.py collectstatic --noinput`.

## Firma y sello

En Tesorería → Configurar encabezado, firma y sello, carga o elimina cada PNG
por separado. Usa fondo transparente y hasta 5 MB y 12 megapíxeles por imagen.
Se guardan en la base de datos sin una URL pública. Los usuarios autorizados
de Tesorería pueden copiar las imágenes. Son reproducciones gráficas y no
aportan verificación criptográfica.

En la vista de cada documento o en la descarga por fechas, elige firma, sello,
ambos o ninguno antes de descargar o imprimir. Por defecto se omiten y los
documentos anulados siempre salen sin ellos. Al volver a generar un documento
se usan las imágenes actuales.

Al actualizar en cPanel, ejecuta `python manage.py migrate tesoreria` y
`python manage.py collectstatic --noinput` y reinicia la aplicación.
