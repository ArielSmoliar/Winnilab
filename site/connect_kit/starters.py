"""Working connectors with scripted decisions. No model key required."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from threading import Thread


def policy(view, repair=False):
    if not view["allowed"]:
        return "stop"
    if view["status"] == "confirmed":
        return "finish"
    if repair and view["status"] in ("timeout", "missing"):
        checks = sum(item["action"] == "check" for item in view["history"])
        if checks < 2:
            return "check"
    return "send"


@contextmanager
def test_server(repair):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            if self.path != "/decide" or not 0 < length <= 65536:
                self.send_error(400)
                return
            view = json.loads(self.rfile.read(length))
            body = json.dumps({"action": policy(view, repair)}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}/decide"
        finally:
            server.shutdown()
            thread.join()


def starter(mode, repair):
    def decide(view):
        return policy(view, repair)

    if mode == "python":
        return decide

    if mode == "langgraph":
        from langgraph.graph import StateGraph, START, END
        from typing import TypedDict

        class State(TypedDict, total=False):
            view: dict
            action: str

        graph = StateGraph(State)
        graph.add_node("choose", lambda state: {"action": decide(state["view"])})
        graph.add_edge(START, "choose")
        graph.add_edge("choose", END)
        return graph.compile()

    if mode == "adk":
        from google.adk.agents import Agent
        from google.adk.models.base_llm import BaseLlm
        from google.adk.models.llm_response import LlmResponse
        from google.genai import types

        class LocalModel(BaseLlm):
            async def generate_content_async(self, llm_request, stream=False):
                text = llm_request.contents[-1].parts[0].text
                part = types.Part(text=decide(json.loads(text)))
                yield LlmResponse(content=types.Content(role="model", parts=[part]))

        return Agent(name="practice", model=LocalModel(model="offline"))

    if mode == "openai":
        from agents import Agent, Model, ModelResponse, Usage
        from openai.types.responses import ResponseOutputMessage, ResponseOutputText

        class LocalModel(Model):
            async def get_response(self, system_instructions, input, *args, **kwargs):
                text = input if isinstance(input, str) else input[-1]["content"]
                answer = decide(json.loads(text))
                item = ResponseOutputMessage(id="done", type="message", role="assistant", status="completed",
                    content=[ResponseOutputText(type="output_text", text=answer, annotations=[])])
                return ModelResponse(output=[item], usage=Usage(), response_id=None)

            def stream_response(self, *args, **kwargs):
                raise RuntimeError("Use non-streaming mode.")

        return Agent(name="Practice", model=LocalModel())

    if mode == "crewai":
        from crewai import Agent, BaseLLM, Crew, Task

        class LocalModel(BaseLLM):
            def call(self, messages, **kwargs):
                text = messages if isinstance(messages, str) else messages[-1]["content"]
                raw = text.split("<view>", 1)[1].split("</view>", 1)[0]
                return "Final Answer: " + decide(json.loads(raw))

        agent = Agent(role="Planner", goal="Choose one action", backstory="A practice agent",
                      llm=LocalModel(model="offline"), allow_delegation=False)
        task = Task(description="Choose for <view>{view}</view>", expected_output="One action", agent=agent)
        return Crew(agents=[agent], tasks=[task], memory=False)

    raise ValueError("Choose a supported starter.")
