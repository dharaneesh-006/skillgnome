import os
import time
import random
import json
import hashlib
import google.generativeai as genai
from typing import Any, Dict, List, Optional

class LLMClient:
    """
    Wrapper for Google Gemini API to handle text generation and structured JSON output.
    Includes caching to prevent rate limits.
    """
    def __init__(self, api_key: str, cache_dir: str = ".cache"):
        if not api_key:
            raise ValueError("API Key is required")
        
        genai.configure(api_key=api_key)
        
        # Cache setup
        self.cache_dir = cache_dir
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir)
        
        # Dynamic Model Discovery - Prioritize Stable Models
        self.available_models = []
        self.current_model_index = 0
        self.model = None
        
        try:
            all_models = [m for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
            
            # Priority list: Flash > Pro > Stable > Experimental
            # We look for these substrings in order
            # Flash is prioritized for speed and higher rate limits
            priorities = ['gemini-1.5-flash', 'gemini-1.5-pro', 'gemini-1.0-pro', 'gemini-pro']
            
            # Collect models based on priority
            for p in priorities:
                for m in all_models:
                    if p in m.name and 'exp' not in m.name: # Avoid experimental if possible
                        if m.name not in [model.model_name for model in self.available_models]:
                             self.available_models.append(genai.GenerativeModel(m.name))
            
            # Add any other available models that weren't in the priority list (excluding experimental if we have enough)
            for m in all_models:
                if m.name not in [model.model_name for model in self.available_models]:
                     if 'exp' not in m.name or not self.available_models:
                        self.available_models.append(genai.GenerativeModel(m.name))

            if not self.available_models:
                 raise ValueError("No suitable Gemini model found for this API key.")

            self.model = self.available_models[0]
            print(f"Selected initial model: {self.model.model_name}")
            print(f"Available fallback models: {[m.model_name for m in self.available_models[1:]]}")
                
        except Exception as e:
            print(f"Model discovery failed: {e}. Defaulting to gemini-1.5-flash")
            self.model = genai.GenerativeModel('gemini-1.5-flash')
            self.available_models = [self.model]

    def _get_cache_path(self, prompt: str) -> str:
        """Generates a unique filename for the prompt."""
        hash_obj = hashlib.md5(prompt.encode('utf-8'))
        return os.path.join(self.cache_dir, f"{hash_obj.hexdigest()}.json")

    def _read_cache(self, prompt: str) -> Optional[Any]:
        """Reads from cache if exists."""
        cache_path = self._get_cache_path(prompt)
        if os.path.exists(cache_path):
            try:
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except:
                return None
        return None

    def _write_cache(self, prompt: str, data: Any):
        """Writes response to cache."""
        cache_path = self._get_cache_path(prompt)
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

    def _switch_model(self):
        """Switches to the next available model in the list."""
        if len(self.available_models) <= 1:
            print("No other models available to switch to.")
            return False
        
        self.current_model_index = (self.current_model_index + 1) % len(self.available_models)
        self.model = self.available_models[self.current_model_index]
        print(f"Rate limit hit. Switching to model: {self.model.model_name}")
        return True

    def _retry_on_error(self, func_name, *args, **kwargs):
        """
        Retries a function call with exponential backoff on 429 errors.
        Automatically switches models if rate limit persists.
        """
        max_retries = 5 # Increased retries to allow for model switching
        base_delay = 2
        
        for attempt in range(max_retries):
            try:
                # Dynamically get the method from the current model
                func = getattr(self.model, func_name)
                return func(*args, **kwargs)
            except Exception as e:
                error_str = str(e)
                if "429" in error_str or "quota" in error_str.lower():
                    print(f"Rate limit hit on {self.model.model_name}.")
                    
                    # Try switching models first
                    if self._switch_model():
                        # If we successfully switched, try immediately with the new model
                        # We don't increment attempt here effectively giving fresh retries for new model? 
                        # Or we can just continue loop. Let's continue loop but maybe with short delay.
                        time.sleep(1) 
                        continue
                    
                    # If no switch possible or we cycled back, wait with backoff
                    if attempt < max_retries - 1:
                        delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                        print(f"Retrying in {delay:.2f}s...")
                        time.sleep(delay)
                        continue
                raise e

    def generate_text(self, prompt: str) -> str:
        """
        Generates free-form text response with caching.
        """
        cached = self._read_cache(prompt)
        if cached:
            return cached

        try:
            # Pass the method name as string instead of the bound method
            response = self._retry_on_error('generate_content', prompt)
            text = response.text
            self._write_cache(prompt, text)
            return text
        except Exception as e:
            print(f"Error generating text: {e}")
            return f"Error: {str(e)}"

    def generate_json(self, prompt: str) -> Dict[str, Any]:
        """
        Generates a response and attempts to parse it as JSON with caching.
        """
        cached = self._read_cache(prompt)
        if cached:
            return cached

        json_prompt = f"""
        {prompt}
        
        IMPORTANT: Output ONLY valid JSON. Do not include markdown formatting like ```json ... ```. 
        Just the raw JSON string.
        """
        
        try:
            # Pass the method name as string instead of the bound method
            response = self._retry_on_error('generate_content', json_prompt)
            text = response.text.strip()
            
            # Clean up potential markdown code blocks
            if text.startswith("```json"):
                text = text[7:]
            if text.startswith("```"):
                text = text[3:]
            if text.endswith("```"):
                text = text[:-3]
                
            data = json.loads(text.strip())
            self._write_cache(prompt, data)
            return data
        except json.JSONDecodeError:
            print(f"Failed to decode JSON. Raw output: {text}")
            return {"error": "Failed to parse JSON", "raw": text}
        except Exception as e:
            print(f"Error generating JSON: {e}")
            return {"error": str(e)}
