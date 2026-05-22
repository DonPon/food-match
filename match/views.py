import random
import os
import json
from django.shortcuts import render, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth.models import User
from django.db.models import Count
from .models import UserInteraction
from .utils import data_loader
from ollama import Client

def get_demo_user():
    return User.objects.get(username='admin')

def get_next_restaurant(user, seen_ids):
    interacted_ids = UserInteraction.objects.filter(user=user).values_list('restaurant_identifier', flat=True)
    exclude_ids = set(interacted_ids) | set(seen_ids)
    
    available = [r for r in data_loader.restaurants if r['identifier'] not in exclude_ids]
    
    if not available:
        return None
    
    return random.choice(available)

def index(request):
    user = get_demo_user()
    seen_ids = request.session.get('seen_ids', [])
    restaurant = get_next_restaurant(user, seen_ids)
    
    if restaurant:
        seen_ids.append(restaurant['identifier'])
        request.session['seen_ids'] = seen_ids[-50:] # Keep last 50 seen in session
        
    return render(request, 'match/index.html', {'restaurant': restaurant, 'show_controls': True})

from django.views.decorators.csrf import csrf_exempt

@csrf_exempt
def interact(request):
    if request.method == 'POST':
        user = get_demo_user()
        restaurant_id = request.POST.get('restaurant_id')
        interaction_type = request.POST.get('type') # LIKE, DISLIKE, NEUTRAL
        
        if interaction_type in ['LIKE', 'DISLIKE']:
            UserInteraction.objects.update_or_create(
                user=user,
                restaurant_identifier=restaurant_id,
                defaults={'interaction': interaction_type}
            )
        
        # If HTMX request, return the next card partial
        if request.headers.get('HX-Request'):
            seen_ids = request.session.get('seen_ids', [])
            restaurant = get_next_restaurant(user, seen_ids)
            if restaurant:
                seen_ids.append(restaurant['identifier'])
                request.session['seen_ids'] = seen_ids[-50:]
            return render(request, 'match/partials/restaurant_card.html', {'restaurant': restaurant, 'show_controls': True})
            
        return JsonResponse({'status': 'ok'})

def dashboard(request):
    user = get_demo_user()
    liked_interactions = UserInteraction.objects.filter(user=user, interaction='LIKE')
    
    favorites = []
    vibe_counts = {}
    
    for interaction in liked_interactions:
        res = data_loader.get_by_id(interaction.restaurant_identifier)
        if res:
            favorites.append(res)
            vibes = res.get('ai_classification', {}).get('vibes', [])
            for v in vibes:
                vibe_counts[v] = vibe_counts.get(v, 0) + 1
                
    # Recommendations logic
    # Sort vibes by frequency
    sorted_vibes = sorted(vibe_counts.items(), key=lambda x: x[1], reverse=True)
    top_vibes = [v[0] for v in sorted_vibes[:5]]
    
    interacted_ids = UserInteraction.objects.filter(user=user).values_list('restaurant_identifier', flat=True)
    
    recommendations = []
    if top_vibes:
        for res in data_loader.restaurants:
            if res['identifier'] in interacted_ids:
                continue
            
            res_vibes = res.get('ai_classification', {}).get('vibes', [])
            score = len(set(top_vibes) & set(res_vibes))
            if score > 0:
                recommendations.append((res, score))
        
        recommendations.sort(key=lambda x: x[1], reverse=True)
        recommendations = [r[0] for r in recommendations[:5]]

    return render(request, 'match/dashboard.html', {
        'favorites': favorites,
        'recommendations': recommendations,
        'top_vibes': top_vibes
    })

