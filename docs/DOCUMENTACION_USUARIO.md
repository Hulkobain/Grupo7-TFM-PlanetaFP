# Guía de usuario

## Smart Supply Chain Risk AI

Esta guía explica cómo consultar pedidos, revisar avisos y simular un pedido desde la torre de control. Está dirigida a las personas que usan la aplicación, no a quienes la despliegan o mantienen.

## 1. Acceso a la aplicación

La aplicación se abre en el navegador en la dirección que facilite el equipo técnico. En una instalación local con Docker suele ser <http://localhost:8501>.

La pantalla necesita que la base de datos y la API estén disponibles. Si aparece un error de conexión, informa al equipo técnico e indica el mensaje mostrado. La torre de control no es un panel en tiempo real: muestra los datos cargados al abrir o actualizar la página.

En la parte superior se indica la fuente de los datos. Si aparece **Datos de ejemplo**, estás viendo registros demostrativos; no los uses como información de pedidos reales. **Datos de la base de datos** indica que se están consultando los registros almacenados.

## 2. Navegación

La aplicación se organiza en cuatro pestañas:

- **Centro de control**: resumen de pedidos, señales, mapa y seguimiento.
- **Gestión de alertas**: asignación, notas y estado de los avisos.
- **Análisis de riesgo**: evolución y comparativas para el periodo seleccionado.
- **Simular pedido**: consulta puntual de la estimación del modelo.

## 3. Filtrar pedidos

Los filtros están en la barra lateral y afectan a las vistas de control, alertas y análisis:

1. Selecciona un intervalo de fechas.
2. Si lo necesitas, escribe texto para buscar pedidos.
3. Elige un nivel de riesgo: todos, alto, medio o bajo.
4. Elige una región o deja **Todas**.

La pantalla se actualiza con los criterios elegidos. El botón para restablecer filtros devuelve la selección inicial. Puedes guardar combinaciones frecuentes en **Vistas guardadas**, asignándoles un nombre, y volver a aplicarlas desde esa misma sección. Las simulaciones de pedidos no dependen de estos filtros.

## 4. Interpretar el centro de control

Las tarjetas resumen los pedidos que coinciden con los filtros y destacan los que requieren revisión. Los gráficos, el mapa y la tabla ayudan a localizar concentraciones por fecha o región. Seleccionar una región del mapa puede aplicar esa región como filtro.

La probabilidad expresa la estimación del modelo para un pedido. El sistema activa el aviso cuando la probabilidad alcanza o supera el umbral que muestra la pantalla (en la vista operativa, 60%). Los niveles alto, medio y bajo ayudan a ordenar la revisión; el aviso es preventivo y **no confirma que el pedido vaya a retrasarse**.

Si no hay pedidos que coincidan con los filtros, ajusta el intervalo, el riesgo o la región. La tabla de envíos recientes permite descargar los datos visibles cuando aparece la opción de descarga.

## 5. Atender una alerta

En **Gestión de alertas**, revisa los avisos que superan el umbral para los filtros actuales. Cada aviso puede incluir el pedido, su probabilidad, estado, responsable e historial.

1. Revisa los datos del pedido y el nivel de riesgo.
2. Escribe el nombre de la persona responsable y guarda la asignación.
3. Usa las acciones disponibles para reconocer el aviso, marcarlo como resuelto o reabrirlo.
4. Añade una nota para dejar constancia de la revisión o del siguiente paso.
5. Consulta **Historial de atención** para ver los cambios registrados.

Los cambios de asignación, notas y estado se guardan en la base de datos. Sigue los procedimientos operativos de tu equipo para decidir qué hacer con el pedido; la estimación por sí sola no determina una acción logística.

## 6. Simular un pedido

La pestaña **Simular pedido** permite consultar una estimación con los datos que introduces. La simulación no registra un pedido en el seguimiento.

1. Indica cuántas líneas tiene el pedido (de 1 a 5).
2. Completa la fecha, modo de envío, segmento de cliente, mercado y región.
3. Para cada línea, indica categoría, precio unitario, cantidad y descuento.
4. Pulsa **Calcular aviso preventivo**.

El resultado muestra la probabilidad estimada, el umbral aplicado y si se activa el aviso preventivo. Si aparece **Factores que más influyeron**, los valores SHAP indican qué atributos empujaron la puntuación del modelo hacia arriba o hacia abajo. No son porcentajes ni demuestran causas.

Si la API no está disponible o no puede procesar la solicitud, aparecerá un mensaje de error. Comprueba los campos y vuelve a intentarlo más tarde; si persiste, contacta con soporte.

## 7. Preguntas frecuentes

**¿Un aviso significa que el pedido llegará tarde?**  
No. Es una señal preventiva basada en el modelo; el equipo debe valorar el contexto y hacer seguimiento.

**¿Por qué no veo un pedido?**  
Comprueba el periodo, la región, el nivel de riesgo y el texto de búsqueda. Verifica también la fuente de datos indicada en pantalla.

**¿La simulación aparece en la tabla de pedidos?**  
No. La simulación solo devuelve una estimación. El registro de pedidos se realiza mediante el flujo de ingesta integrado con la API.

**¿Qué hago si la pantalla no carga?**  
Anota el mensaje y comunícalo al equipo técnico. Puede ser necesario comprobar que la aplicación, la API y la base de datos estén en servicio.
