"""
Sample Python File for Testing Code Inspector
==============================================
This file contains various functions and classes for testing
the code analysis capabilities of the Code Inspector agent.
"""

from typing import Optional, List, Dict, Any
from dataclasses import dataclass


# =============================================================================
# Authentication Functions
# =============================================================================

def authenticate_user(username: str, password: str) -> Optional[Dict[str, Any]]:
    """
    Validate user credentials and return user information if valid.
    
    This function checks the provided username and password against
    the user database and returns the user's profile if authentication
    is successful.
    
    Args:
        username: The user's login name or email address
        password: The user's password (plaintext, will be hashed internally)
    
    Returns:
        A dictionary containing user information if valid, None otherwise.
        Example: {"id": 1, "username": "admin", "role": "admin", "email": "admin@example.com"}
    
    Example:
        >>> user = authenticate_user("admin", "secret123")
        >>> if user:
        ...     print(f"Welcome, {user['username']}!")
    """
    # Simulated authentication logic
    if username == "admin" and password == "secret123":
        return {
            "id": 1,
            "username": username,
            "role": "admin",
            "email": "admin@example.com"
        }
    elif username == "user" and password == "password":
        return {
            "id": 2,
            "username": username,
            "role": "user",
            "email": "user@example.com"
        }
    return None


def validate_session_token(token: str) -> bool:
    """
    Check if a session token is valid and not expired.
    
    Args:
        token: The session token string to validate
    
    Returns:
        True if the token is valid, False otherwise
    """
    if not token:
        return False
    return len(token) >= 20 and token.startswith("session_")


def revoke_user_access(user_id: int) -> bool:
    """
    Revoke all access tokens for a specific user.
    
    Args:
        user_id: The ID of the user whose access should be revoked
    
    Returns:
        True if revocation was successful
    """
    # Simulated revocation
    return user_id > 0


# =============================================================================
# Statistics and Calculation Functions
# =============================================================================

def calculate_statistics(numbers: List[float]) -> Dict[str, float]:
    """
    Calculate comprehensive statistics for a list of numbers.
    
    This function computes various statistical measures including
    mean, median, standard deviation, and more.
    
    Args:
        numbers: A list of numeric values to analyze
    
    Returns:
        A dictionary containing calculated statistics:
        - count: Number of values
        - sum: Total sum
        - mean: Average value
        - min: Minimum value
        - max: Maximum value
        - range: Difference between max and min
    
    Example:
        >>> stats = calculate_statistics([1, 2, 3, 4, 5])
        >>> print(f"Mean: {stats['mean']}")
        Mean: 3.0
    """
    if not numbers:
        return {}
    
    n = len(numbers)
    total = sum(numbers)
    mean = total / n
    
    return {
        "count": n,
        "sum": total,
        "mean": mean,
        "min": min(numbers),
        "max": max(numbers),
        "range": max(numbers) - min(numbers)
    }


def compute_percentage(value: float, total: float) -> float:
    """
    Calculate what percentage 'value' is of 'total'.
    
    Args:
        value: The part value
        total: The whole value
    
    Returns:
        The percentage as a float (0-100)
    """
    if total == 0:
        return 0.0
    return (value / total) * 100


def aggregate_by_category(items: List[Dict], category_key: str, value_key: str) -> Dict[str, float]:
    """
    Aggregate numeric values grouped by a category.
    
    Args:
        items: List of dictionaries containing the data
        category_key: The key to group by
        value_key: The key containing numeric values to sum
    
    Returns:
        Dictionary mapping categories to their summed values
    
    Example:
        >>> data = [{"category": "A", "amount": 100}, {"category": "A", "amount": 50}]
        >>> aggregate_by_category(data, "category", "amount")
        {"A": 150}
    """
    result: Dict[str, float] = {}
    for item in items:
        category = str(item.get(category_key, "unknown"))
        value = float(item.get(value_key, 0))
        result[category] = result.get(category, 0) + value
    return result


# =============================================================================
# Formatting Functions
# =============================================================================

