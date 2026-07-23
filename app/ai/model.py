import os
import joblib
from app.core.config import settings

def predict_priority(title: str, description: str) -> str:
    """Predicts ticket priority using a trained model. Falls back to Medium if not trained."""
    try:
        if os.path.exists(settings.MODEL_PATH) and os.path.exists(settings.VECTORIZER_PATH):
            model = joblib.load(settings.MODEL_PATH)
            vectorizer = joblib.load(settings.VECTORIZER_PATH)
            
            text = f"{title} {description}"
            vec_text = vectorizer.transform([text])
            prediction = model.predict(vec_text)[0]
            return str(prediction)
    except Exception as e:
        # Fail silently and return fallback
        pass
    
    # Simple rule-based fallback if model is not loaded/trained
    text_lower = f"{title} {description}".lower()
    if any(word in text_lower for word in ["urgent", "down", "critical", "broken", "crash"]):
        return "Critical"
    elif any(word in text_lower for word in ["high", "major", "error", "block"]):
        return "High"
    elif any(word in text_lower for word in ["low", "minor", "typo"]):
        return "Low"
        
    return "Medium"