def search(request):
    user = get_demo_user()
    query = request.GET.get('q', '')
    tag = request.GET.get('tag', '')
    
    results = []
    
    if tag:
        results = [r for r in data_loader.restaurants if tag in r.get('ai_classification', {}).get('vibes', [])]
    elif query:
        # Ollama integration
        client = Client(
            host=os.environ.get('OLLAMA_HOST', 'https://ollama.com'),
            headers={'Authorization': 'Bearer ' + os.environ.get('OLLAMA_API_KEY', '')}
        )
        
        # Get all possible vibes for the prompt
        all_vibes = set()
        for r in data_loader.restaurants:
            all_vibes.update(r.get('ai_classification', {}).get('vibes', []))
        
        system_prompt = f"""
        You are an entity extractor for the FoodMatch Zürich application. 
        Analyze the user input and return ONLY a JSON array of vibes that match.
        Available vibes: {list(all_vibes)}
        Strict instructions:
        1. Return ONLY a JSON array with MAX 2 elements, the best matching vibes most representative.
        2. No explanations or markdown.
        3. If no match, return [].
        """
        
        response = client.chat(model='gemma3:27b', messages=[
            {'role': 'system', 'content': system_prompt},
            {'role': 'user', 'content': query}
        ])
        
        try:
            extracted_tags = json.loads(response['message']['content'])
            if extracted_tags:
                # Plan A: Tienen que coincidir TODAS las etiquetas
                #results = [r for r in data_loader.restaurants if set(extracted_tags) & set(r.get('ai_classification', {}).get('vibes', []))]
                results = [r for r in data_loader.restaurants if set(extracted_tags).issubset(set(r.get('ai_classification', {}).get('vibes', [])))] 
                if not results:
                    # Plan B: Si no hubo match perfecto, aflojamos la búsqueda a "al menos una"
                    results = [r for r in data_loader.restaurants if set(extracted_tags) & set(r.get('ai_classification', {}).get('vibes', []))]      
        except:
            results = []

    # Get some common tags for the UI
    common_tags = ["Urban", "Trendy", "Elegant", "Panoramic", "Casual"]
    
    # Refinement step: use LLM to pick the best matches among the tag-filtered results
    if query and results:
        random.shuffle(results)
        MAX_CANDIDATES = 40
        CHUNK_SIZE = 20
        candidates = results[:MAX_CANDIDATES]
        refined_results = []
        
        if 'client' not in locals():
            client = Client(
                host=os.environ.get('OLLAMA_HOST', 'https://ollama.com'),
                headers={'Authorization': 'Bearer ' + os.environ.get('OLLAMA_API_KEY', '')}
            )

        for i in range(0, len(candidates), CHUNK_SIZE):
            chunk = candidates[i:i + CHUNK_SIZE]
            chunk_data = [{
                "id": r['identifier'],
                "name": r.get('name', {}).get('en', ''),
                "summary": r.get('ai_classification', {}).get('summary_short', ''),
                "vibes": r.get('ai_classification', {}).get('vibes', [])
            } for r in chunk]

            refine_prompt = f"""
            The user is looking for: "{query}"
            From the following restaurants, select and rank the best matches that truly capture the essence of the request.
            Return ONLY a JSON array of their "id"s in order of relevance.
            
            Restaurants:
            {json.dumps(chunk_data)}
            """
            
            try:
                response = client.chat(model='gemma3:27b', messages=[
                    {'role': 'system', 'content': "You are a search refinement assistant. Return ONLY a JSON array of IDs. No markdown, no conversational text."},
                    {'role': 'user', 'content': refine_prompt}
                ])
                content = response['message']['content'].strip()
                if '```' in content:
                    content = content.split('```')[1]
                    if content.startswith('json'): content = content[4:]
                    content = content.split('```')[0].strip()
                
                best_ids = json.loads(content)
                id_to_res = {r['identifier']: r for r in chunk}
                for rid in best_ids:
                    rid_str = str(rid)
                    if rid_str in id_to_res:
                        refined_results.append(id_to_res[rid_str])
            except Exception:
                continue
        
        if refined_results:
            results = refined_results
    elif results:
        random.shuffle(results)
    
    return render(request, 'match/search.html', {
        'results': results[:20],
        'common_tags': common_tags,
        'query': query,
        'tag': tag
    })

def restaurant_details(request, restaurant_id):
    restaurant = data_loader.get_by_id(restaurant_id)
    if not restaurant:
        return render(request, 'match/partials/error.html', {'message': 'Restaurant not found'})
    
    # Check current interaction to potentially highlight it or handle UI state
    user = get_demo_user()
    interaction = UserInteraction.objects.filter(user=user, restaurant_identifier=restaurant_id).first()
    
    return render(request, 'match/partials/restaurant_card.html', {
        'restaurant': restaurant,
        'show_controls': True,  # Always show controls so users can change their mind
        'current_interaction': interaction.interaction if interaction else None,
        'is_modal': True
    })
