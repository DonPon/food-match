# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "ollama>=0.3.0",
#     "pydantic>=2.0.0",
#     "python-dotenv>=1.0.1",
# ]
# ///
import os
import json
import sys
from pathlib import Path
from typing import List
from pydantic import BaseModel, Field
from ollama import Client
from dotenv import load_dotenv
import time

# Cargamos el archivo .env
load_dotenv()

class RestaurantVibeTags(BaseModel):
    vibes: List[str] = Field(
        description="List of 3 to 5 highly accurate, unique atmosphere tags. Must choose from or be similar to: 'Bohemian', 'Elegant', 'Innovative', 'Hipster', 'Trendy', 'Cozy', 'Underground', 'Traditional', 'Casual', 'Lively', 'Lakeside', 'Rooftop', 'Cyberpunk'."
    )
    summary_short: str = Field(
        description="A catchy, emotional, and punchy one-sentence summary of the venue's mood or culinary soul in English."
    )

class ZurichAIClassifier:
    def __init__(self, json_path: str, model_name: str = "gpt-oss:120b"):
        self.json_path = Path(json_path)
        self.model_name = model_name
        
        ollama_host = os.environ.get("OLLAMA_HOST")
        ollama_api_key = os.environ.get("OLLAMA_API_KEY")
        
        if not ollama_host or not ollama_api_key:
            print("❌ ERROR: Falta OLLAMA_HOST o OLLAMA_API_KEY en tu archivo .env")
            sys.exit(1)
            
        # Debug de la API Key súper distinguible
        masked_key = f"{ollama_api_key[:6]}...{ollama_api_key[-4:]}" if len(ollama_api_key) > 10 else "Corta/Inválida"
        print("\n" + "="*50)
        print("🔐 [DEBUG AUTHENTICATION]")
        print(f"   🌐 HOST: {ollama_host}")
        print(f"   🔑 KEY:  {masked_key}")
        print("="*50 + "\n")
        
        self.client = Client(
            host=ollama_host,
            headers={'Authorization': f'Bearer {ollama_api_key}'}
        )

    def load_sample(self, limit: int = 5) -> List[dict]:
        if not self.json_path.exists():
            raise FileNotFoundError(f"No encontré el archivo {self.json_path}")
        with open(self.json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
            return data[:limit]

    def classify_place(self, item: dict) -> dict:
        name = item.get("name", {}).get("en", "Unknown Venue")
        categories = ", ".join(item.get("category", {}).keys())
        
        desc_en = item.get("description", {}).get("en", "N/A")
        teaser_en = item.get("textTeaser", {}).get("en", "N/A")
        details_list = item.get("detailedInformation", {}).get("en", [])
        details_en = ", ".join(details_list) if details_list else "N/A"
        
        address_info = item.get("address", {})
        locality = address_info.get("addressLocality", "Zurich").strip()
        street = address_info.get("streetAddress", "N/A")
        
        special_opening = item.get("specialOpeningHoursSpecification", {}).get("en", "N/A")
        
        context = f"""[VENUE NAME]: {name}
[CATEGORIES]: {categories}
[LOCATION]: {street}, {locality}
[TEASER]: {teaser_en}
[DETAILED FEATURES]: {details_en}
[FULL DESCRIPTION]: {desc_en}
[SPECIAL OPENING NOTES]: {special_opening}"""

        print("\n" + "▶"*15 + " DATA SENT TO IA " + "▶"*15)
        print(context.strip())
        print("━"*47)

        # Forzamos las llaves exactas en el prompt porque algunos modelos ignoran el model_json_schema
        prompt = f"""
        You are an elite, trendy food critic and data curator for a next-gen restaurant discovery app.
        Analyze the following venue data from Zurich and extract its 'vibe'.
        
        CRITICAL: Your JSON response MUST use exactly these keys:
        - "vibes": A list of 3 to 5 strings from the allowed list.
        - "summary_short": A catchy one-sentence summary.
        
        VENUE DATA TO ANALYZE:
        {context}
        """

        messages = [
            {"role": "system", "content": "You are a precise data classifier. Output ONLY valid JSON matching the schema. No markdown blocks, no backticks, no conversational text."},
            {"role": "user", "content": prompt}
        ]

        try:
            response = self.client.chat(
                self.model_name,
                messages=messages,
                format=RestaurantVibeTags.model_json_schema(),
                options={"temperature": 0.1}
            )
            
            raw_content = response['message']['content'].strip()
            
            print("◀"*15 + " IA RESPONSE RAW " + "◀"*15)
            print(raw_content)
            print("="*47 + "\n")
            
            # 💡 LIMPIEZA DE EMBARRADITAS DE MARKDOWN
            # Si el modelo necio te regresa ```json ... ``` lo podamos de raíz
            if raw_content.startswith("```"):
                lines = raw_content.splitlines()
                # Quitamos la línea del ```json y la del ``` del final
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines[-1].startswith("\n```"):
                    lines = lines[:-1]
                raw_content = "\n".join(lines).strip()
            
            return json.loads(raw_content)
            
        except Exception as e:
            print(f"❌ Error clasificando {name}: {e}")
            print("="*47 + "\n")
            return {"vibes": ["Casual"], "summary_short": "Error during AI classification."}

    def run_test(self, limit: int = 5):
        print(f"🚀 Leyendo dataset y preparando test para {limit} restaurantes...")
        sample_places = self.load_sample(limit=limit)
        
        test_results = []
        for index, place in enumerate(sample_places, 1):
            name = place.get("name", {}).get("en", "Unknown")
            print(f"🔔 [PROCESANDO {index}/{limit}]: {name}")
            
            ai_data = self.classify_place(place)
            
            enriched_place = place.copy()
            enriched_place["ai_classification"] = ai_data
            test_results.append(enriched_place)
            
        output_path = Path("sample_ai_classified.json")
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(test_results, f, ensure_ascii=False, indent=2)
            
        print(f"🎉 ¡Felicidades jefe! Muestra guardada con éxito en: {output_path.resolve()}")

    def run_pipeline(self, limit: int = None, save_every: int = 10, delay_seconds: float = 2.0):
        """
        Procesa el dataset completo de forma segura.
        
        :param limit: Máximo de lugares a procesar (None para procesar TODOS).
        :param save_every: Guarda el archivo JSON cada X elementos para no perder progreso.
        :param delay_seconds: Tiempo de espera entre peticiones para evitar Rate Limiting.
        """
        print("🚀 Cargando dataset completo...")
        if not self.json_path.exists():
            raise FileNotFoundError(f"No encontré el archivo {self.json_path}")
            
        with open(self.json_path, 'r', encoding='utf-8') as f:
            all_places = json.load(f)
            
        # Si se define un límite lo aplicamos, si no, se va parejo con todo el archivo
        total_to_process = len(all_places) if limit is None else min(limit, len(all_places))
        places_to_process = all_places[:total_to_process]
        
        print(f"📈 Total de lugares a clasificar: {total_to_process}")
        output_path = Path("complete_zurich_places_classified.json")
        
        # Si ya existía un progreso previo, lo cargamos para ver qué podemos recuperar
        processed_results = []
        if output_path.exists():
            try:
                with open(output_path, 'r', encoding='utf-8') as f:
                    processed_results = json.load(f)
                print(f"♻️  Se detectó un archivo previo con {len(processed_results)} lugares ya procesados.")
            except Exception:
                processed_results = []

        # Mapeamos los que ya procesamos por su nombre/id para no repetir llamadas a la IA
        already_processed_names = {p.get("name", {}).get("en") for p in processed_results if "ai_classification" in p}

        for index, place in enumerate(places_to_process, 1):
            name = place.get("name", {}).get("en", "Unknown")
            
            # 🛑 SKIP si ya lo procesamos en una corrida anterior
            if name in already_processed_names:
                print(f"⏩ [SALTANDO {index}/{total_to_process}]: {name} (Ya clasificado)")
                continue
                
            print(f"🔔 [PROCESANDO {index}/{total_to_process}]: {name}")
            
            # Llamada a la IA con tu limpiador de JSON
            ai_data = self.classify_place(place)
            
            enriched_place = place.copy()
            enriched_place["ai_classification"] = ai_data
            processed_results.append(enriched_place)
            
            # 💾 GUARDADO PROGRESIVO: Guarda cada 'save_every' elementos
            if index % save_every == 0 or index == total_to_process:
                print(f"💾 Guardando progreso de respaldo en {output_path}...")
                with open(output_path, 'w', encoding='utf-8') as f:
                    json.dump(processed_results, f, ensure_ascii=False, indent=2)
            
            # ⏱️ DELAY: Pausa estratégica para que el Host/API respire
            if index < total_to_process:
                print(f"⏳ Esperando {delay_seconds} segundos antes del siguiente...")
                time.sleep(delay_seconds)
                
        print(f"\n🎉 ¡Terminamos jefe! Todo el dataset se guardó en: {output_path.resolve()}")

if __name__ == "__main__":
    classifier = ZurichAIClassifier(
        json_path="complete_zurich_places.json", 
        model_name="gemma4:31b"
        # model_name="gpt-oss:120b"

    )
    # classifier.run_test(limit=5)
    # limit=None corre TODA la lista de barras y restaurantes de golpe
    classifier.run_pipeline(limit=None, save_every=10, delay_seconds=0.5)