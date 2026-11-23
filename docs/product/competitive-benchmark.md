# Benchmark de plataformas de athlete monitoring

Objetivo: aprender **qué información priorizan** las plataformas profesionales y cómo
estructuran el perfil del atleta, **sin copiar su interfaz**. Fuentes: páginas de producto,
notas de versión y artículos de soporte de cada fabricante (noviembre 2026). Son
descripciones del propio vendedor, no evaluaciones independientes.

## Resumen: qué hemos aprendido

1. **El perfil individual es el centro.** Todas organizan la información alrededor de la
   persona (perfil + timeline), y el dashboard de grupo solo sirve para decidir a quién
   abrir primero.
2. **La personalización es por atleta y por rol.** VALD deja elegir hasta 20 métricas por
   tipo de test; Kitman usa indicadores configurables (recuperación, bienestar,
   disponibilidad). Es justo lo que prepara nuestro `PlayerMonitoringProfile`.
3. **Disponibilidad ≠ alerta.** Kitman separa el estado de disponibilidad de las señales de
   riesgo y genera un informe diario para personal no médico sin datos sensibles. Nosotros
   separamos **Estado** (lo reportado) de **Seguimiento** (qué revisar).
4. **La referencia es el propio atleta sano.** Catapult y Teamworks insisten en tomar los
   valores del atleta antes de lesionarse como referencia para el RTP. Encaja con nuestra
   comparación individual.
5. **Las alertas son configurables sobre cualquier dato** (Smartabase). Nuestro motor ya
   versiona reglas; el siguiente paso es que el perfil de cada jugador ajuste umbrales.
6. **Calidad del dato visible.** Smartabase y otros invierten en recordatorios y adherencia
   al cuestionario: sin dato no hay monitorización. Mostramos "6 de 7 días".

## Tabla de funcionalidades

| Producto | Funcionalidad interesante | ¿Tiene sentido para nosotros? | Decisión |
|---|---|---|---|
| VALD Hub | Perfil con **Timeline** de todos los tests del atleta, el más reciente primero | Sí: ya tenemos cronología por jugador | **Sí** (ya existe; añadir tests cuando haya datos) |
| VALD Hub | Perfiles **personalizables**: el profesional elige qué métricas ver (hasta 20 por test) | Sí: es el `PlayerMonitoringProfile` | **Sí** (modelo y API preparados; UI de edición futura) |
| VALD Hub | **Normas** por edad y sexo integradas en las tarjetas | Útil como contexto, pero no tenemos normas validadas | **Futuro** |
| VALD Hub | Informes imprimibles/PDF para staff, atleta y familia | Útil para el día a día del club | **Futuro** |
| VALD Hub | Cuadrantes y tendencias de fuerza/asimetría (ForceDecks, NordBord) | Sí, pero SoccerMon no tiene tests | **Futuro** (sección "Rendimiento físico" preparada y vacía) |
| Kitman Labs iP | **Disponibilidad**: tiempo perdido por lesión/enfermedad e impacto en participación | Sí, pero el dataset no registra disponibilidad | **Futuro** (vocabulario preparado, sin datos inventados) |
| Kitman Labs iP | **Indicadores configurables** de readiness (recuperación, bienestar, disponibilidad) | Sí | **Sí** (métricas destacadas por perfil) |
| Kitman Labs iP | **Informe diario** para personal no médico, sin información sensible | Encaja con separar Estado y Seguimiento | **Futuro** |
| Kitman Labs iP | Planificación de rehabilitación y RTP con datos de readiness | Sí, con datos de RTP | **Futuro** (`rtp_phase` en el perfil) |
| Smartabase | Cuestionario diario con escalas deslizantes y **silueta corporal** | Es exactamente cómo se recogió SoccerMon | **No** (no somos la app de recogida) |
| Smartabase | **Alertas configurables** sobre cualquier dato (SMS/email) | Alertas sí; notificaciones no | **Sí** las alertas (motor propio) · **No** mensajería (fuera de alcance) |
| Smartabase | Recordatorios para mejorar la **adherencia** | La adherencia sí; los recordatorios no son nuestro producto | **Sí** mostrar adherencia ("6 de 7 días") |
| Catapult AMS | **Benchmarks individuales** con el atleta sano para el RTP | Sí: comparación con su propio histórico | **Sí** (referencia individual) |
| Catapult AMS | Informes de temporada con carga total y ACWR | Sí, con cautela sobre el ACWR | **Sí** (ACWR como contexto, no alerta) |
| Catapult AMS | Informe médico de atleta o grupo en un clic | Útil | **Futuro** |
| Teamworks AMS | Integra **GPS** de terceros (Catapult, STATSports) y lo compara con el pre-lesión | Sí: SoccerMon tiene GPS STATSports (no incorporado) | **Futuro** (siguiente fuente de datos) |
| Teamworks AMS | RTP con **objetivos, hitos y plazos** en dashboards | Sí, con datos de RTP | **Futuro** |
| Prospect Training Systems | — | No encontramos información pública fiable sobre sus funcionalidades | Sin evaluar |
| AthleteMonitoring / Firstbeat / Hudl Signal | Plataformas **modulares** (bienestar, rendimiento, salud, tests) | Confirma separar módulos con estados vacíos | **Sí** (secciones por módulo, vacías si no hay datos) |

