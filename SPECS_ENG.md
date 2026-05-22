# Technical and Design Specifications: FoodMatch AI (Züri Edition)

This document details the requirements, software architecture, and overall concept for developing the MVP of **FoodMatch AI**, an interactive web application designed to discover dining spots in the city of Zürich. It utilizes a streamlined interface inspired by matchmaking dynamics, combined with tag-based recommendation logic and a natural language assistance engine powered by **cloud-hosted Ollama**.

---

## 1. Executive Summary and Concept

### The Idea

**FoodMatch AI** solves the classic dilemma of *"Where do we want to eat today?"* by turning the restaurant search into a gamified, fast, and personalized experience. Instead of scrolling through endless lists or cluttered maps, users interact with a minimalist feed that showcases one restaurant at a time, making binary or neutral decisions that feed their dining profile in real time.

### The Approach (Streamlined MVP)

To ensure agile development and optimal performance with a medium-sized dataset (612 restaurants, ~120k lines of JSON), the system bypasses complex vector databases. Instead, it utilizes a hybrid approach:

1. **Curated Random Feed:** Gamified discovery that excludes previously evaluated spots (Likes, Dislikes, or Neutrals).
2. **Tag Intersection Filtering:** A native Python recommendation system that cross-references the user's positive interaction history with the JSON metadata.
3. **Natural Language Processing (NLP):** Relying on **cloud-hosted Ollama** exclusively as an *intent-to-structured-tags translator*, preventing any context bloat for the language model.

---

## 2. Structure and Mapping of the JSON Data

The `restaurants_zurich.json` file features a detailed, multilingual data schema. The Django backend must consume and index this file in memory, mapping the fields as follows:

### Field Mapping for Interface and Logic

| App Field | JSON Path | Data Type | Implementation Notes |
| --- | --- | --- | --- |
| **Restaurant ID** | `identifier` | `String` | Primary relational key in SQLite (`UserInteraction`). |
| **Name** | `name.en` | `String` | Fallback to `name.de` if `en` is unavailable. |
| **Short Description** | `ai_classification.summary_short` | `String` | Pre-generated, AI-optimized short summary. |
| **Long Description** | `disambiguatingDescription.en` | `String` | Optionally use `description.en` while stripping HTML tags. |
| **Main Image** | `image.url` | `String` | Absolute URL of the cover photograph. |
| **Secondary Photos** | `photo[].url` | `Array of Strings` | Carousel of additional images of the venue. |
| **Location / Address** | `address` | `Object` | Concatenate `streetAddress`, `postalCode`, and `addressLocality`. |
| **Coordinates** | `geoCoordinates` | `Object` | Contains decimal `latitude` and `longitude` for maps. |
| **Vibes / Tags** | `ai_classification.vibes` | `Array of Strings` | Vector of tags (e.g., `["Urban", "Trendy", "Elegant"]`). |

---

## 3. Functional Requirements (Views and Modules)

**The entire application must be completely in English.**

### View 1: Main Feed (The Culinary "Tinder")

* **Visual Interface:** Clean, content-focused layout (Dark Mode suggested). It features a central card displaying an image carousel pulled from the `photo` node and the `image.url` cover, the venue's name, location, short description (`summary_short`), and visual blocks showing the tags fetched from `ai_classification.vibes`.
* **Interaction Mechanics:** Three physical control buttons:
* `[ ❌ Dislike ]`: Logs the negative feedback in the database linked to the JSON `identifier`. The restaurant is permanently hidden from the feed and omitted from future recommendations.
* `[ 😐 Neutral ]`: Skips the current restaurant and moves to the next one without saving affinity to the database, but marks it as "seen" in the in-memory session to avoid immediate repetition.
* `[ ❤️ Like ]`: Logs positive affinity tied to the `identifier`. Saves the restaurant to the user's profile in SQLite and extracts its `vibes` to feed the recommendation engine.


* **Asynchronous Behavior (AJAX/Fetch):** Clicking any button sends the data to the backend in the background. The current card fades out, and the next random restaurant loads instantly without reloading the page.

### View 2: Recommendations and Suggestions Dashboard

This section is split into two blocks driven strictly by SQLite storage and JSON lookups:

