import os
import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from app.core.config import settings

def train_model() -> None:
    """Trains a TF-IDF + Logistic Regression priority classifier and saves it to disk."""
    # Seed training data
    training_data = [
        # Low Priority
        ("Need password reset for email", "Low"),
        ("Forgot my Active Directory password", "Low"),
        ("Can we update my name in the payroll directory?", "Low"),
        ("Requesting access to standard Zoom channel", "Low"),
        ("Update my contact details in HR system", "Low"),
        ("How to connect to kitchen printer", "Low"),
        ("Typo on the internal HR portal page", "Low"),
        
        # Medium Priority
        ("VPN connection drops frequently", "Medium"),
        ("Unable to access shared folder on network drive", "Medium"),
        ("Office printer is jammed and flashing orange", "Medium"),
        ("Keyboard key 'E' is not working, need a replacement keyboard", "Medium"),
        ("VLC player needs to be installed on my machine", "Medium"),
        ("Requesting license for Microsoft Visio", "Medium"),
        ("Slack app keeps crashing on startup", "Medium"),
        ("Meeting room video conference system has no sound", "Medium"),
        
        # High Priority
        ("Developer laptop won't turn on or boot up", "High"),
        ("Lost my corporate iPhone while traveling", "High"),
        ("Staging database is locked, blocking testing team", "High"),
        ("Unable to push hotfix code to repository due to credentials error", "High"),
        ("Virus warning popup appearing repeatedly on desktop", "High"),
        ("BitLocker recovery key prompt on booting laptop", "High"),
        
        # Critical Priority
        ("Production application is completely down and offline", "Critical"),
        ("Database cluster has crashed and data is corrupted", "Critical"),
        ("Security breach: suspected SQL injection on login portal", "Critical"),
        ("Payment gateway api is throwing 500 error for all customers", "Critical"),
        ("Ransomware screen showing up on accounting server", "Critical"),
        ("Core network switch is offline, entire floor has no internet", "Critical")
    ]
    
    # Extract features and labels
    texts = [item[0] for item in training_data]
    labels = [item[1] for item in training_data]
    
    # Vectorize text using TF-IDF
    vectorizer = TfidfVectorizer(stop_words='english', min_df=1)
    x_train = vectorizer.fit_transform(texts)
    
    # Train Logistic Regression model
    classifier = LogisticRegression(C=1.0, random_state=42, max_iter=1000)
    classifier.fit(x_train, labels)
    
    # Ensure save directory exists
    os.makedirs(settings.MODEL_DIR, exist_ok=True)
    
    # Save objects to files
    joblib.dump(classifier, settings.MODEL_PATH)
    joblib.dump(vectorizer, settings.VECTORIZER_PATH)
    print(f"Model trained successfully! Saved to {settings.MODEL_PATH}")

if __name__ == "__main__":
    train_model()
