# Carpeta `data/eval`

Esta carpeta está orientada a **evaluación y validación**: datasets de evaluación, “golden sets”, resultados de experimentos, métricas, y artefactos usados para medir calidad de modelos, RAG, agentes o pipelines.

- **Propósito principal**: centralizar los insumos y salidas de evaluación para asegurar mejoras medibles a lo largo de los hitos del proyecto.
- **Recomendación**: documenta cada set de evaluación (qué mide, cómo se construyó, criterios de éxito) y evita incluir datos sensibles; si es necesario, usa datos sintéticos o anonimizados.

## Contenido

| Carpeta | Qué es |
| --- | --- |
| `weekly_office_program_performance/` | Un resumen por semana, sin costos, que genera el [pipeline de desempeño de negocio](../pipelines/README.es.md) para revisar cada corrida. No se versiona |
