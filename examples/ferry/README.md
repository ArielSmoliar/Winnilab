# What happens when the last ferry seat is gone?

One passenger requests a seat on a fictional ferry. A primary worker may crash before sending the request or after the ferry assigns a seat but before the worker saves its receipt. The backup retries two virtual seconds later. The ferry remembers each booking key.

## Run the example

With Python 3.12 or later, install the Winnilab wheel into an active virtual environment. From the checkout root, substitute the path to your wheel.

```sh
python3 -m pip install --no-index /path/to/winnilab-0.1.0-py3-none-any.whl
python3 examples/ferry/simulate.py
```

For a source checkout, run `PYTHONPATH=src python3 examples/ferry/simulate.py`. The script uses no network services. Its assertions verify six policy and crash combinations at each of two capacities. The two printed failures are expected. A successful experiment exits with code zero.

## Read the results

With a local key, each worker books under its own identity. After a crash following assignment, the backup takes seat 2B if available. If 2A was the last seat, the backup hears “sold out” and saves no receipt, even though 2A is held. With the shared passenger key, both attempts return 2A. The service must look up existing keys before checking availability.

## Try another resource

1. Replace `Sailing.reserve` with a service that owns inventory and returns a result and a reservation ID. Keep durable records in that service across crashes.
2. In `simulate`, schedule messages at integer virtual milliseconds. Keep the ticket returned by `schedule` so a crash can cancel a pending local save. Let the service reply determine whether a receipt can be stored.
3. In `main`, assert both the service inventory and the saved receipt. Try changing the retry key or moving the crash past the save.

This standalone example reuses `winnilab.engine.Scheduler` directly. It models one passenger and a single retry. It has no price monitoring, model recording, checkpoint, portable run bundle or browser view.
