## Setup Instructions

### 1. **Generate Yahoo App Passwords**

Since Yahoo doesn't allow regular passwords for third-party apps, you need to create app passwords:

1. Go to [Yahoo Account Security](https://login.yahoo.com/account/security)
2. Under **Security**, find **Generate app password**
3. Select **Mail** and **Windows (or your device type)**
4. Copy the generated password (it will be in format: `xxxx xxxx xxxx xxxx`)

**Repeat this for each Yahoo account you want to use.**

### 2. **Configure the Script**

Edit the `main()` function with your actual credentials:

```python
PRIMARY_EMAIL = "your_primary_email@yahoo.com"
PRIMARY_PASSWORD = "your_16_char_app_password"

SECONDARY_ACCOUNTS = [
    ("secondary1@yahoo.com", "secondary1_app_password"),
    ("secondary2@yahoo.com", "secondary2_app_password"),
]

Features:

✅ Multiple Account Support - Forward from multiple Yahoo accounts to one primary
✅ Automatic Forwarding - Forwards entire emails including attachments
✅ Auto-Trash - Moves processed emails to trash
✅ Logging - Detailed logging to file and console
✅ Error Handling - Robust error handling and retry logic
✅ Duplicate Prevention - Prevents processing the same email twice
✅ Date Filtering - Optional filtering by date
✅ Rate Limiting - Respects server rate limits with delays

3. Run the Script

python email_forwarder.py


---

## Option 3: **Create a Complete README.md Template**

Here's a full template you can use:

```markdown
# Yahoo Email Forwarder

A Python program that connects to multiple Yahoo email accounts and automatically forwards new emails to your primary account, then moves them to trash.

## Prerequisites

Install the required library:

```bash
pip install imapclient

With Date Filter
Modify the script to process emails from a specific date:

SINCE_DATE = "01-Jan-2024"

Logging
Logs are saved to email_forwarder.log and also displayed in the console.

Security Notes
⚠️ Never commit passwords to version control

- Use environment variables or a .env file (with .gitignore)
- Store app passwords securely

Example using environment variables:

import os
from dotenv import load_dotenv

load_dotenv()

PRIMARY_EMAIL = os.getenv('PRIMARY_EMAIL')
PRIMARY_PASSWORD = os.getenv('PRIMARY_PASSWORD')
