# Docker Setup Guide

This guide explains how to run the Authorize.Net Payment Integration Application using Docker Compose.

## Prerequisites

- Docker Desktop installed and running
- Docker Compose v3.8+ (included with Docker Desktop)

## Quick Start

### 1. Set Environment Variables (Optional)

Create a `.env` file in the project root to customize configuration:

```bash
# Authorize.Net API Credentials
AUTHNET_API_LOGIN_ID=your_api_login_id
AUTHNET_TRANSACTION_KEY=your_transaction_key
AUTHNET_SANDBOX=True

# Ports (optional, defaults shown)
API_PORT=8000
STREAMLIT_PORT=8501
```

**Note**: If you don't create a `.env` file, the application will use the hardcoded development credentials from `config.py`.

### 2. Build and Start Services

```bash
# Build and start all services
docker-compose up --build

# Or run in detached mode (background)
docker-compose up -d --build
```

### 3. Access the Application

- **Streamlit Frontend**: http://localhost:8501
- **FastAPI Backend**: http://localhost:8000
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

### 4. Stop Services

```bash
# Stop services (keeps containers)
docker-compose stop

# Stop and remove containers
docker-compose down

# Stop and remove containers + volumes
docker-compose down -v
```

## Services

### FastAPI Backend (`api`)

- **Container Name**: `payment-api`
- **Port**: 8000
- **Health Check**: Available at `/health`
- **Auto-reload**: Enabled (code changes trigger reload)

### Streamlit Frontend (`streamlit`)

- **Container Name**: `payment-streamlit`
- **Port**: 8501
- **Health Check**: Streamlit health endpoint
- **Depends On**: FastAPI service (waits for API to be healthy)
- **Auto-reload**: Enabled (code changes trigger reload)

## Docker Compose Commands

### View Logs

```bash
# All services
docker-compose logs -f

# Specific service
docker-compose logs -f api
docker-compose logs -f streamlit

# Last 100 lines
docker-compose logs --tail=100
```

### Restart Services

```bash
# Restart all services
docker-compose restart

# Restart specific service
docker-compose restart api
docker-compose restart streamlit
```

### Rebuild After Code Changes

```bash
# Rebuild and restart
docker-compose up --build

# Rebuild specific service
docker-compose up --build api
```

### Execute Commands in Containers

```bash
# Run command in API container
docker-compose exec api python -c "print('Hello from API')"

# Run command in Streamlit container
docker-compose exec streamlit streamlit --version

# Open shell in container
docker-compose exec api bash
docker-compose exec streamlit bash
```

### View Service Status

```bash
# List running services
docker-compose ps

# View service details
docker-compose ps api
```

## Networking

Services communicate via the `payment-network` bridge network:

- **Internal Communication**: Services use service names as hostnames
  - Streamlit → API: `http://api:8000`
  - External access: `http://localhost:8000`

- **External Access**: Ports are exposed to the host
  - FastAPI: `localhost:8000`
  - Streamlit: `localhost:8501`

## Volumes

Code is mounted as volumes for hot-reload during development:

- Local code changes are immediately reflected in containers
- No need to rebuild after code changes (except for new dependencies)

## Health Checks

Both services have health checks configured:

- **FastAPI**: Checks `/health` endpoint every 30 seconds
- **Streamlit**: Checks Streamlit health endpoint every 30 seconds
- **Dependencies**: Streamlit waits for API to be healthy before starting

## Troubleshooting

### Port Already in Use

If ports 8000 or 8501 are already in use:

```bash
# Option 1: Change ports in docker-compose.yml
ports:
  - "8001:8000"  # Use port 8001 on host
  - "8502:8501"  # Use port 8502 on host

# Option 2: Stop conflicting services
# Windows: netstat -ano | findstr :8000
# Linux/Mac: lsof -i :8000
```

### Services Not Starting

1. Check logs:
   ```bash
   docker-compose logs api
   docker-compose logs streamlit
   ```

2. Verify environment variables:
   ```bash
   docker-compose config
   ```

3. Check health status:
   ```bash
   docker-compose ps
   ```

### Container Build Failures

1. Clean build (removes cache):
   ```bash
   docker-compose build --no-cache
   ```

2. Check Dockerfile syntax:
   ```bash
   docker build -t test-image .
   ```

### API Connection Issues

If Streamlit can't connect to the API:

1. Verify API is healthy:
   ```bash
   curl http://localhost:8000/health
   ```

2. Check network:
   ```bash
   docker-compose exec streamlit ping api
   ```

3. Verify environment variable:
   ```bash
   docker-compose exec streamlit env | grep API_BASE_URL
   ```

### Permission Issues

If you encounter permission errors:

```bash
# Fix file permissions (Linux/Mac)
sudo chown -R $USER:$USER .

# Or run with current user
docker-compose exec api whoami
```

## Production Considerations

⚠️ **This Docker setup is for development/testing only!**

For production:

1. **Remove volume mounts** (no code hot-reload)
2. **Use production-ready base images** (multi-stage builds)
3. **Set up proper secrets management** (Docker secrets, Vault, etc.)
4. **Configure HTTPS** (reverse proxy with nginx/traefik)
5. **Add health checks and monitoring**
6. **Set resource limits** (CPU, memory)
7. **Use orchestration** (Kubernetes, Docker Swarm)
8. **Implement logging aggregation**
9. **Set up backups** (if using volumes for data)
10. **Configure firewall rules**

Example production docker-compose snippet:

```yaml
services:
  api:
    # Remove volumes (use baked-in image)
    # volumes:
    #   - .:/app
    deploy:
      resources:
        limits:
          cpus: '1'
          memory: 512M
        reservations:
          cpus: '0.5'
          memory: 256M
    restart: always
```

## Environment Variables Reference

| Variable | Description | Default |
|----------|-------------|---------|
| `AUTHNET_API_LOGIN_ID` | Authorize.Net API Login ID | `3VvW6r8V` (dev) |
| `AUTHNET_TRANSACTION_KEY` | Authorize.Net Transaction Key | `54Km4YG63h6k3fKN` (dev) |
| `AUTHNET_SANDBOX` | Use sandbox environment | `True` |
| `API_HOST` | FastAPI host | `0.0.0.0` |
| `API_PORT` | FastAPI port | `8000` |
| `STREAMLIT_PORT` | Streamlit port | `8501` |
| `API_BASE_URL` | API base URL (for Streamlit) | `http://api:8000` (Docker) / `http://localhost:8000` (local) |

## Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [FastAPI Docker Guide](https://fastapi.tiangolo.com/deployment/docker/)
- [Streamlit Docker Guide](https://docs.streamlit.io/knowledge-base/tutorials/deploy/docker)

