const $ = (selector) => document.querySelector(selector);
const policy = $("#policy-input"),
  answer = $("#answer-input"),
  facts = $("#required-input");
const reply = $("#reply-input"),
  download = $("#download-button"),
  copy = $("#copy-reply");
const main = { out: $("#result-content"), run: $("#check-button"), action: download };
const inbox = { out: $("#reply-result-content"), run: $("#review-reply"), action: copy };
let engine = "offline",
  ticket;

function node(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  el.textContent = text;
  return el;
}

function render(report, target) {
  const summary = node("div", "summary-card", "");
  const issues = report.claims.filter((c) => c.verdict !== "supported").length;
  const heading = report.ready
    ? "All checks passed"
    : issues
      ? issues + (issues === 1 ? " claim needs review" : " claims need review")
      : "Missing required facts";
  summary.append(node("div", "summary-title", heading));
  const row = node("div", "count-row", "");
  for (const type of ["supported", "contradicted", "unsupported", "off_topic"]) {
    const count = report.claims.filter((c) => c.verdict === type).length;
    if (count) row.append(node("span", "count-pill count-" + type, count + " " + type.replace("_", " ")));
  }
  summary.append(row);
  const list = node("div", "claim-list", "");
  for (const item of report.claims) {
    const card = node("article", "claim-card", "");
    card.dataset.verdict = item.verdict;
    const header = node("div", "claim-header", "");
    header.append(
      node("p", "claim-text", item.claim),
      node("span", "verdict-badge", item.verdict.replace("_", " ").toUpperCase()),
    );
    card.append(header, node("p", "claim-reason", item.reason));
    if (item.evidence) {
      const quote = node("blockquote", "evidence", "");
      quote.append(node("mark", "", item.evidence));
      card.append(quote);
    }
    if (Number.isFinite(item.confidence))
      card.append(node("div", "confidence", "Jev confidence " + (item.confidence * 100).toFixed(1) + "%"));
    list.append(card);
  }
  target.replaceChildren(summary, list);
  if (report.missing.length) {
    const missing = node("div", "missing-box", "");
    missing.append(node("h3", "", "MISSING REQUIRED FACTS"));
    const ul = node("ul", "", "");
    for (const fact of report.missing) ul.append(node("li", "", fact));
    missing.append(ul);
    target.append(missing);
  }
}

// An edit or a new check makes every previous response stale.
function invalidate(view, message = "Draft changed. Run the check again to refresh the report.") {
  view.request?.abort();
  view.action.disabled = true;
  view.report = null;
  view.run.disabled = false;
  view.out.setAttribute("aria-busy", "false");
  view.out.replaceChildren(node("div", "empty-state", message));
}

