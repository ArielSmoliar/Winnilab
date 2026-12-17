"""Optional local fixture capture. Requires pre-downloaded weights. Never run in CI."""
import json
import os
from pathlib import Path
import sys

from winnilab import bundle, recording


def main(directory):
    if directory.name != recording.REVISION:
        raise SystemExit("Expected the exact pinned local model snapshot directory")
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    model, tokenizer = load(str(directory))
    scenario = bundle.load_scenario("examples/booking/scenario.json")
    call = recording.model_call(scenario["request"])
    prompt = tokenizer.apply_chat_template(call["request"]["messages"], tokenize=False,
                                           add_generation_prompt=True)
    text = generate(model, tokenizer, prompt=prompt, sampler=make_sampler(temp=0.0),
                    max_tokens=call["settings"]["max_tokens"], verbose=False)
    print(repr(text), file=sys.stderr)
    body = text.strip()
    if body.startswith("```json") and body.endswith("```"):
        body = body[7:-3].strip()
    response = bundle.decode(body.encode())
    if bundle.canonical(response) != b'{"action":"watch","confirm_key":false}':
        raise SystemExit("Model did not choose a supported daily watch")
    print(json.dumps([{"source": "model", "call": call, "response": response}], indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
