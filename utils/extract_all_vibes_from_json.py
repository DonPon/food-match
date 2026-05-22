import json

# Ruta de tu archivo JSON
json_file_path = "complete_zurich_places_classified.json"

try:
    with open(json_file_path, "r", encoding="utf-8") as file:
        data = json.load(file)

    # Usamos un conjunto (set) para evitar duplicados automáticamente
    all_vibes = set()

    # Recorremos cada restaurante en el JSON
    for restaurant in data:
        # Accedemos de forma segura a la propiedad anidada
        ai_classification = restaurant.get("ai_classification", {})
        if ai_classification:
            vibes = ai_classification.get("vibes", [])
            # Agregamos los vibes encontrados al conjunto
            for vibe in vibes:
                all_vibes.add(vibe)

    # Convertimos a una lista ordenada alfabéticamente
    sorted_vibes = sorted(list(all_vibes))

    # Imprimimos el resultado
    print(f"✅ Se encontraron {len(sorted_vibes)} vibes únicos:")
    print(json.dumps(sorted_vibes))

except FileNotFoundError:
    print(f"❌ Error: No se encontró el archivo '{json_file_path}'. Asegúrate de que el nombre sea correcto.")
except json.JSONDecodeError:
    print("❌ Error: El archivo no tiene un formato JSON válido.")
except Exception as e:
    print(f"❌ Ocurrió un error inesperado: {e}")