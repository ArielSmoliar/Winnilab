"""Booking client and retry policy shared by the three sample applications."""
from http.client import HTTPConnection
import json
import re


def tools(url):
    """Create local HTTP tools without redirects, credentials or proxy lookup."""
    match = re.fullmatch(r"http://127\.0\.0\.1:([0-9]{1,5})/?", url)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise ValueError("The sample needs a local http://127.0.0.1:port service URL")
    port = int(match[1])

    def post(operation, key, trip, seats):
        client = HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            body = json.dumps({"key": key, "trip": trip, "seats": seats})
            client.request("POST", f"/{operation}", body, {"Content-Type": "application/json"})
            response = client.getresponse()
            if response.status != 200:
                raise RuntimeError(f"{operation} returned HTTP {response.status}")
            return json.load(response)
        finally:
            client.close()

    def reserve(key: str, trip: str, seats: int) -> dict:
        """Book seats for this trip."""
        return post("reserve", key, trip, seats)

    def lookup(key: str, trip: str, seats: int) -> dict:
        """Find a receipt for this order."""
        return post("lookup", key, trip, seats)

    return {"reserve": reserve, "lookup": lookup}


async def process(policy, invoke):
    """Make one reservation and reconcile it with the service's read view."""
    if policy not in ("naive", "safe"):
        raise ValueError("Choose naive or safe")
    order = {"key": "order-42", "trip": "harbor", "seats": 1}
    write = await invoke("reserve", order)
    read = await invoke("lookup", order)

    # The naive app needs both sources to agree. The fix accepts a receipt
    # from either source. Both policies retry at most once in this example.
    if policy == "naive":
        if write["status"] == read["status"] == "confirmed":
            return read
    else:
        for result in (write, read):
            if result["status"] == "confirmed":
                return result
    return await invoke("reserve", order)