## Qué NO vamos a hacer (alcance)

Agenda médica, facturación, mensajería, recetas, historias clínicas complejas,
notificaciones SMS/email. El proyecto sigue siendo **data science + monitorización +
investigación de lesiones**.

## Qué recomendamos añadir después (por orden)

1. **UI de edición del perfil de seguimiento** (métricas destacadas, ventana, límites).
2. **Revisión de alertas** (pendiente / revisada / descartada) con quién y cuándo.
3. **GPS agregado por sesión** de SoccerMon: distancia, alta velocidad, sprint, aceleraciones.
4. **Notas del staff** por jugador (solo escritas por personas, nunca generadas).
5. **Informe diario** de plantilla para personal no médico.
6. **Disponibilidad y RTP** cuando haya datos de un club.

## Fuentes

- VALD: [About VALD Hub](https://support.valdperformance.com/article/178-about-vald-hub) · [VALD Hub Release Notes](https://support.vald.com/hc/en-au/articles/29742770121241-VALD-Hub-Release-Notes) · [VALD Hub](https://valdperformance.com/vald-hub/) · [Introducing VALD Norms](https://valdperformance.com/introducing-vald-norms) · [My Dashboard: Jo Clubb](https://valdperformance.com/news/my-dashboard-jo-clubb)
- Kitman Labs: [Performance Medicine](https://www.kitmanlabs.com/platform/performance-medicine/) · [Sports injury software](https://www.kitmanlabs.com/platform/sports-injury-software/) · [Workload and injury history in the same view](https://www.kitmanlabs.com/blog/page/8/)
- Smartabase: [Athlete data management](https://fc885f03716d.fusionsport.com/smartabase-athlete-data-management-software) · [Smartabase athlete app](https://fc885f03716d.fusionsport.com/smartabase-athlete-app)
- Catapult: [Injury prevention and athlete monitoring](https://www.catapult.com/blog/injury-prevention-in-sports) · [AMS medical reporting](https://www.catapult.com/blog/ams-catapult-medical-reporting) · [Rehabilitation support](https://support.catapultsports.com/hc/en-us/articles/360001236816-How-does-technology-help-with-injury-rehabilitation-support)
- Teamworks: [Teamworks AMS](https://teamworks.com/ams/) · [Integrated return-to-play system](https://teamworks.com/blog/integrated-return-to-play-system/) · [AMS for pro soccer](https://explore.teamworks.com/ams-for-pro-soccer)
- Otros: [AthleteMonitoring](https://athletemonitoring.com/) · [Hudl Signal](https://htt.hudl.com/products/signal) · [Firstbeat Sports](https://www.firstbeat.com/en/team-solutions/sports-solution/)
