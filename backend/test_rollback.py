import sys
import os
from unittest.mock import MagicMock
sys.modules['httpx'] = MagicMock()

sys.path.append(os.path.dirname(__file__))

from core.self_healing import SelfHealingMonitor, THRESHOLD_DROP

def run_test():
    print("Testing SelfHealingMonitor...")
    monitor = SelfHealingMonitor(backend_url="http://mocked")
    
    # We will mock the backend httpx calls for testing
    import httpx
    
    class MockResponse:
        def json(self):
            return {"current_allocations": [0.08]} # A 20% drop from 0.10, > 5%
            
    # Mock httpx.get and post
    def mock_get(*args, **kwargs):
        return MockResponse()
        
    def mock_post(*args, **kwargs):
        print(f"Mock POST called: {args[0]}")
        
    httpx.get = mock_get
    httpx.post = mock_post
    
    monitor.set_baseline("exp_123", 0.10)
    print(f"Baseline set to 0.10. Is rolled back? {monitor.is_rolled_back('exp_123')}")
    
    print("\nSimulating check...")
    # Manually trigger check which would normally loop
    monitor._check("exp_123", 0.10)
    
    print(f"\nAfter check. Is rolled back? {monitor.is_rolled_back('exp_123')}")
    if monitor.is_rolled_back("exp_123"):
        print("✅ TEST PASSED: Rollback triggered successfully.")
    else:
        print("❌ TEST FAILED: Rollback was not triggered.")

if __name__ == "__main__":
    run_test()
