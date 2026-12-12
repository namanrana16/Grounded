(() => {
  let worker, sequence = 0;
  const pending = new Map();

  function reset() {
    worker?.terminate();
    worker = null;
    for (const finish of pending.values()) finish(null);
  }

  function run(payload, signal) {
    const raw = JSON.stringify(payload);
    if (new TextEncoder().encode(raw).length > 65536) {
      throw new Error("Enter a request of up to 64 KiB.");
    }
    if (!worker) {
      worker = new Worker("./check-worker.js", { type: "module" });
      worker.onerror = reset;
      worker.onmessage = ({ data }) => {
        if (data.failed) reset();
        else pending.get(data.id)?.(data.result);
      };
    }
    return new Promise((resolve, reject) => {
      const id = ++sequence;
      const timer = setTimeout(reset, 60000);
      const abort = () => finish(null);
      function finish(result) {
        clearTimeout(timer);
        signal.removeEventListener("abort", abort);
        pending.delete(id);
        if (!result) reject(new Error("Could not load the browser checker. Check your connection and retry."));
        else if (result.error) reject(new Error(result.error));
        else resolve(result);
      }
      pending.set(id, finish);
      signal.addEventListener("abort", abort, { once: true });
      worker.postMessage({ id, raw });
    });
  }

  window.groundedPages = { run };
  const repo = "https://github.com/namanrana16/Grounded";
  const link = document.createElement("a");
  link.href = repo;
  link.textContent = "View on GitHub ↗";
  document.querySelector(".top-meta").replaceChildren(link);
  document.querySelector("#engine-note").textContent = "Checked in your browser. Your text stays here.";
  const setup = document.createElement("a");
  setup.href = repo + "#optional-jev-verification";
  setup.textContent = "Jev setup ↗";
  setup.title = "Use Jev with the locally installed version of Grounded";
  document.querySelector(".engine-toggle").replaceWith(setup);
  document.querySelectorAll("textarea").forEach((field) => { field.spellcheck = false; });
})();