async function check(payload, signal) {
  if (window.groundedPages) return window.groundedPages.run(payload, signal);
  const response = await fetch("/api/check", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    signal,
    body: JSON.stringify(payload),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Check failed. Try again.");
  return result;
}

async function review(view, example) {
  invalidate(view);
  const payload =
    view === main
      ? {
          reference: policy.value,
          answer: answer.value,
          required: facts.value.split("\n").filter((s) => s.trim()),
          engine,
        }
      : { reference: ticket.reference, answer: reply.value, required: ticket.required, engine: "offline" };
  if (!payload.reference.trim() || !payload.answer.trim()) {
    invalidate(view, "Enter both a policy and a reply to check.");
    return;
  }
  const request = (view.request = new AbortController());
  view.run.disabled = true;
  view.out.setAttribute("aria-busy", "true");
  const message = window.groundedPages ? "Checking in your browser… The first run loads Python." : "Checking claims…";
  view.out.replaceChildren(node("p", "loading-state", message));
  try {
    const result = example?.report ?? await check(payload, request.signal);
    if (request.signal.aborted) return;
    render(result, view.out);
    view.report = result;
    if (window.matchMedia("(max-width: 800px)").matches && document.activeElement === view.run)
      view.out.scrollIntoView({ block: "start" });
    view.action.disabled = view === inbox && !result.ready;
  } catch (error) {
    if (request.signal.aborted) return;
    view.out.replaceChildren(
      node(
        "p",
        "error-card",
        !window.groundedPages && error instanceof TypeError
          ? "Cannot reach Grounded. Restart the local server and try again."
          : error.message,
      ),
    );
  } finally {
    if (!request.signal.aborted) {
      view.run.disabled = false;
      view.out.setAttribute("aria-busy", "false");
    }
  }
}

function switchTab(id) {
  for (const name of ["claims", "reply"]) {
    const active = id === name;
    $("#panel-" + name).hidden = !active;
    $("#tab-" + name).classList.toggle("active", active);
    $("#tab-" + name).setAttribute("aria-selected", String(active));
  }
  if (id === "reply" && ticket && !inbox.request) review(inbox, reply.value === ticket.answer ? ticket : null);
}
for (const id of ["claims", "reply"]) {
  const tab = $("#tab-" + id);
  tab.onclick = () => switchTab(id);
  tab.onkeydown = (event) => {
    if (["ArrowLeft", "ArrowRight"].includes(event.key)) {
      const other = id === "claims" ? "reply" : "claims";
      switchTab(other);
      $("#tab-" + other).focus();
    }
  };
}
for (const input of [policy, answer, facts]) input.oninput = () => invalidate(main);
reply.oninput = () => {
  $("#copy-status").textContent = "Simulated inbox. Nothing is sent to the customer.";
  invalidate(inbox);
};
main.run.onclick = () => review(main);
inbox.run.onclick = () => review(inbox);
for (const button of document.querySelectorAll(".engine-option")) {
  button.onclick = () => {
    if (engine === button.dataset.engine) return;
    engine = button.dataset.engine;
    for (const b of document.querySelectorAll(".engine-option")) {
      b.setAttribute("aria-pressed", String(b === button));
      b.classList.toggle("selected", b === button);
    }
    $("#engine-note").textContent = engine === "offline" ? "Runs locally with Python." : "Remote verification";
    $("#jev-disclosure").hidden = engine !== "jev";
    invalidate(main, "Engine changed. Check the answer to run " + button.firstChild.textContent.trim() + ".");
  };
}
download.onclick = () => {
  if (!main.report) return;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(main.report, null, 2)], { type: "application/json" }));
  link.download = "grounded-check.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
};
copy.onclick = async () => {
  if (!inbox.report?.ready) return;
  try {
    await navigator.clipboard.writeText(reply.value);
    copy.querySelector("span").textContent = "Copied to clipboard";
    setTimeout(() => (copy.querySelector("span").textContent = "Copy reviewed reply"), 1600);
  } catch {
    reply.select();
    $("#copy-status").textContent = "Clipboard unavailable. Copy the selected text manually.";
  }
};

function menu(selector, items, onPick) {
  const element = $(selector);
  items.forEach((item) => element.add(new Option(item.name)));
  element.onchange = () => onPick(items[element.selectedIndex]);
  element.onchange();
}

async function start() {
  const response = await fetch(window.groundedPages ? "./examples.json" : "/api/examples");
  if (!response.ok) throw new Error();
  const { examples, jev_available } = await response.json();
  const jev = $('[data-engine="jev"]');
  if (jev) {
    jev.disabled = !jev_available;
    jev.title = jev_available ? "Use the TypeSafe API" : "Set TYPESAFE_API_KEY in .env and reload";
    $(".availability").textContent = jev_available ? "" : "KEY NEEDED";
  }
  menu(
    "#example-select",
    examples.filter((e) => !e.customer),
    (example) => {
      policy.value = example.reference;
      answer.value = example.answer;
      facts.value = example.required.join("\n");
      if (engine === "offline") review(main, example);
      else invalidate(main, "Check the answer to send this example to Jev.");
    },
  );
  menu(
    "#ticket-select",
    examples.filter((e) => e.customer),
    (example) => {
      ticket = example;
      $(".customer-card p").textContent = ticket.customer;
      $("#reply-policy-text").textContent = ticket.reference;
      reply.value = ticket.answer;
      invalidate(inbox, "Review the draft before copying.");
      if (!$("#panel-reply").hidden) review(inbox, example);
    },
  );
}
start().catch(() => {
  invalidate(main, "Examples unavailable. Reload the page or enter your own policy.");
  inbox.run.disabled = true;
  inbox.out.textContent = "Reload to retry loading the inbox.";
});