def format_currency(amount: float, currency_code: str = "USD") -> str:
    """
    Format a number as a currency string.
    
    Args:
        amount: The numeric amount to format
        currency_code: ISO currency code (USD, EUR, GBP, JPY)
    
    Returns:
        Formatted currency string
    """
    symbols = {
        "USD": "$",
        "EUR": "€",
        "GBP": "£",
        "JPY": "¥"
    }
    symbol = symbols.get(currency_code, currency_code + " ")
    return f"{symbol}{amount:,.2f}"


def format_phone_number(phone: str, country_code: str = "US") -> str:
    """
    Format a phone number according to country conventions.
    
    Args:
        phone: Raw phone number digits
        country_code: Country code for formatting rules
    
    Returns:
        Formatted phone number string
    """
    digits = ''.join(filter(str.isdigit, phone))
    if country_code == "US" and len(digits) == 10:
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    return phone


# =============================================================================
# Data Processing Class
# =============================================================================

@dataclass
class DataProcessor:
    """
    A class for processing and transforming data collections.
    
    This processor can load, filter, transform, and export data
    in various formats.
    
    Attributes:
        name: Name identifier for this processor
        data: The loaded data collection
    """
    
    name: str
    data: List[Dict] = None
    
    def __post_init__(self):
        """Initialize empty data list if not provided."""
        if self.data is None:
            self.data = []
    
    def load_records(self, records: List[Dict]) -> int:
        """
        Load records into the processor.
        
        Args:
            records: List of dictionaries to load
        
        Returns:
            Number of records loaded
        """
        self.data = list(records)
        return len(self.data)
    
    def filter_records(self, key: str, value: Any) -> List[Dict]:
        """
        Filter records by a specific key-value pair.
        
        Args:
            key: The field name to filter on
            value: The value to match
        
        Returns:
            List of matching records
        """
        return [record for record in self.data if record.get(key) == value]
    
    def transform_records(self, transformer_func) -> List[Any]:
        """
        Apply a transformation function to all records.
        
        Args:
            transformer_func: Function to apply to each record
        
        Returns:
            List of transformed records
        """
        return [transformer_func(record) for record in self.data]
    
    def get_record_count(self) -> int:
        """Return the total number of records."""
        return len(self.data)
    
    def clear_records(self) -> None:
        """Remove all records from the processor."""
        self.data = []


# =============================================================================
# Async Functions
# =============================================================================

async def fetch_api_data(endpoint: str, timeout: int = 30) -> Dict[str, Any]:
    """
    Fetch data from an external API endpoint.
    
    Args:
        endpoint: The API URL to fetch from
        timeout: Request timeout in seconds
    
    Returns:
        Dictionary containing the API response data
    """
    import asyncio
    await asyncio.sleep(0.1)  # Simulated network delay
    return {
        "endpoint": endpoint,
        "status": "success",
        "data": {"message": "Simulated API response"}
    }


async def process_batch_async(items: List[Any], batch_size: int = 10) -> List[Any]:
    """
    Process items in batches asynchronously.
    
    Args:
        items: List of items to process
        batch_size: Number of items per batch
    
    Returns:
        List of processed results
    """
    import asyncio
    results = []
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        await asyncio.sleep(0.01)  # Simulated processing
        results.extend([{"processed": True, "item": item} for item in batch])
    return results


# =============================================================================
# Main Entry Point (for testing)
# =============================================================================

if __name__ == "__main__":
    print("Testing Code Inspector Sample File")
    print("=" * 40)
    
    # Test authentication
    print("\n1. Testing authenticate_user:")
    user = authenticate_user("admin", "secret123")
    print(f"   Result: {user}")
    
    # Test statistics
    print("\n2. Testing calculate_statistics:")
    stats = calculate_statistics([10, 20, 30, 40, 50])
    print(f"   Result: {stats}")
    
    # Test formatting
    print("\n3. Testing format_currency:")
    formatted = format_currency(1234.56, "USD")
    print(f"   Result: {formatted}")
    
    # Test DataProcessor
    print("\n4. Testing DataProcessor:")
    processor = DataProcessor(name="test")
    count = processor.load_records([{"id": 1}, {"id": 2}])
    print(f"   Loaded {count} records")
    
    print("\n" + "=" * 40)
    print("All tests completed!")
