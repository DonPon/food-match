# Especificaciones Técnicas y de Diseño: FoodMatch IA (Züri Edition)

Este documento detalla los requerimientos, la arquitectura de software y el concepto general para el desarrollo del MVP de **FoodMatch IA**, una aplicación web interactiva diseñada para descubrir establecimientos gastronómicos en la ciudad de Zürich utilizando una interfaz simplificada inspirada en dinámicas de emparejamiento, combinada con lógica de recomendación basada en etiquetas y un motor de asistencia por lenguaje natural con **Ollama hospedado en la nube**.

---

## 1. Resumen Ejecutivo y Concepto

### La Idea
**FoodMatch IA** resuelve el dilema clásico de *"¿Dónde queremos comer hoy?"* transformando la búsqueda de restaurantes en una experiencia lúdica, rápida y personalizada. En lugar de navegar por listas infinitas o mapas saturados, el usuario interactúa con un feed minimalista enfocado en un restaurante a la vez, tomando decisiones binarias o neutrales que alimentan su perfil gastronómico en tiempo real.

### El Enfoque (MVP Simplificado)
Para garantizar un desarrollo ágil y un rendimiento óptimo con un volumen de datos intermedio (612 restaurantes, ~120k líneas de JSON), el sistema prescinde de bases de datos vectoriales complejas. En su lugar, utiliza un enfoque híbrido:
1. **Feed Aleatorio Curado:** Descubrimiento gamificado que excluye elementos ya evaluados (Likes, Dislikes o Neutros).
2. **Filtrado por Intersección de Etiquetas:** Sistema de recomendación nativo en Python que cruza el historial de interacciones positivas del usuario con los metadatos del JSON.
3. **Procesamiento de Lenguaje Natural (NLP):** Uso de **Ollama en la nube** exclusivamente como un *traductor de intenciones a etiquetas estructuradas*, evitando la saturación del contexto del modelo de lenguaje.

---

## 2. Estructura y Mapeo del JSON de Datos

El archivo `restaurants_zurich.json` cuenta con un esquema de datos detallado y multilingüe. El backend de Django deberá consumir e indexar en memoria este archivo mapeando los campos de la siguiente manera:

### Mapeo de Campos para la Interfaz y Lógica

| Campo en la App | Ruta en el JSON | Tipo de Dato | Notas de Implementación |
| :--- | :--- | :--- | :--- |
| **ID del Restaurante** | `identifier` | `String` | Llave primaria de relación en SQLite (`UserInteraction`). |
| **Nombre** | `name.en` | `String` | Respaldo en `name.de` si `en` no está disponible. |
| **Descripción Corta** | `ai_classification.summary_short` | `String` | Resumen optimizado generado previamente por IA. |
| **Descripción Larga** | `disambiguatingDescription.en` | `String` | Opcionalmente usar `description.en` limpiando tags HTML. |
| **Imagen Principal** | `image.url` | `String` | URL absoluta de la fotografía de portada. |
| **Fotos Secundarias** | `photo[].url` | `Array of Strings` | Carrusel de imágenes adicionales del local. |
| **Ubicación / Dirección**| `address` | `Object` | Concatenar `streetAddress` y `postalCode` + `addressLocality`. |
| **Coordenadas** | `geoCoordinates` | `Object` | Contiene `latitude` y `longitude` decimales para mapas. |
| **Vibes / Tags** | `ai_classification.vibes` | `Array of Strings` | Vector de etiquetas (ej. `["Urban", "Trendy", "Elegant"]`). |

---

## 3. Requerimientos Funcionales (Vistas y Módulos)
**Toda la aplicación debe ser completamente en ingles.**

