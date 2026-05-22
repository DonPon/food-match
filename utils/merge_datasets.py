# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
import json
from pathlib import Path

def merge_zurich_datasets(input_folder: str, output_file: str):
    merged_data = {}
    folder = Path(input_folder)
    
    # Busca todos los archivos .json en la carpeta
    json_files = folder.glob("*.json")
    
    for file_path in json_files:
        # Evitamos leer el archivo de salida si lo guardas en la misma carpeta
        if file_path.name == output_file:
            continue
            
        print(f"Leyendo: {file_path.name}")
        with open(file_path, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
                if isinstance(data, list):
                    for item in data:
                        if "identifier" in item:
                            merged_data[item["identifier"]] = item
                elif isinstance(data, dict) and "identifier" in data:
                    merged_data[data["identifier"]] = data
            except json.JSONDecodeError:
                print(f"❌ ¡Rompiste el JSON en este archivo!: {file_path.name}")

    final_list = list(merged_data.values())
    
    output_path = folder / output_file
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(final_list, f, ensure_ascii=False, indent=2)
        
    print(f"\n✨ ¡Listo, jefe! Fusionados {len(final_list)} lugares únicos.")
    print(f"📂 Archivo guardado en: {output_path.resolve()}")

if __name__ == "__main__":
    # Cambia "." por la ruta de tu carpeta si tus JSONs están en otro lado
    merge_zurich_datasets(input_folder=".", output_file="complete_zurich_places.json")