# Observability Documentation

This document outlines the observability strategy for the Authorize.Net Payment Integration Application, including metrics, logging, tracing, and monitoring approaches.

---

## Table of Contents

1. [Overview](#overview)
2. [Current State](#current-state)
3. [Metrics Strategy](#metrics-strategy)
4. [Logging Strategy](#logging-strategy)
5. [Tracing Strategy](#tracing-strategy)
6. [Monitoring and Alerting](#monitoring-and-alerting)
7. [Implementation Roadmap](#implementation-roadmap)
8. [Tool Recommendations](#tool-recommendations)

---

## Overview

Observability in a payment application is critical for:
- **Debugging**: Quickly identify and resolve issues
- **Performance**: Monitor response times and bottlenecks
- **Compliance**: Audit trails for PCI DSS requirements
- **Business Intelligence**: Transaction volumes, success rates, revenue
- **Reliability**: Proactive issue detection and alerting

The three pillars of observability:
1. **Metrics** - Quantitative measurements over time
2. **Logs** - Discrete events and errors
3. **Traces** - Request flows across services

---

## Current State

### What's Implemented

✅ **Basic Logging**
- Python `logging` module
- Log levels: DEBUG, INFO, WARNING, ERROR
- Exception logging with tracebacks (`exc_info=True`)
- Module-level loggers (`logger = logging.getLogger(__name__)`)

✅ **Error Handling**
- Structured error responses
- HTTP status codes
- Error messages in responses

### What's Implemented (Recent Updates)

✅ **Correlation IDs**
- Correlation ID middleware implemented
- Automatic generation and propagation
- Included in request/response headers
- Stored in context for request lifecycle
- Added to all log entries

✅ **Metrics Endpoint**
- `/metrics` endpoint implemented
- Idempotency store statistics
- Service health metrics

### What's Missing

❌ **Structured Logging**
- No JSON format logging (still using standard logging)
- No consistent log structure
- ✅ Correlation IDs now included in logs

❌ **Metrics Collection**
- ✅ Basic metrics endpoint exists
- No comprehensive metrics instrumentation
- No performance metrics
- No business metrics

❌ **Distributed Tracing**
- ✅ Correlation IDs implemented
- No OpenTelemetry integration
- No service dependencies tracking

❌ **Log Aggregation**
- No centralized logging
- No log storage/retention
- No log search capabilities

---

## Metrics Strategy

### Metrics Categories

#### 1. Business Metrics

**Transaction Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `transactions_total` | Counter | Total number of transactions attempted | `operation` (purchase, authorize, capture, refund, void), `status` (success, failure, declined) |
| `transactions_success_total` | Counter | Successful transactions | `operation` |
| `transactions_failure_total` | Counter | Failed transactions | `operation`, `error_type` |
| `transactions_declined_total` | Counter | Declined transactions | `operation`, `decline_reason` |
| `transaction_amount_total` | Counter | Total transaction amount processed | `operation`, `currency` |
| `transaction_amount_avg` | Histogram | Average transaction amount | `operation` |

**Subscription Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `subscriptions_total` | Counter | Total subscriptions created | `status` (active, paused, cancelled) |
| `subscriptions_active` | Gauge | Currently active subscriptions | |
| `subscriptions_cancelled_total` | Counter | Total subscriptions cancelled | `reason` |
| `subscription_revenue_total` | Counter | Total subscription revenue | `interval` (daily, weekly, monthly, yearly) |

#### 2. Technical Metrics

**API Endpoint Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `http_requests_total` | Counter | Total HTTP requests | `method`, `endpoint`, `status_code` |
| `http_request_duration_seconds` | Histogram | Request duration in seconds | `method`, `endpoint`, `status_code` |
| `http_request_size_bytes` | Histogram | Request payload size | `method`, `endpoint` |
| `http_response_size_bytes` | Histogram | Response payload size | `method`, `endpoint` |
| `http_errors_total` | Counter | HTTP errors (4xx, 5xx) | `method`, `endpoint`, `status_code` |

**Idempotency Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `idempotency_cache_hits_total` | Counter | Idempotency key cache hits | `endpoint` |
| `idempotency_cache_misses_total` | Counter | Idempotency key cache misses | `endpoint` |
| `idempotency_conflicts_total` | Counter | Idempotency key conflicts (409 errors) | `endpoint` |
| `idempotency_store_size` | Gauge | Current number of idempotency keys stored | |

**Retry Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `retry_attempts_total` | Counter | Total retry attempts | `operation`, `attempt_number` |
| `retry_success_total` | Counter | Successful retries | `operation` |
| `retry_failure_total` | Counter | Failed retries (max retries exceeded) | `operation` |
| `retry_delay_seconds` | Histogram | Retry delay duration | `operation`, `attempt_number` |

**External API Metrics (Authorize.Net)**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `authnet_api_calls_total` | Counter | Total Authorize.Net API calls | `operation`, `status` (success, error) |
| `authnet_api_duration_seconds` | Histogram | Authorize.Net API call duration | `operation` |
| `authnet_api_errors_total` | Counter | Authorize.Net API errors | `operation`, `error_code` |
| `authnet_api_rate_limit_exceeded` | Counter | Rate limit exceeded events | `operation` |

#### 3. System Metrics

**Application Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `app_info` | Gauge | Application version info | `version`, `environment` |
| `app_uptime_seconds` | Gauge | Application uptime | |
| `app_memory_usage_bytes` | Gauge | Memory usage | |
| `app_cpu_usage_percent` | Gauge | CPU usage | |

**Health Metrics**
| Metric Name | Type | Description | Labels/Tags |
|-------------|------|-------------|-------------|
| `health_check_status` | Gauge | Health check status (1=healthy, 0=unhealthy) | `service` |
| `health_check_duration_seconds` | Histogram | Health check duration | `service` |

### Metrics Implementation

#### Example: Prometheus Metrics (Python)

```python
from prometheus_client import Counter, Histogram, Gauge, start_http_server

# Business Metrics
transactions_total = Counter(
    'transactions_total',
    'Total number of transactions',
    ['operation', 'status']
)

transaction_amount_total = Counter(
    'transaction_amount_total',
    'Total transaction amount processed',
    ['operation', 'currency']
)

# Technical Metrics
http_request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint', 'status_code'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code']
)

# Idempotency Metrics
idempotency_cache_hits = Counter(
    'idempotency_cache_hits_total',
    'Idempotency key cache hits',
    ['endpoint']
)

# Retry Metrics
retry_attempts = Counter(
    'retry_attempts_total',
    'Total retry attempts',
    ['operation', 'attempt_number']
)

# External API Metrics
authnet_api_duration = Histogram(
    'authnet_api_duration_seconds',
    'Authorize.Net API call duration',
    ['operation'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0]
)
```

#### Example: Metrics Instrumentation

```python
# In payment_service.py
import time
from prometheus_client import Histogram

authnet_api_duration = Histogram(
    'authnet_api_duration_seconds',
    'Authorize.Net API call duration',
    ['operation']
)

def purchase(self, amount: float, card_number: str, ...):
    start_time = time.time()
    try:
        # ... existing purchase logic ...
        result = self._execute_transaction(...)
        
        # Record metrics
        transactions_total.labels(
            operation='purchase',
            status='success' if result.get('success') else 'failure'
        ).inc()
        
        transaction_amount_total.labels(
            operation='purchase',
            currency='USD'
        ).inc(amount)
        
        return result
    finally:
        duration = time.time() - start_time
        authnet_api_duration.labels(operation='purchase').observe(duration)
```

---

## Logging Strategy

### Log Levels

| Level | Usage | Examples |
|-------|-------|----------|
| **DEBUG** | Detailed diagnostic information | Request/response payloads (sanitized), internal state |
| **INFO** | General informational messages | Successful operations, important state changes |
| **WARNING** | Warning messages | Retry attempts, deprecated features, non-critical errors |
| **ERROR** | Error messages | Failed operations, exceptions |
| **CRITICAL** | Critical errors | System failures, data corruption |

### Structured Logging Format

All logs should be in **JSON format** for easy parsing and aggregation.

#### Log Schema

```json
{
  "timestamp": "2024-01-15T10:30:45.123Z",
  "level": "INFO",
  "service": "payment-api",
  "correlation_id": "api-20240115103045-abc123def456",
  "trace_id": "trace-550e8400-e29b-41d4-a716-446655440000",
  "span_id": "span-123e4567-e89b-12d3-a456-426614174000",
  "logger": "payment_service",
  "message": "Transaction successful",
  "operation": "purchase",
  "transaction_id": "80049759100",
  "reference_id": "550e8400-e29b-41d4-a716-446655440000",
  "metadata": {
    "amount": 100.00,
    "currency": "USD",
    "duration_ms": 234,
    "retry_count": 0
  },
  "environment": "sandbox",
  "version": "1.0.0"
}
```

#### Implementation: Structured Logging

```python
import structlog
import logging

# Configure structlog
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.PrintLoggerFactory(),
    wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
)

# Usage in code
logger = structlog.get_logger()

logger.info(
    "transaction_successful",
    operation="purchase",
    transaction_id="80049759100",
    reference_id="550e8400-e29b-41d4-a716-446655440000",
    amount=100.00,
    duration_ms=234
)
```

### What to Log

#### ✅ **Should Log**

**Request Logging**
- HTTP method, path, query parameters
- Request headers (sanitized, no credentials)
- Request ID / correlation ID
- Client IP address (masked/partial)
- User agent (sanitized)

**Response Logging**
- HTTP status code
- Response size
- Duration
- Success/failure status

**Business Events**
- Transaction creation (success/failure)
- Transaction status changes
- Subscription creation/update/cancellation
- Payment processing events

**Technical Events**
- API calls to external services (Authorize.Net)
- Retry attempts
- Cache hits/misses (idempotency)
- Error occurrences

**Security Events**
- Authentication attempts
- Authorization failures
- Rate limit exceeded
- Suspicious activity patterns

#### ❌ **Should NOT Log**

**PCI DSS Compliance - Never Log**:
- ❌ Full credit card numbers (even masked/logged)
- ❌ CVV/CVV2 codes
- ❌ Card expiration dates (only last 4 digits if needed)
- ❌ Cardholder names (in some contexts)
- ❌ Transaction keys / API credentials
- ❌ Passwords or authentication tokens

**Sensitive Data**:
- ❌ Full customer emails (partial allowed)
- ❌ Full IP addresses (partial allowed)
- ❌ Personal identification numbers (SSN, etc.)
- ❌ Bank account numbers

**Implementation: Log Sanitization**

```python
import re
from typing import Any, Dict

def sanitize_log_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Remove sensitive data from log entries."""
    sanitized = data.copy()
    
    # Mask card numbers (keep last 4 digits only)
    if 'card_number' in sanitized:
        card = str(sanitized['card_number'])
        if len(card) >= 4:
            sanitized['card_number'] = f"****-****-****-{card[-4:]}"
        else:
            sanitized['card_number'] = "****"
    
    # Remove CVV
    sanitized.pop('card_code', None)
    sanitized.pop('cvv', None)
    sanitized.pop('cvv2', None)
    
    # Mask transaction keys
    if 'transaction_key' in sanitized:
        sanitized['transaction_key'] = "****"
    
    # Mask API credentials
    if 'api_login_id' in sanitized:
        sanitized['api_login_id'] = "****"
    
    # Partial email (optional, depending on compliance requirements)
    if 'email' in sanitized:
        email = sanitized['email']
        if '@' in email:
            local, domain = email.split('@', 1)
            sanitized['email'] = f"{local[0]}***@{domain}"
    
    # Partial IP address
    if 'ip_address' in sanitized:
        ip = sanitized['ip_address']
        parts = ip.split('.')
        if len(parts) == 4:
            sanitized['ip_address'] = f"{parts[0]}.{parts[1]}.xxx.xxx"
    
    return sanitized
```

### Log Context Propagation

**Correlation IDs** should be included in all logs for request tracing:

```python
import contextvars

correlation_id_context: contextvars.ContextVar[str] = contextvars.ContextVar('correlation_id')

def get_correlation_id() -> str:
    """Get correlation ID from context."""
    try:
        return correlation_id_context.get()
    except LookupError:
        return "unknown"

# In FastAPI middleware
@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Correlation-ID") or generate_correlation_id()
    correlation_id_context.set(correlation_id)
    
    # Add to response headers
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = correlation_id
    
    return response
```

### Log Retention Policy

| Log Level | Retention Period | Rationale |
|-----------|------------------|-----------|
| DEBUG | 7 days | High volume, temporary diagnostic data |
| INFO | 30 days | General operational logs |
| WARNING | 90 days | Important warnings and non-critical errors |
| ERROR | 1 year | Error tracking and debugging |
| CRITICAL | 7 years | Compliance and audit requirements (PCI DSS) |

---

## Tracing Strategy

### Correlation IDs

**Purpose**: Track a single request across all services and operations.

#### Correlation ID Format

```
{service}-{timestamp}-{random}
```

Examples:
- `api-20240115103045-abc123def456`
- `payment-20240115103045-xyz789ghi012`

#### Generation

```python
import uuid
from datetime import datetime

def generate_correlation_id(service: str = "api") -> str:
    """Generate a unique correlation ID."""
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S")
    random_part = uuid.uuid4().hex[:12]
    return f"{service}-{timestamp}-{random_part}"
```

### Distributed Tracing

**OpenTelemetry** is recommended for distributed tracing.

#### Trace Structure

```
Trace (correlation_id: "api-20240115103045-abc123")
├── Span: HTTP Request /purchase
│   ├── Span: Idempotency Check
│   ├── Span: PaymentService.purchase()
│   │   ├── Span: Authorize.Net API Call
│   │   └── Span: Response Parsing
│   └── Span: Idempotency Cache Store
```

#### Implementation: OpenTelemetry

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# Initialize tracing
trace.set_tracer_provider(TracerProvider())
tracer = trace.get_tracer(__name__)

# Export spans
span_processor = BatchSpanProcessor(
    OTLPSpanExporter(endpoint="http://jaeger:4317")
)
trace.get_tracer_provider().add_span_processor(span_processor)

# Usage in code
def purchase(self, amount: float, card_number: str, ...):
    with tracer.start_as_current_span("PaymentService.purchase") as span:
        span.set_attribute("operation", "purchase")
        span.set_attribute("amount", amount)
        
        # Call Authorize.Net
        with tracer.start_as_current_span("Authorize.Net API Call") as api_span:
            api_span.set_attribute("api.operation", "createTransaction")
            result = self._execute_transaction(...)
            api_span.set_attribute("api.success", result.get("success"))
        
        span.set_attribute("transaction_id", result.get("transaction_id"))
        return result
```

### Trace Context Propagation

**Headers**:
- `X-Correlation-ID` - Application-level correlation ID
- `X-Trace-ID` - OpenTelemetry trace ID
- `X-Span-ID` - OpenTelemetry span ID
- `traceparent` - W3C Trace Context standard

**FastAPI Middleware**:

```python
from fastapi import Request
from opentelemetry import trace
from opentelemetry.propagate import extract, inject

@app.middleware("http")
async def tracing_middleware(request: Request, call_next):
    # Extract trace context from headers
    ctx = extract(request.headers)
    trace.set_trace_context(ctx)
    
    # Generate correlation ID
    correlation_id = request.headers.get("X-Correlation-ID") or generate_correlation_id()
    
    # Start trace span
    tracer = trace.get_tracer(__name__)
    with tracer.start_as_current_span(
        f"{request.method} {request.url.path}",
        context=ctx
    ) as span:
        span.set_attribute("http.method", request.method)
        span.set_attribute("http.path", str(request.url.path))
        span.set_attribute("correlation_id", correlation_id)
        
        # Process request
        response = await call_next(request)
        
        # Add trace headers to response
        span.set_attribute("http.status_code", response.status_code)
        inject(response.headers)
        response.headers["X-Correlation-ID"] = correlation_id
        
        return response
```

---

## Monitoring and Alerting

### Key Metrics to Monitor

#### Critical Alerts (P0 - Immediate Action)

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| API Down | `health_check_status == 0` for > 1 minute | Critical | Page on-call engineer |
| Transaction Failure Rate | `transactions_failure_total / transactions_total > 0.10` (10%) | Critical | Investigate payment processing |
| External API Down | `authnet_api_errors_total` rate > 50/min | Critical | Check Authorize.Net status page |
| High Error Rate | `http_errors_total` rate > 100/min | Critical | Check application logs |

#### Warning Alerts (P1 - Action Required)

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| High Latency | `http_request_duration_seconds p95 > 2.0s` | Warning | Investigate performance |
| Idempotency Conflicts | `idempotency_conflicts_total` rate > 10/hour | Warning | Check for duplicate requests |
| Retry Rate High | `retry_attempts_total` rate > 50/hour | Warning | Investigate network issues |
| Low Transaction Volume | `transactions_total` rate < 50% of baseline | Warning | Check for business issues |

#### Informational Alerts (P2 - Monitor)

| Alert | Condition | Severity | Action |
|-------|-----------|----------|--------|
| Subscription Cancellation Spike | `subscriptions_cancelled_total` rate > 2x baseline | Info | Review cancellation reasons |
| Memory Usage High | `app_memory_usage_bytes > 80%` of limit | Info | Monitor for memory leaks |

### Alert Channels

- **P0 (Critical)**: PagerDuty, SMS, Phone call
- **P1 (Warning)**: Slack, Email
- **P2 (Info)**: Slack channel, Dashboard

### Dashboard Recommendations

#### Operational Dashboard
- Request rate (requests/second)
- Error rate (errors/second)
- Latency (p50, p95, p99)
- Health check status
- Active subscriptions count

#### Business Dashboard
- Transaction volume (daily/weekly/monthly)
- Transaction success rate
- Revenue metrics
- Subscription metrics (active, cancelled, created)

#### Technical Dashboard
- External API latency (Authorize.Net)
- Retry attempts and success rate
- Idempotency cache hit rate
- System resources (CPU, memory)

---

## Implementation Roadmap

### Phase 1: Basic Observability (Current + 1-2 weeks)

**Priority**: High

- [ ] Implement structured logging (JSON format)
- [ ] Add correlation ID middleware
- [ ] Implement log sanitization (PCI compliance)
- [ ] Set up basic metrics (Prometheus)
- [ ] Create operational dashboard

**Dependencies**:
- `structlog` for structured logging
- `prometheus-client` for metrics

### Phase 2: Enhanced Observability (2-4 weeks)

**Priority**: Medium

- [ ] Implement OpenTelemetry distributed tracing
- [ ] Add comprehensive metrics instrumentation
- [ ] Set up log aggregation (ELK stack or CloudWatch)
- [ ] Implement alerting rules
- [ ] Create business and technical dashboards

**Dependencies**:
- OpenTelemetry SDK
- Log aggregation service (ELK, CloudWatch, etc.)
- Monitoring service (Prometheus + Grafana, Datadog, etc.)

### Phase 3: Advanced Observability (4-8 weeks)

**Priority**: Low

- [ ] Implement APM (Application Performance Monitoring)
- [ ] Add synthetic monitoring (uptime checks)
- [ ] Implement log-based alerting
- [ ] Add trace-based debugging tools
- [ ] Implement SLO/SLA tracking

**Dependencies**:
- APM tool (New Relic, Datadog APM, etc.)
- Synthetic monitoring service

---

## Tool Recommendations

### Logging

| Tool | Type | Use Case | Cost |
|------|------|----------|------|
| **ELK Stack** (Elasticsearch, Logstash, Kibana) | Self-hosted | On-premise log aggregation | Free (hosting costs) |
| **AWS CloudWatch Logs** | Cloud | AWS-hosted applications | Pay-per-use |
| **Datadog Logs** | SaaS | Comprehensive observability | Paid |
| **Splunk** | Enterprise | Large-scale log analysis | Enterprise pricing |

**Recommendation**: Start with **ELK Stack** for development, **AWS CloudWatch** for AWS deployments.

### Metrics

| Tool | Type | Use Case | Cost |
|------|------|----------|------|
| **Prometheus + Grafana** | Self-hosted | Standard metrics solution | Free (hosting costs) |
| **Datadog** | SaaS | Comprehensive metrics and APM | Paid |
| **New Relic** | SaaS | Application performance monitoring | Paid |
| **AWS CloudWatch Metrics** | Cloud | AWS-native metrics | Pay-per-use |

**Recommendation**: **Prometheus + Grafana** for cost-effective monitoring, **Datadog** for comprehensive SaaS solution.

### Tracing

| Tool | Type | Use Case | Cost |
|------|------|----------|------|
| **Jaeger** | Self-hosted | Open-source distributed tracing | Free (hosting costs) |
| **Zipkin** | Self-hosted | Simple distributed tracing | Free (hosting costs) |
| **Datadog APM** | SaaS | Comprehensive APM with tracing | Paid |
| **AWS X-Ray** | Cloud | AWS-native distributed tracing | Pay-per-use |

**Recommendation**: **Jaeger** for development, **AWS X-Ray** for AWS deployments, **Datadog APM** for comprehensive solution.

### Alerting

| Tool | Type | Use Case | Cost |
|------|------|----------|------|
| **Prometheus Alertmanager** | Self-hosted | Prometheus-native alerting | Free |
| **PagerDuty** | SaaS | Incident management and alerting | Paid |
| **Opsgenie** | SaaS | Alerting and on-call management | Paid |
| **Slack** | SaaS | Team notifications | Free/Paid |

**Recommendation**: **Prometheus Alertmanager** for basic alerts, **PagerDuty** for critical production alerts.

---

## Example: Complete Observability Setup

### FastAPI Middleware Example

```python
import time
import structlog
from fastapi import Request, Response
from prometheus_client import Counter, Histogram
from opentelemetry import trace

# Metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status_code']
)

http_request_duration = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration',
    ['method', 'endpoint', 'status_code']
)

# Structured logger
logger = structlog.get_logger()

# Tracer
tracer = trace.get_tracer(__name__)

@app.middleware("http")
async def observability_middleware(request: Request, call_next):
    # Generate correlation ID
    correlation_id = request.headers.get("X-Correlation-ID") or generate_correlation_id()
    
    # Start trace
    with tracer.start_as_current_span(
        f"{request.method} {request.url.path}"
    ) as span:
        span.set_attribute("http.method", request.method)
        span.set_attribute("http.path", str(request.url.path))
        span.set_attribute("correlation_id", correlation_id)
        
        # Log request
        logger.info(
            "http_request_start",
            method=request.method,
            path=str(request.url.path),
            correlation_id=correlation_id,
            client_ip=request.client.host if request.client else None
        )
        
        # Process request
        start_time = time.time()
        try:
            response = await call_next(request)
            
            # Record metrics
            duration = time.time() - start_time
            http_requests_total.labels(
                method=request.method,
                endpoint=request.url.path,
                status_code=response.status_code
            ).inc()
            
            http_request_duration.labels(
                method=request.method,
                endpoint=request.url.path,
                status_code=response.status_code
            ).observe(duration)
            
            # Add headers
            response.headers["X-Correlation-ID"] = correlation_id
            
            # Log response
            logger.info(
                "http_request_complete",
                method=request.method,
                path=str(request.url.path),
                status_code=response.status_code,
                duration_ms=duration * 1000,
                correlation_id=correlation_id
            )
            
            span.set_attribute("http.status_code", response.status_code)
            span.set_attribute("http.duration_ms", duration * 1000)
            
            return response
            
        except Exception as e:
            duration = time.time() - start_time
            status_code = 500
            
            # Record error metrics
            http_requests_total.labels(
                method=request.method,
                endpoint=request.url.path,
                status_code=status_code
            ).inc()
            
            # Log error
            logger.error(
                "http_request_error",
                method=request.method,
                path=str(request.url.path),
                error=str(e),
                error_type=type(e).__name__,
                duration_ms=duration * 1000,
                correlation_id=correlation_id,
                exc_info=True
            )
            
            span.record_exception(e)
            span.set_attribute("http.status_code", status_code)
            raise
```

---

## Summary

This observability strategy provides:

✅ **Comprehensive Metrics** - Business, technical, and system metrics
✅ **Structured Logging** - JSON format with correlation IDs
✅ **Distributed Tracing** - End-to-end request tracking
✅ **PCI Compliance** - Sensitive data sanitization
✅ **Alerting Strategy** - Critical, warning, and informational alerts
✅ **Tool Recommendations** - Practical tooling choices

**Next Steps**:
1. Implement Phase 1 (structured logging + correlation IDs)
2. Set up Prometheus + Grafana for metrics
3. Configure log aggregation (ELK or CloudWatch)
4. Create dashboards and alerts
5. Iterate based on operational needs

