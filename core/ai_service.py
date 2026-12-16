import json
import re
import requests
from typing import List, Tuple, Optional
from core.config import AiConfig


class AiService:
    """
    Handles AI answer generation for EarthCache and Virtual Cache questions.
    Supports OpenAI, MetaCentrum (CESNET), custom OpenAI-compatible endpoints (vLLM, Ollama),
    and Google Gemini.
    """

    @staticmethod
    def generate_answers(
        config: AiConfig,
        listing: str,
        note: str,
        gc_code: str = "",
        cache_name: str = "",
        prompt_name: Optional[str] = None,
        override_prompt: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Generate concise answers from cache listing and player note using the configured AI provider.
        Returns: (success: bool, text_or_error: str)
        """
        if not config.api_key:
            return False, "AI API key is missing. Please configure it in Settings."

        clean_listing = listing[:15000].strip() if listing else ""
        clean_note = note.strip() if note else "(žádná poznámka hráče)"

        user_content = (
            f"Geocache: {gc_code} - {cache_name}\n\n"
            f"Listing keše:\n{clean_listing}\n\n"
            f"Poznámka hráče z terénu:\n{clean_note}\n\n"
            f"Úkol: Vypracuj velmi stručné, věcné odpovědi na otázky z listingu. "
            f"Formátuj pouze jako číslovaný seznam: 1) ... 2) ... 3) ... Bez zdvořilostních frází."
        )

        active_sp = override_prompt or config.get_system_prompt(prompt_name)
        ok, res = AiService._call_provider(config, user_content, timeout=120, system_prompt=active_sp)
        if ok:
            problem = AiService.answer_problem(res)
            if problem:
                return False, f"The AI produced an unusable answer ({problem}). Try another model."
        return ok, res

    @staticmethod
    def answer_problem(text: str) -> str:
        """Why a generated answer must not be sent (empty / looping / far too long), or '' when it looks usable."""
        t = (text or "").strip()
        if not t:
            return "empty"
        if len(t) > 3000:
            return "far too long for a short answer"
        lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
        counts = {}
        for ln in lines:
            counts[ln] = counts.get(ln, 0) + 1
        if any(n >= 4 and len(ln) > 8 for ln, n in counts.items()):
            return "the same line repeats"
        if len(lines) >= 8 and len(counts) / len(lines) < 0.5:
            return "mostly repeated lines"
        return ""

    @staticmethod
    def test_connection(config: AiConfig, prompt_name: Optional[str] = None) -> Tuple[bool, str]:
        """
        Send a lightweight ping to verify that the API key and endpoint are working.
        For Gemini, also queries model metadata to inspect thinking support.
        Returns: (success: bool, message: str)
        """
        if not config.api_key:
            return False, "API key cannot be empty."

        provider = (config.provider or "").lower().strip()
        if provider == "gemini":
            model_name = config.model.strip() or "gemini-2.5-flash"
            meta_url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}?key={config.api_key.strip()}"
            try:
                r = requests.get(meta_url, timeout=10)
                if r.status_code == 200:
                    mdata = r.json()
                    supports_thinking = bool(mdata.get("thinking", False))
                    disp_name = mdata.get("displayName", model_name)
                    think_info = "podporuje uvažování (thinking)" if supports_thinking else "bez uvažování"
                    return True, f"Spojení úspěšné! Model: {disp_name} ({think_info})"
            except Exception:
                pass

        test_prompt = "Odpověz jedním slovem: OK"
        active_sp = config.get_system_prompt(prompt_name)
        ok, res = AiService._call_provider(config, test_prompt, timeout=30, system_prompt=active_sp)
        if ok:
            clean_res = res.replace("\n", " ").strip()
            return True, f"Connection successful! Response: '{clean_res[:60]}'"
        return False, res

    @staticmethod
    def list_models(config: AiConfig, timeout: int = 20) -> Tuple[bool, "List[str] | str"]:
        """Ask the service which models the key can use. Returns (True, sorted model ids) or (False, error text)."""
        key = (config.api_key or "").strip()
        if not key:
            return False, "Enter the API key first."
        try:
            if (config.provider or "").lower().strip() == "gemini":
                r = requests.get("https://generativelanguage.googleapis.com/v1beta/models",
                                 params={"key": key, "pageSize": 200}, timeout=timeout)
                if r.status_code != 200:
                    return False, f"HTTP {r.status_code}: {r.text[:150]}"
                ids = [m.get("name", "").replace("models/", "") for m in r.json().get("models", [])
                       if "generateContent" in m.get("supportedGenerationMethods", [])]
            else:
                base = (config.base_url or "").strip().rstrip("/") or "https://api.openai.com/v1"
                if base.endswith("/chat/completions"):
                    base = base[:-len("/chat/completions")]
                r = requests.get(f"{base}/models", headers={"Authorization": f"Bearer {key}"}, timeout=timeout)
                if r.status_code != 200:
                    return False, f"HTTP {r.status_code}: {r.text[:150]}"
                data = r.json()
                items = data.get("data", data) if isinstance(data, dict) else data
                ids = [str(m.get("id", "")) if isinstance(m, dict) else str(m) for m in items]
        except Exception as e:
            return False, f"Could not load the list: {e}"
        ids = sorted({i for i in ids if i}, key=str.lower)
        return (True, ids) if ids else (False, "The service returned no models.")

    @staticmethod
    def _call_provider(config: AiConfig, user_content: str, timeout: int = 120, system_prompt: Optional[str] = None) -> Tuple[bool, str]:
        provider = (config.provider or "openai").lower().strip()
        active_sp = system_prompt or config.get_system_prompt()

        try:
            if provider == "gemini":
                model_name = config.model.strip() or "gemini-2.5-flash"
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={config.api_key.strip()}"
                
                budget = getattr(config, "thinking_budget", 1024)
                gen_config = {"temperature": 0.2}
                if budget is not None and budget >= 0:
                    gen_config["thinkingConfig"] = {"thinkingBudget": int(budget)}

                payload = {
                    "systemInstruction": {
                        "parts": [{"text": active_sp}]
                    },
                    "contents": [{
                        "parts": [{"text": user_content}]
                    }],
                    "generationConfig": gen_config
                }
                resp = requests.post(url, json=payload, timeout=timeout)
                if resp.status_code != 200:
                    # If model doesn't support thinkingConfig, gracefully retry without it
                    if "thinking" in resp.text.lower() and "thinkingConfig" in gen_config:
                        del gen_config["thinkingConfig"]
                        resp = requests.post(url, json=payload, timeout=timeout)

                if resp.status_code != 200:
                    try:
                        err_json = resp.json()
                        err_msg = err_json.get("error", {}).get("message", resp.text[:200])
                    except Exception:
                        err_msg = resp.text[:200]
                    return False, f"Gemini API error (HTTP {resp.status_code}): {err_msg}"

                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    return False, "Gemini returned no response candidates."
                parts = candidates[0].get("content", {}).get("parts", [])
                if not parts:
                    return False, "Gemini returned empty parts."
                text = str(parts[0].get("text", "") or "").strip()
                return True, text

            else:
                # OpenAI / MetaCentrum / Custom OpenAI-compatible endpoint
                base = config.base_url.strip() if config.base_url else ""
                if base:
                    if base.endswith("/chat/completions"):
                        endpoint = base
                    else:
                        endpoint = f"{base.rstrip('/')}/chat/completions"
                else:
                    endpoint = "https://api.openai.com/v1/chat/completions"

                model_name = config.model.strip() or "gpt-4o-mini"
                headers = {
                    "Authorization": f"Bearer {config.api_key.strip()}",
                    "Content-Type": "application/json"
                }
                payload = {
                    "model": model_name,
                    "messages": [
                        {"role": "system", "content": active_sp},
                        {"role": "user", "content": user_content}
                    ],
                    "temperature": 0.2,
                    "max_tokens": 4096
                }
                budget = getattr(config, "thinking_budget", 1024)
                if any(model_name.lower().startswith(p) for p in ("o1", "o3", "o4")):
                    if budget <= 0:
                        payload["reasoning_effort"] = "low"
                    elif budget > 2048:
                        payload["reasoning_effort"] = "high"
                    else:
                        payload["reasoning_effort"] = "medium"

                resp = requests.post(endpoint, headers=headers, json=payload, timeout=timeout)
                if resp.status_code != 200:
                    try:
                        err_json = resp.json()
                        err_msg = err_json.get("error", {}).get("message", resp.text[:200])
                    except Exception:
                        err_msg = resp.text[:200]
                    return False, f"AI API error (HTTP {resp.status_code}): {err_msg}"

                data = resp.json()
                choices = data.get("choices", [])
                if not choices:
                    return False, "AI returned no choices."
                msg_obj = choices[0].get("message", {})
                # Only `content` is the answer. `reasoning_content` is the model's private thinking: a thinking model
                # that runs out of tokens leaves `content` empty, and showing its thoughts as the "answer" is wrong.
                text = str(msg_obj.get("content") or "").strip()
                text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE).strip()
                if not text and choices[0].get("finish_reason") != "length":
                    return False, "The model returned an empty answer."
                if choices[0].get("finish_reason") == "length" or not text:
                    return False, (
                        f"The reply of '{model_name}' was cut off at the token limit"
                        f"{' before any answer was written' if not text else ''}. Either it is a thinking model "
                        "that spends the limit on reasoning, or it got stuck repeating itself. Try a non-thinking "
                        "model (e.g. Mistral, Gemma) for answers."
                    )
                return True, text

        except requests.exceptions.Timeout:
            return False, f"AI request timed out after {timeout} seconds."
        except requests.exceptions.ConnectionError as ce:
            return False, f"Connection error reaching AI service: {ce}"
        except Exception as e:
            return False, f"Error calling AI API: {e}"
