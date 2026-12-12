import { loadPyodide } from "./runtime/pyodide.mjs";

async function initialize() {
  const [py, sources] = await Promise.all([
    loadPyodide({ indexURL: new URL("./runtime/", self.location.href).href }),
    fetch("./checker.json").then((response) => response.json()),
  ]);
  py.FS.mkdir("grounded");
  for (const [name, source] of Object.entries(sources)) {
    py.FS.writeFile("grounded/" + name + ".py", source);
  }
  // Pass user input as JSON data, never as executable Python source.
  return py.runPython(
    "import json\n" +
    "from grounded import check\n" +
    "def review(raw):\n" +
    "    data = json.loads(raw)\n" +
    "    try:\n" +
    "        return json.dumps(check(data['reference'], data['answer'], data['required']))\n" +
    "    except (ValueError, TypeError) as error:\n" +
    "        return json.dumps({'error': str(error)})\n" +
    "review"
  );
}

const review = initialize();
self.onmessage = async ({ data: { id, raw } }) => {
  try {
    const check = await review;
    self.postMessage({ id, result: JSON.parse(check(raw)) });
  } catch {
    self.postMessage({ id, failed: true });
  }
};
