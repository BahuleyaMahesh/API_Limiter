# AdaptiveRateLimiter 🛡️

A production-grade, intelligent API rate-limiting subsystem that dynamically blocks or throttles requests based on user behavior analysis using Machine Learning (Isolation Forests).

## Architecture

```text
[Client] --> [FastAPI Rate Limiter Middleware] --> [Protected App Endpoints]
                           |                             |
                           v                             v
                   [ Redis Cluster ]               [ ML Model Evaluator ]
             Track RPM & Timestamps          Isolation Forest predicts Anomaly
                                             (Normal | Throttle | Block)
```

## Features
- **Dynamic Mitigation:** Identifies behavioral anomalies in real-time.
- **ML Powered:** Unsupervised anomaly detection of traffic vectors (`request_count`, `time_interval_ms`).
- **Distributed State:** `Redis` allows sharing limit state seamlessly between workers and instances.
- **RESTful API:** Integrates tightly into existing `FastAPI` backends via dependencies/middlewares.

## Setup Instructions

Ensure you have Docker and Docker Compose installed.

1. **Clone this repository** (or navigate to the directory).
2. **Run via Docker Compose**:
   ```bash
   docker-compose up --build
   ```

The service will start at `http://localhost:8000`.

## API Usage Example

1. **Check System Health**
   ```bash
   curl -X GET http://localhost:8000/
   ```

2. **Access Secure Endpoint**
   ```bash
   curl -X GET http://localhost:8000/secure
   ```

3. **Check Your Client Stats**
   ```bash
   curl -X GET http://localhost:8000/stats
   ```

4. **Simulate a Bot Attack (Burst Traffic)**
   This test automatically simulates rapid traffic to observe the AI adapting to block the virtual client.
   ```bash
   curl -X POST http://localhost:8000/simulate \
     -H "Content-Type: application/json" \
     -d '{"client_id": "bot_script", "count": 150, "interval_ms": 20}'
   ```
   *Expected result: You will see records of throttled responses and eventually blocked requests.*

## Future Improvements
- **Live Retraining**: Periodically retrain the Isolation Forest model asynchronously using a background job (e.g., Celery) to adapt to shifting "normal" behavior instead of relying on baseline synthetic training.
- **Advanced Features**: Track more dimensionality like Request Headers, User-Agents, or varying IP subnets.
- **Dashboard**: Develop a lightweight React dashboard for security engineers to visualize anomalies and whitelist/blacklist domains.
