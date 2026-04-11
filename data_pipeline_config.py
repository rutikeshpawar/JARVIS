# NIFTY Data Pipeline Configuration

# API Configuration
upstox_api_key = "b5242b56-dce3-4e17-96d7-7377c0f99105"
upstox_access_token = "eyJ0eXAiOiJKV1QiLCJrZXlfaWQiOiJza192MS4wIiwiYWxnIjoiSFMyNTYifQ.eyJzdWIiOiI1Q0NCUFoiLCJqdGkiOiI2OWJhOTEzODYzNmQ0YzFiYjVlNjk1Y2MiLCJpc011bHRpQ2xpZW50IjpmYWxzZSwiaXNQbHVzUGxhbiI6dHJ1ZSwiaWF0IjoxNzczODM0NTUyLCJpc3MiOiJ1ZGFwaS1nYXRld2F5LXNlcnZpY2UiLCJleHAiOjE3NzM4NzEyMDB9.y8ZbmRYQS9g3lWMAneT5BPj_lxf4Pj8BxUFhYT6-gyY"
upstox_api_secret = "m7ywfebzyi"

angelone_api_key = "VZtMIlNW"
angelone_client_id = "R1056082"
angelone_password = "9834"
angelone_totp_secret = "TBXMJIVJB7SUPNXW7KKRSB5LUM"

# Download Configuration
start_date = "2024-01-01"
end_date = "2024-12-31"
strike_range = 5
option_chain_interval = 5

# Storage Configuration
base_path = "data"
use_parquet = True

# Performance Configuration
max_concurrent_requests = 5
retry_attempts = 3
rate_limit_delay = 0.1
