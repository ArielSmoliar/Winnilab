// Loaded only by an explicit request. Never send a learner's text to a server.
let generate;
async function loadModel() {
  const {pipeline, env} = await import("https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1/dist/transformers.min.js");
  env.allowLocalModels = false;
  env.backends.onnx.wasm.numThreads = 1;
  generate = await pipeline("text-generation", "HuggingFaceTB/SmolLM2-360M-Instruct", {
    device: "wasm",
    dtype: "q8",
    revision: "a10cc1512eabd3dde888204e902eca88bddb4951",
    progress_callback(event) {
      if (!event.file?.endsWith(".onnx")) return;
      if (event.status === "progress") {
        postMessage({type:"progress", loaded:event.loaded, total:364564671});
      }
      if (event.status === "done") postMessage({type:"starting"});
    }
  });
  postMessage({type:"ready"});
}

self.onmessage = async ({data}) => {
  try {
    if (data.type === "connect") return await loadModel();
    if (data.type !== "ask" || !generate) throw new Error("Missing model");
    const response = await generate([{role:"user", content:data.prompt}], {
      max_new_tokens:16, do_sample:false, return_full_text:false
    });
    const message = response[0].generated_text.at(-1);
    if (message.role !== "assistant" || typeof message.content !== "string") throw new Error("Missing reply");
    postMessage({type:"answer", text:message.content.trim()});
  } catch {
    postMessage({type:"failed"});
  }
};