* **Block A ("Your Favorites"):** A historical list of restaurants liked by the user. Fetches data in real time from the JSON file using the `identifier` stored in the database.
* **Block B ("Suggested For You"):**
* The backend extracts all `vibes` from the user's liked restaurants and calculates tag frequency to chart preferences (e.g., if there are 3 likes on restaurants with a `"Sophisticated"` vibe and 2 with `"Trendy"`, those become the core weights of the profile).
* It queries the JSON to find restaurants that the user **has not seen or voted on yet**, but which contain those high-affinity tags in their `ai_classification.vibes` field.
* Displays a Top 5 list of automated recommendations based on this match.



### View 3: Smart Search Module (Filters + AI)

Allows users to find specific spots using two complementary modes:

1. **Direct Tag Filtering:** Quick-click buttons featuring the most common vibes found in the JSON (e.g., `"Urban"`, `"Trendy"`, `"Elegant"`, `"Family-friendly"`, `"Casual"`). Clicking a button triggers Python to instantly filter the JSON locally.
2. **Prompt-Based Search (Ollama AI):**
* A free-text input field where users type in natural language (e.g., *"A sophisticated spot to grab fine cocktails that feels urban"*).
* The backend captures this string and makes an HTTP call to **cloud-hosted Ollama**.
* The AI model processes the text and acts as an entity extractor, returning strictly an array of strings that map to the official vibes defined in the Zürich JSON (e.g., `["Sophisticated", "Urban", "Trendy"]`).
* Django receives these structured tags and runs an intersection filter on the local, in-memory JSON.



---

## 4. Data Model Design (Django ORM)

Logical database structure required to support the data flow and log user interactions using the unique JSON `identifier`:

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
    # Stored as CharField since 'identifier' in the JSON is a string (e.g., "1012539")
    restaurant_identifier = models.CharField(max_length=50, db_index=True)
    interaction = models.CharField(max_length=7, choices=INTERACTION_CHOICES)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'restaurant_identifier')  # Prevents duplicate votes
        verbose_name = "User Interaction"
        verbose_name_plural = "User Interactions"

```

## 5. Prompting Strategy for Ollama (Natural Language Filter)

To avoid latency issues and context overflow errors triggered by the 100,000-line JSON payload, the cloud-based Ollama model will be locked down strictly as a tag extractor.
Payload structure sent to Ollama:
System Prompt:

```
You are an entity extractor and support AI for the FoodMatch Zürich application. 
Your sole task is to analyze user text input and map their desires to a list of standardized tags (vibes).

