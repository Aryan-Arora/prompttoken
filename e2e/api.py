"""The real API for the browser tests. Only the calls to the payment provider are answered here, so no
test can reach Dodo or move money. Everything else, sign-in checks included, runs as it does live."""
import json
import sys
from urllib.parse import quote, urlencode

import uvicorn

from app import billing
from app.main import app

PAY = "https://pay.toksnip.test"  # a name that does not exist; the tests answer for it in the browser


def provider(url, *, data=None, headers=None, method="POST"):
    assert url.startswith("https://test.dodopayments.com/"), f"unexpected payment call: {url}"
    body = json.loads(data) if data else {}
    if url.endswith("/checkouts"):
        return {"checkout_url": f"{PAY}/checkout?{urlencode({'request': json.dumps(body)})}"}
    if "/customer-portal/session" in url:
        return {"link": f"{PAY}/portal?from={quote(url)}"}
    raise AssertionError(f"unexpected payment call: {method} {url}")


billing._request = provider

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]), log_level="warning")
