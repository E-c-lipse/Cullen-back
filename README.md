# Cullen Backend – Algoritmos de Optimización de Sangre

## Tecnologías base
- **FastAPI** para exponer la API REST.
- **SQLAlchemy** como ORM sobre PostgreSQL (Supabase).
- **Pydantic** para validación de datos.
- **Implementaciones manuales** de algoritmos de grafos (sin librerías externas).

FastAPI genera automáticamente la documentación interactiva Swagger en `/docs` y Redoc en `/redoc`.

---

## Algoritmos implementados

### 1. UFDS (Union-Find / Disjoint Set Union)
**Objetivo**: Clasificar hospitales por macro-región para limitar las búsquedas y simulaciones a la zona del usuario.

**Implementación**
- Archivo: `app/services/structures.py` (estructura base) y `app/services/regions.py`.
- Se crea un conjunto disjunto por hospital, agrupando según la macro-región predominante de sus usuarios.
- Resultado: clusters `{macro_region: [hospital_ids]}` reutilizados por los demás algoritmos.
- Endpoint: `GET /hospitals/regions`.

**Uso dentro del flujo**
- Dijkstra, Ford-Fulkerson y MST filtran primero por el cluster correspondiente para evitar mezclar regiones no relacionadas.

---

### 2. Dijkstra (distancias mínimas)
**Objetivo**: Sugerir hospitales más cercanos al hospital base del usuario considerando disponibilidad del tipo de sangre.

**Implementación**
- Archivo: `app/services/geo.py`.
- Cálculo manual de distancias (fórmula de Haversine) y construcción de grafo completo entre hospitales de la misma macro-región.
- Dijkstra clásico con cola de prioridad (`heapq`) para obtener los caminos mínimos.
- Resultado: lista ordenada por distancia, con volumen disponible por hospital.
- Endpoint: `GET /hospitals/nearest?user_id=<id>&blood_type_id=<id>&limit=<n>`.

**Consideraciones**
- Si no hay cluster definido, el algoritmo opera sobre todos los hospitales.
- El endpoint devuelve el hospital de origen y las sugerencias ordenadas.

---

### 3. Ford-Fulkerson (flujo máximo)
**Objetivo**: Verificar si hay volumen suficiente del tipo de sangre requerido distribuyendo la demanda entre varios hospitales.

**Implementación**
- Archivo: `app/services/flow.py`.
- Construcción de grafo bipartito: fuente → hospitales (capacidad = stock) → sumidero.
- Búsqueda DFS para encontrar caminos aumentantes hasta satisfacer la demanda.
- Resultado: volumen total cumplido y asignaciones por hospital.
- Endpoint: `POST /requests/evaluate` con cuerpo `{"user_id", "blood_type_id", "required_volume_ml"}`.

**Interpretación**
- Si `fulfilled_volume_ml` < `requested_volume_ml`, no hay disponibilidad suficiente.
- Las asignaciones indican cuánto debería aportar cada hospital.

---

### 4. MST (Árbol de Expansión Mínima)
**Objetivo**: Visualizar la red logística óptima de hospitales minimizando la distancia total.

**Implementación**
- Archivo: `app/services/mst.py`.
- Generación de aristas completas entre hospitales del cluster y aplicación de Kruskal con UFDS.
- Resultado: conjunto de conexiones recomendadas y distancia total.
- Endpoint: `GET /requests/mst` (opcional `macro_region=<región>`).

**Concepto**
- El MST muestra una estructura sin ciclos que conecta todos los hospitales priorizando rutas cortas. Es útil para planificar traslados físicos de sangre o diseñar infraestructuras.

---

## Endpoints principales

| Endpoint | Algoritmo | Descripción |
|----------|-----------|-------------|
| `GET /hospitals/regions` | UFDS | Devuelve clusters por macro-región. |
| `GET /hospitals/nearest` | Dijkstra + UFDS | Sugiere hospitales cercanos con stock mínimo requerido. |
| `POST /requests/evaluate` | Ford-Fulkerson | Simula si el stock combinado cubre una solicitud. |
| `GET /requests/mst` | MST | Muestra conexiones óptimas de la red logística. |

### Endpoints adicionales agrupados por pantalla

**Dashboard**
- `GET /users/{user_id}/summary` → créditos, hospital actual, métricas rápidas.
- `GET /users/{user_id}/history` → historial combinado de donaciones/canjes.
- `PATCH /users/{user_id}/hospital` → cambiar hospital base.

