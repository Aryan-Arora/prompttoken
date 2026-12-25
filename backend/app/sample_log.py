"""A made-up server log for the first run, so a new user sees a result without hunting for a file.

The log is generated, not measured from a real service, and always shown as a sample. The answer to
SAMPLE_REQUEST takes two lines far apart: the config change that shrank the connection pool, and the
errors it caused later.
"""

SAMPLE_NAME = "toksnip-sample.log"
SAMPLE_REQUEST = f"Use Toksnip's read_file_compressed on {SAMPLE_NAME} and tell me why the payments failed."

_ROUTES = ("GET /v1/orders", "GET /v1/products", "GET /v1/cart", "POST /v1/sessions")


def sample_log() -> str:
    lines = []

    def add(second, level, message):
        lines.append(f"2026-12-14 10:{second // 60:02d}:{second % 60:02d} {level:<5} {message}")

    for i in range(600):
        second = i * 2
        add(second, "INFO", f"api-{i % 3 + 1} {_ROUTES[i % 4]} 200 in {38 + i * 7 % 23}ms user=u{1200 + i * 13 % 97}")
        if i % 6 == 0:
            add(second, "DEBUG", f"api-{i % 3 + 1} cache hit key=orders:list age={i % 50}s")
        if i % 60 == 30:
            add(second, "INFO", "scheduler heartbeat ok")
        if i == 301:
            add(second, "WARN", "payments config reloaded: db pool size changed from 50 to 5")
        if i in (412, 431, 447):
            add(second, "ERROR", f"payments POST /v1/payments 500 order={88000 + i}: "
                                 "timed out after 3000ms waiting for a database connection (pool 5/5 in use)")
        if i == 450:
            add(second, "ERROR", "payments health check failed: 3 failed charges in 2 minutes")
    return "\n".join(lines) + "\n"
