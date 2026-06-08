from ai_engine.services.ai_check import is_ai_configured, is_puter_browser_mode


def ai_engine_context(request):
    return {
        'ai_configured': is_ai_configured(),
        'puter_browser_mode': is_puter_browser_mode(),
    }
