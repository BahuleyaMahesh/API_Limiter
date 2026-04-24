import numpy as np
from sklearn.ensemble import IsolationForest
from app.utils import get_logger

logger = get_logger("model")

class BehaviorAnomalyDetector:
    def __init__(self):
        # Isolation Forest for detecting abnormal traffic patterns
        self.model = IsolationForest(contamination=0.05, random_state=42)
        self.is_trained = False
        self._train_initial_model()

    def _train_initial_model(self):
        """
        Train the model with synthetic 'normal' and 'anomalous' data
        so it can enforce intelligent limits immediately on startup.
        Features: [request_count (in 60s window), avg_time_interval_ms]
        """
        logger.info("Training Isolation Forest with synthetic traffic data...")
        
        # Normal behavior: 1-40 req/min, 1500-60000ms interval
        normal_data = np.column_stack((
            np.random.randint(1, 40, 500),
            np.random.randint(1500, 60000, 500)
        ))
        
        # Anomalous behavior (Bot/Scraper): High requests, low interval
        anomalous_data = np.column_stack((
            np.random.randint(80, 200, 50),
            np.random.randint(10, 500, 50)
        ))
        
        training_data = np.vstack((normal_data, anomalous_data))
        self.model.fit(training_data)
        self.is_trained = True
        logger.info("Model training complete.")

    def evaluate(self, request_count: int, avg_interval_ms: float) -> dict:
        """
        Evaluates a user's behavior.
        Returns a dict with 'status' ('normal', 'throttle', 'block') and 'score'.
        """
        if not self.is_trained:
            return {"status": "normal", "score": 0.0}
            
        X = np.array([[request_count, avg_interval_ms]])
        prediction = self.model.predict(X)[0]
        score = float(self.model.score_samples(X)[0])
        
        if prediction == 1:
            status = "normal"
        else:
            # Differentiate between slight anomaly (throttle) and strong anomaly (block)
            if score < -0.6 or request_count >= 80:
                status = "block"
            else:
                status = "throttle"
                
        return {"status": status, "score": score}

# Global singleton instance
detector = BehaviorAnomalyDetector()