### Vista 1: El Feed Principal ("Tinder" Gastronómico)
* **Interfaz Visual:** Diseño limpio, enfocado en el contenido (Dark Mode sugerido). Presenta una tarjeta central con un carrusel de imágenes extraídas del nodo `photo` y la portada `image.url`, nombre del establecimiento, ubicación, la descripción corta (`summary_short`) y bloques visuales con las etiquetas obtenidas de `ai_classification.vibes`.
* **Mecánica de Interacción:** Tres botones físicos de control:
    * `[ ❌ Dislike ]`: Registra la desaprobación en la base de datos vinculada al `identifier` del JSON. El restaurante se oculta permanentemente del feed y no se toma en cuenta para futuras recomendaciones.
    * `[ 😐 Neutral ]`: Omite el restaurante actual y pasa al siguiente sin guardar afinidad en base de datos, pero lo marca como "visto" en la sesión en memoria para evitar repeticiones inmediatas.
    * `[ ❤️ Like ]`: Registra la afinidad positiva vinculada al `identifier`. Guarda el restaurante en el perfil del usuario en SQLite y extrae sus `vibes` para nutrir el motor de sugerencias.
* **Comportamiento Asíncrono (AJAX/Fetch):** Al presionar cualquier botón, los datos se envían al backend en segundo plano. La tarjeta actual se desvanece y carga el siguiente restaurante aleatorio instantáneamente sin recargar la página.

### Vista 2: Panel de Recomendaciones y Sugerencias
Esta sección se divide en dos bloques basados estrictamente en el almacenamiento de SQLite y la lectura del JSON:
* **Bloque A ("Tus Favoritos"):** Un listado histórico de los restaurantes a los que el usuario ha otorgado un `LIKE`. Jala los datos en tiempo real del JSON usando el `identifier` registrado en la base de datos.
* **Bloque B ("Te Sugerimos"):**
    * El backend extrae todos los `vibes` de los restaurantes con `LIKE` de dicho usuario y calcula la frecuencia de las etiquetas para definir sus preferencias (ej. si hay 3 likes a restaurantes con el vibe `"Sophisticated"` y 2 con `"Trendy"`, esos son los componentes fuertes del perfil).
    * Se realiza una consulta al JSON para encontrar restaurantes que el usuario **no haya visto ni votado aún**, pero que contengan en su campo `ai_classification.vibes` dichas etiquetas de alta afinidad.
    * Se presenta un Top 5 de recomendaciones automáticas basadas en esta coincidencia.

### Vista 3: Módulo de Búsqueda Inteligente (Filtros + IA)
Permite al usuario encontrar lugares específicos mediante dos modalidades complementarias:
1. **Filtro por Etiquetas Directas:** Botones rápidos con los vibes más comunes encontrados en el JSON (ej. `"Urban"`, `"Trendy"`, `"Elegant"`, `"Family-friendly"`, `"Casual"`). Al hacer clic, Python filtra el JSON localmente de manera inmediata.
2. **Búsqueda por Prompt (Ollama AI):**
    * Un campo de texto libre donde el usuario escribe en lenguaje natural (ej. *"Un lugar sofisticado para tomar buenos cocteles que se sienta urbano"*).
    * El backend toma este string y realiza una llamada HTTP a **Ollama en la nube**.
    * El modelo de IA procesa el texto y actúa como un extractor de entidades, devolviendo exclusivamente un array de strings que mapean con los vibes oficiales definidos en el JSON de Zürich (ej. `["Sophisticated", "Urban", "Trendy"]`).
    * Django recibe estos tags estructurados y ejecuta el filtro de intersección en el JSON local en memoria.

---

## 4. Diseño del Modelo de Datos (Django ORM)

Estructura lógica de la base de datos necesaria para soportar el flujo de datos y registrar las interacciones utilizando el `identifier` único del JSON:

```python
from django.db import models
from django.contrib.auth.models import User

class UserInteraction(models.Model):
    INTERACTION_CHOICES = [
        ('LIKE', 'Like'),
        ('DISLIKE', 'Dislike'),
        ('NEUTRAL', 'Neutral'),
    ]
    
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interactions')
    # Usamos CharField porque 'identifier' en el JSON es una cadena de texto (ej. "1012539")
    restaurant_identifier = models.CharField(max_length=50, db_index=True)
    interaction = models.CharField(max_length=7, choices=INTERACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'restaurant_identifier')  # Evita duplicidad de votos
        verbose_name = "Interacción de Usuario"
        verbose_name_plural = "Interacciones de Usuarios"
```