Available vibes in the system: ["Accessible", "Active", "Aesthetic", "After-hours", "After-work", "Airy", "Al Fresco", "Alpine", "Alternative", "Alternative and Arty", "Architectural", "Aromatic", "Artisan", "Artisanal", "Artistic", "Arty", "Atmosphere", "Atmospheric", "Authentic", "Avant-garde", "Bars & Lounges", "Bistro", "Bohemian", "Boutique", "Breakfast-focused", "Bright", "Budget-friendly", "Business", "Business-friendly", "Bustling", "Campy", "Carefree", "Casual", "Charming", "Cheerful", "Chic", "Chill", "Choice Spirits", "Cinematic", "Classic", "Classy", "Clubs & Discos", "Cocktail Bar", "Cocktail-focused", "Colorful", "Comfort Food", "Community-focused", "Contemporary", "Convenient", "Convivial", "Cool and Trendy", "Cosmopolitan", "Cosy", "Cozy", "Craft-focused", "Creative", "Culinary", "Culinary Experience", "Culinary-focused", "Cult", "Cult Classic", "Cultural", "Cultural Locale", "Cultural and Inspiring", "Cultured", "Curated", "Design-led", "Down-to-earth", "Dynamic", "Eclectic", "Eco-conscious", "Eco-friendly", "Educational", "Electric", "Electronic", "Elegant", "Energetic", "Ethical", "Exclusive", "Exotic", "Experiential", "Experimental", "Family-Friendly", "Family-friendly", "Family-run", "Farm-to-table", "Fashionable", "Fast-Casual", "Fast-paced", "Fine Dining", "French", "French charm", "Fresh", "Friendly", "Fusion", "Garden", "Glamorous", "Glamorous and Chic", "Gourmet", "Gritty", "Group-friendly", "Health-Conscious", "Health-conscious", "Healthy", "Hearty", "Hidden Gem", "High Energy", "High-Energy", "High-Quality", "High-end", "High-spirited", "Hip", "Hip-Hop / Rap / Reggae", "Hipster", "Historic", "Historical", "Homely", "Homey", "Hospitality", "House / Techno / Electro", "Iconic", "Idyllic", "Immersive", "Inclusive", "Industrial", "Informal", "Informal and friendly", "Innovative", "Insider Tip", "Intellectual", "Interactive", "International", "Intimate", "Inviting", "Italian", "Jazz", "LGBTQ+ Friendly", "Laid back", "Laid-back", "Lakeside", "Legendary", "Live Music", "Lively", "Lively and Cheerful", "Local", "Local Favorite", "Loud", "Lounge", "Luxurious", "Maritime", "Mature", "Meat-centric", "Mediterranean", "Minimalist", "Minimalistic", "Modern", "Moody", "Multicultural", "Music Bar / Live Music", "Music-centric", "Musical", "Nature-focused", "Nature-inspired", "Nature-oriented", "Neighborhood", "Neighborhood Bar", "Neighborhood Gem", "Neighborhood Hangout", "Nightlife", "No-frills", "Nordic", "Nostalgic", "Open-air", "Open-air Area", "Opulent", "Organic", "Outdoor", "Outdoorsy", "Panoramic", "Passionate", "Peaceful", "Picturesque", "Plant-Based", "Plant-based", "Playful", "Productive", "Quick bite", "Quiet", "Quirky", "Refined", "Regional", "Relaxed", "Relaxed and Cozy", "Relaxing", "Reliable", "Retro", "Retro-chic", "Riverside", "Rock", "Rock & Roll", "Romantic", "Rustic", "Scenic", "Seasonal", "Sociable", "Social", "Sophisticated", "Spacious", "Speakeasy", "Specialized", "Sporty", "Street Food", "Student-friendly", "Stylish", "Summer", "Summer-ready", "Summer-vibes", "Sustainable", "Sweet", "Sweet Tooth", "Theatrical", "Thematic", "Themed", "Timeless", "Tourist-Friendly", "Tourist-friendly", "Traditional", "Traditional and Down-to-earth", "Travel-friendly", "Trendy", "Tropical", "Uncomplicated", "Unconventional", "Underground", "Unique", "Unpretentious", "Upscale", "Urban", "Urban Jungle", "Urban Oasis", "Vacation", "Vegetarian", "Versatile", "Vibrant", "Vintage", "Waterfront", "Welcoming", "Wine-focused", "Young", "Zen", "authentic", "bright", "casual", "community-focused", "convivial", "cozy", "creative", "down-to-earth", "eclectic", "elegant", "family-friendly", "fusion", "gourmet", "hearty", "intimate", "laid-back", "modern", "outdoorsy", "picturesque", "relaxed", "rustic", "scenic", "social", "themed", "traditional", "trendy", "uncomplicated", "unpretentious", "urban"]

Strict instructions:
1. Return ONLY a JSON array containing the tags that match the user's description.
2. Do not include any explanations, greetings, or Markdown formatting.
3. If no tags match, return an empty array [].

```

* **Sample User Input:** *"I want a bar to visit with friends that features signature cocktails in a sophisticated yet modern and casual atmosphere"*
* **Expected Ollama JSON Response:** `["Urban", "Trendy", "Sophisticated", "Elegant", "Casual"]`

This design ensures that the AI's computational footprint remains minimal and that web app response times remain optimal for the end user.

---

## 6. Technical Details

The application must use Django for the backend (running strictly via `uv`; the environment has no native Python installed, only `uv`, and the `.venv` is already initialized inside the project folder). The frontend must not use React or any library requiring additional software installations, sticking strictly to HTML, HTMX, JavaScript, CSS, Tailwind, Bootstrap, AJAX, etc. Use a modern Dark Mode style; the app must be highly visually appealing, utilizing expandable cards for restaurants and dashboard sections.

For now, the database will be SQLite.
Restaurants are stored in the file located at `/Users/franz/Code/restaurant-match/complete_zurich_places_classified.json` (or via its relative path `complete_zurich_places_classified.json`).
Ignore all contents within the `utils/` directory.

Also, note that an `.env` file will hold the Ollama credentials (`OLLAMA_API_KEY`). Below is an implementation example for authenticating and interacting with the Ollama API:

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