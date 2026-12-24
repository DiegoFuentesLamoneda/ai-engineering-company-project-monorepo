# Carpeta `uis`

Esta carpeta contiene **todos los proyectos con interfaz de usuario** para el proyecto transversal de AI Engineering de la compañía — por ejemplo: un sitio web público, un frontend de panel de administración, una interfaz de ecommerce, portales para clientes, aplicaciones Streamlit/Gradio u otras herramientas sólo-frontend.

Los dos proyectos principales que se almacenan aquí son:

- **`website`** — la presencia web pública de la compañía.
- **`backoffice`** — la aplicación interna de administración. Es el lugar ideal para desarrollar múltiples soluciones dentro de un mismo proyecto: autenticación, gestión de personas, gestión de operaciones, comunicación interna y otras capacidades de back-office.

Organiza `uis/` por **distintas áreas de la compañía** — cada subcarpeta agrupa un ámbito diferente (por ejemplo, web pública frente a operaciones internas) e incluye su propia documentación técnica y funcional.

- **Propósito principal**: centralizar en un único lugar todas las aplicaciones frontend que dan soporte a los casos de uso de la compañía.
- **Recomendación**: documenta en este archivo (o en sub-READMEs) las aplicaciones que vayas añadiendo, su objetivo, tecnología usada y cómo ejecutarlas.

## Aplicaciones actuales

| Carpeta | Qué es | Hito |
| --- | --- | --- |
| [`website`](./website/) | Web pública de Nexova | 1 |
| [`talent-lab`](./talent-lab/) | Banco de pruebas de los modelos de dominio | 2 |
| [`backoffice`](./backoffice/) | Aplicación interna de Nexova: panel de operaciones y seguimiento de candidaturas (Next.js) | 3 · 4 |

[`Dockerfile`](./Dockerfile) y [`start.sh`](./start.sh) sirven `website` (:3000) y `backoffice` (:3001) desde **un único contenedor** de `docker compose`. `talent-lab` queda fuera de la imagen. Detalle en [`infra/README.es.md`](../infra/README.es.md).

> _These instructions are also available in [English](./README.md)._