## 5. Estrategia de Prompting para Ollama (Filtro de Lenguaje Natural)

Para evitar latencia y fallos por desbordamiento de contexto debido a las 100,000 líneas del JSON, el modelo de Ollama en la nube será configurado estrictamente como un extractor de etiquetas.
Estructura del Payload enviado a Ollama:
System Prompt:

Eres un extractor de entidades e IA de soporte para la aplicación FoodMatch Zürich. 
Tu única tarea es analizar el texto del usuario y mapear sus deseos con una lista de etiquetas estandarizadas (vibes).

Vibes disponibles en el sistema: ["Accessible", "Active", "Aesthetic", "After-hours", "After-work", "Airy", "Al Fresco", "Alpine", "Alternative", "Alternative and Arty", "Architectural", "Aromatic", "Artisan", "Artisanal", "Artistic", "Arty", "Atmosphere", "Atmospheric", "Authentic", "Avant-garde", "Bars & Lounges", "Bistro", "Bohemian", "Boutique", "Breakfast-focused", "Bright", "Budget-friendly", "Business", "Business-friendly", "Bustling", "Campy", "Carefree", "Casual", "Charming", "Cheerful", "Chic", "Chill", "Choice Spirits", "Cinematic", "Classic", "Classy", "Clubs & Discos", "Cocktail Bar", "Cocktail-focused", "Colorful", "Comfort Food", "Community-focused", "Contemporary", "Convenient", "Convivial", "Cool and Trendy", "Cosmopolitan", "Cosy", "Cozy", "Craft-focused", "Creative", "Culinary", "Culinary Experience", "Culinary-focused", "Cult", "Cult Classic", "Cultural", "Cultural Locale", "Cultural and Inspiring", "Cultured", "Curated", "Design-led", "Down-to-earth", "Dynamic", "Eclectic", "Eco-conscious", "Eco-friendly", "Educational", "Electric", "Electronic", "Elegant", "Energetic", "Ethical", "Exclusive", "Exotic", "Experiential", "Experimental", "Family-Friendly", "Family-friendly", "Family-run", "Farm-to-table", "Fashionable", "Fast-Casual", "Fast-paced", "Fine Dining", "French", "French charm", "Fresh", "Friendly", "Fusion", "Garden", "Glamorous", "Glamorous and Chic", "Gourmet", "Gritty", "Group-friendly", "Health-Conscious", "Health-conscious", "Healthy", "Hearty", "Hidden Gem", "High Energy", "High-Energy", "High-Quality", "High-end", "High-spirited", "Hip", "Hip-Hop / Rap / Reggae", "Hipster", "Historic", "Historical", "Homely", "Homey", "Hospitality", "House / Techno / Electro", "Iconic", "Idyllic", "Immersive", "Inclusive", "Industrial", "Informal", "Informal and friendly", "Innovative", "Insider Tip", "Intellectual", "Interactive", "International", "Intimate", "Inviting", "Italian", "Jazz", "LGBTQ+ Friendly", "Laid back", "Laid-back", "Lakeside", "Legendary", "Live Music", "Lively", "Lively and Cheerful", "Local", "Local Favorite", "Loud", "Lounge", "Luxurious", "Maritime", "Mature", "Meat-centric", "Mediterranean", "Minimalist", "Minimalistic", "Modern", "Moody", "Multicultural", "Music Bar / Live Music", "Music-centric", "Musical", "Nature-focused", "Nature-inspired", "Nature-oriented", "Neighborhood", "Neighborhood Bar", "Neighborhood Gem", "Neighborhood Hangout", "Nightlife", "No-frills", "Nordic", "Nostalgic", "Open-air", "Open-air Area", "Opulent", "Organic", "Outdoor", "Outdoorsy", "Panoramic", "Passionate", "Peaceful", "Picturesque", "Plant-Based", "Plant-based", "Playful", "Productive", "Quick bite", "Quiet", "Quirky", "Refined", "Regional", "Relaxed", "Relaxed and Cozy", "Relaxing", "Reliable", "Retro", "Retro-chic", "Riverside", "Rock", "Rock & Roll", "Romantic", "Rustic", "Scenic", "Seasonal", "Sociable", "Social", "Sophisticated", "Spacious", "Speakeasy", "Specialized", "Sporty", "Street Food", "Student-friendly", "Stylish", "Summer", "Summer-ready", "Summer-vibes", "Sustainable", "Sweet", "Sweet Tooth", "Theatrical", "Thematic", "Themed", "Timeless", "Tourist-Friendly", "Tourist-friendly", "Traditional", "Traditional and Down-to-earth", "Travel-friendly", "Trendy", "Tropical", "Uncomplicated", "Unconventional", "Underground", "Unique", "Unpretentious", "Upscale", "Urban", "Urban Jungle", "Urban Oasis", "Vacation", "Vegetarian", "Versatile", "Vibrant", "Vintage", "Waterfront", "Welcoming", "Wine-focused", "Young", "Zen", "authentic", "bright", "casual", "community-focused", "convivial", "cozy", "creative", "down-to-earth", "eclectic", "elegant", "family-friendly", "fusion", "gourmet", "hearty", "intimate", "laid-back", "modern", "outdoorsy", "picturesque", "relaxed", "rustic", "scenic", "social", "themed", "traditional", "trendy", "uncomplicated", "unpretentious", "urban"]