**Canjear créditos**
1. `GET /hospitals/nearest` → sugerencias usando Dijkstra + filtro de inventario.
2. `POST /requests` → registra la solicitud pendiente (genera ticket).
3. `POST /requests/evaluate` → (opcional) simulación con Ford-Fulkerson para ver disponibilidad total.
4. `POST /requests/{request_id}/confirm` → descuenta inventario y créditos, crea redención y marca la solicitud como cumplida.

**Inventario**
- `GET /inventory/summary` → resumen por hospital/tipo.
- `PATCH /inventory/adjust` → ajuste directo de stock.
- `PATCH /inventory/{hospital_id}/{blood_type_id}/increase` → entrada de unidades.
- `PATCH /inventory/{hospital_id}/{blood_type_id}/decrease` → salida de unidades.

**Donaciones**
- `POST /donations` → registra donación, actualiza inventario y asigna créditos.

---

## Mapa de algoritmos en el código

| Algoritmo | Implementación | Endpoints que lo usan | Notas |
|-----------|----------------|------------------------|-------|
| UFDS (Union-Find) | `build_region_clusters`, `get_cluster_for_hospital` @app/services/regions.py#14-71 | `GET /hospitals/nearest`, `POST /requests/evaluate`, `GET /requests/mst` | Agrupa hospitales por macro-región para limitar búsquedas. |
| Dijkstra | `find_nearest_hospitals` @app/services/geo.py#74-147 | `GET /hospitals/nearest` | Calcula distancias mínimas y filtra por `required_volume_ml`. |
| Ford-Fulkerson | `_ford_fulkerson`, `evaluate_request_flow` @app/services/flow.py#48-139 | `POST /requests/evaluate` | Verifica si la demanda puede satisfacerse con el stock regional. |
| MST (Kruskal + UFDS) | `build_mst` @app/services/mst.py#51-88 | `GET /requests/mst` | Genera la red logística mínima para visualizaciones. |

## Flujo de usuario

### 1. Dashboard inicial
- Front solicita resumen e historial: `GET /users/{id}/summary`, `GET /users/{id}/history` @app/routers/users.py#16-72.
- Cambio de hospital: `PATCH /users/{id}/hospital` @app/routers/users.py#75-94.

### 2. Canjear sangre (consulta)
1. Usuario ingresa volumen y tipo.
2. Front llama `GET /hospitals/nearest?user_id=...&blood_type_id=...&required_volume_ml=...`.
   - UFDS filtra cluster regional @app/services/regions.py#37-68.
   - Dijkstra calcula distancias @app/services/geo.py#74-147.

### 3. Canjear sangre (confirmación)
1. Crear solicitud: `POST /requests` @app/routers/requests.py#17-40.
2. (Opcional) Simular disponibilidad: `POST /requests/evaluate` @app/routers/requests.py#43-50 (Ford-Fulkerson @app/services/flow.py#48-139).
3. Confirmar y ejecutar canje: `POST /requests/{id}/confirm` @app/routers/requests.py#54-116.
   - Ajusta inventario @app/services/inventory.py#25-70.
   - Descuenta créditos @app/services/credits.py#32-49.
   - Guarda redención.`

### 4. Donaciones
- Registrar donación: `POST /donations` @app/routers/donations.py#12-43.
  - Añade inventario y recompensa créditos @app/services/credits.py#6-29.

### 5. Inventario administrativo
- Consultar stock: `GET /inventory/summary` @app/routers/inventory.py#77-125.
- Ajustes puntuales: `PATCH /inventory/...` @app/routers/inventory.py#128-159 (servicio común @app/services/inventory.py#11-70).

---

## Cómo probar
1. Levantar el servidor: `uvicorn app.main:app --reload`.
2. Visitar `http://localhost:8000/docs` para la documentación automática (Swagger).
3. Usar la carga inicial (`POST /seed/excel`) con los archivos `hospitales.xlsx` y `donantes.xlsx`.
4. Ejecutar los endpoints anteriores para observar el comportamiento de cada algoritmo.

---

## Próximos pasos sugeridos
- Agregar pruebas unitarias para cada servicio de algoritmos.
- Cachear los grafos si los datos crecen.
- Integrar visualizaciones en el frontend (mapas, diagramas).
- Añadir manejo de expiración en inventario antes de correr los algoritmos.
