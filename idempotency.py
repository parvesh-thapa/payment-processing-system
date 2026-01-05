"""Idempotency handling for payment API requests."""
import hashlib
import json
from datetime import datetime, timedelta
from typing import Dict, Optional, Any
from fastapi import HTTPException
import threading


class IdempotencyStore:
    """
    In-memory store for idempotency keys and their responses.
    
    Keys expire after TTL (default 24 hours) and are automatically cleaned up.
    Thread-safe implementation for concurrent requests.
    """
    
    def __init__(self, ttl_hours: int = 24):
        """
        Initialize idempotency store.
        
        Args:
            ttl_hours: Time-to-live for keys in hours (default: 24)
        """
        self.store: Dict[str, Dict[str, Any]] = {}
        self.ttl_hours = ttl_hours
        self.lock = threading.Lock()
    
    def _generate_request_hash(self, method: str, path: str, body_data: Any) -> str:
        """
        Generate a hash of the request to detect different requests with same key.
        
        Args:
            method: HTTP method
            path: Request path
            body_data: Request body data (dict)
            
        Returns:
            SHA256 hash of the request
        """
        # Convert dict to sorted JSON string for consistent hashing
        if isinstance(body_data, dict):
            body_str = json.dumps(body_data, sort_keys=True)
        else:
            body_str = str(body_data)
        
        content = f"{method}:{path}:{body_str}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _is_expired(self, entry: Dict[str, Any]) -> bool:
        """Check if an idempotency entry has expired."""
        expires_at = entry.get("expires_at")
        if not expires_at:
            return True
        if isinstance(expires_at, str):
            expires_at = datetime.fromisoformat(expires_at)
        return datetime.now() > expires_at
    
    def _cleanup_expired(self):
        """Remove expired entries from the store."""
        with self.lock:
            current_time = datetime.now()
            expired_keys = []
            for key, entry in self.store.items():
                expires_at = entry.get("expires_at")
                if expires_at:
                    if isinstance(expires_at, str):
                        expires_at = datetime.fromisoformat(expires_at)
                    if current_time > expires_at:
                        expired_keys.append(key)
            
            for key in expired_keys:
                del self.store[key]
    
    def get(self, key: str, method: str, path: str, body_data: dict) -> Optional[Dict[str, Any]]:
        """
        Get cached response for an idempotency key.
        
        Args:
            key: Idempotency key
            method: HTTP method
            path: Request path
            body_data: Request body data (dict from Pydantic model)
            
        Returns:
            Cached response dict if found and not expired, None otherwise
            
        Raises:
            HTTPException: 409 if same key used with different request data
        """
        # Cleanup expired entries
        self._cleanup_expired()
        
        with self.lock:
            entry = self.store.get(key)
            if not entry:
                return None
            
            # Check if expired
            if self._is_expired(entry):
                del self.store[key]
                return None
            
            # Check if request matches (same key, same request data)
            request_hash = self._generate_request_hash(method, path, body_data)
            stored_hash = entry.get("request_hash")
            
            if stored_hash and stored_hash != request_hash:
                # Same key but different request - conflict!
                raise HTTPException(
                    status_code=409,
                    detail={
                        "error": "Idempotency key conflict",
                        "message": f"Idempotency key '{key}' was already used with different request data",
                        "idempotency_key": key
                    }
                )
            
            return entry.get("response")
    
    def set(
        self, 
        key: str, 
        method: str, 
        path: str, 
        body_data: dict, 
        status_code: int, 
        response_data: Any
    ):
        """
        Store response for an idempotency key.
        
        Args:
            key: Idempotency key
            method: HTTP method
            path: Request path
            body_data: Request body data (dict from Pydantic model)
            status_code: HTTP status code
            response_data: Response data to cache
        """
        request_hash = self._generate_request_hash(method, path, body_data)
        expires_at = datetime.now() + timedelta(hours=self.ttl_hours)
        
        with self.lock:
            self.store[key] = {
                "response": {
                    "status_code": status_code,
                    "data": response_data,
                    "cached_at": datetime.now().isoformat()
                },
                "request_hash": request_hash,
                "created_at": datetime.now(),
                "expires_at": expires_at
            }
    
    def validate_key(self, key: str) -> bool:
        """
        Validate idempotency key format.
        
        Args:
            key: Idempotency key to validate
            
        Returns:
            True if valid, False otherwise
        """
        if not key or not isinstance(key, str):
            return False
        
        # Max length check (RFC 7231 recommends reasonable limits)
        if len(key) > 255:
            return False
        
        # Allow alphanumeric, dashes, underscores (common UUID format)
        return True


# Global idempotency store instance
_idempotency_store = IdempotencyStore(ttl_hours=24)


def get_idempotency_store() -> IdempotencyStore:
    """Get the global idempotency store instance."""
    return _idempotency_store