Instrucciones estrictas:
1. Retorna ÚNICAMENTE un arreglo JSON con las etiquetas que coincidan con la descripción del usuario.
2. No incluyas explicaciones, saludos ni formato Markdown.
3. Si ninguna etiqueta coincide, regresa un arreglo vacío [].

* **User Input Ejemplo:** *"Quiero un bar para ir con amigos que tenga cocteles de autor en un ambiente elegante pero moderno e informal"*
* **JSON Response Esperado de Ollama:** `["Urban", "Trendy", "Sophisticated", "Elegant", "Casual"]`


Este diseño garantiza que el costo computacional de la IA sea mínimo y que la velocidad de respuesta de la aplicación web sea óptima para el usuario final.

## 6. Detalles técnicos
La aplicación debe usar Django para el backend (usando estrictamente uv, la máquina no tiene instalado python nativo, solamente uv, y de hecho el.venv ya esta creado adentro del mismo folder del proyecto), y para el frontend no debe usar react o librerias que requieran de la instalacion de software adicional, debe estar limitado a html, htmx, javascript, css, tailwind, bootstrap, ajax, etc. Usar modo oscuro y moderno, debe ser visualmente muy atractiva la app, usando tarjetas expandibles para los restaurantes y secciones.
De momento usar base de datos sqlite.
Los restaurantes estan guardados en el archivo "/Users/franz/Code/restaurant-match/complete_zurich_places_classified.json" (o relativo como "complete_zurich_places_classified.json").
Ignorar todo lo que hay dentro del folder "utils/"
Tambien considera que habrá un archivo .env con las credenciales de ollama (OLLAMA_API_KEY) y aqui esta un ejemplo de como autenticar y usar la API de ollama:
```python
import os
from ollama import Client

client = Client(
    host="https://ollama.com",
    headers={'Authorization': 'Bearer ' + os.environ.get('OLLAMA_API_KEY')}
)

messages = [
  {
    'role': 'user',
    'content': 'Why is the sky blue?',
  },
]

for part in client.chat('gemma3:27b', messages=messages, stream=True):
  print(part['message']['content'], end='', flush=True)
```