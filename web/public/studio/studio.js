(() => {
  const root = document.getElementById("studio");
  const $ = selector => root.querySelector(selector);
  const state = {
    page: "Workbench", config: null, goal: "", sources: [], mode: "auto", output: "auto",
    memory: true, attempts: 2, run: null, history: [], benchmark: null,
    openNotes: false, message: "", error: false, busy: false
  };
  const entities = {"&":"&amp;", "<":"&lt;", ">":"&gt;", '"':"&quot;", "'":"&#39;"};
  const esc = value => String(value ?? "").replace(/[&<>"']/g, char => entities[char]);

  async function api(path, method = "GET", body) {
    const response = await fetch("/api/" + path, {
      method, headers: body ? {"Content-Type": "application/json"} : {},
      body: body ? JSON.stringify(body) : undefined
    });
    if (response.ok) return response.json();
    let message = `Request failed (${response.status}).`;
    try {
      const {detail} = await response.json();
      if (typeof detail === "string") message = detail;
      else if (Array.isArray(detail)) {
        message = detail.map(d => d.loc.slice(1).join(" / ") + " — " + d.msg).join(". ");
      }
    } catch { /* A proxy can return a non-JSON error. */ }
    throw new Error(message);
  }

  async function runWorkflow(task) {
    const response = await fetch("/api/workflow-stream", {
      method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(task)
    });
    if (!response.ok) {
      const detail = (await response.json()).detail;
      throw new Error(Array.isArray(detail) ? detail.map(d => d.loc.slice(1).join(" / ")+" — "+d.msg).join(". ") : detail);
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = "";
    try {
      while (true) {
        const {value,done} = await reader.read();
        if (done) throw new Error("Connection closed before the result arrived. Check History for the completed run.");
        pending += value;
        const lines = pending.split("\n");
        pending = lines.pop();
        for (const line of lines.filter(Boolean)) {
          const message = JSON.parse(line);
          if (message.type === "error") throw new Error(message.detail);
          if (message.type === "result") return message.run;
          if (message.type === "agent") {
            const e = message.event;
            const status = root.querySelector(".busy");
            if (status) status.textContent = "Attempt "+e.attempt+" · "+e.agent+" · "+e.detail;
          }
        }
      }
    } finally {
      reader.releaseLock();
    }
  }

  function heading(section, title, subtitle = "") {
    return `<div class="intro"><div class="eyebrow">${esc(section)}</div>
      <h1>${esc(title)}</h1>${subtitle ? `<p>${esc(subtitle)}</p>` : ""}</div>`;
  }

  function action(id, label, style = "primary") {
    return `<button class="${style}" data-act="${id}">${esc(label)}</button>`;
  }

  function sourceFields(source, index) {
    return `<div class="source"><div class="row">
      <label for="s${index}">Source ${index + 1}</label>
      <button class="plain" data-remove="${index}">Remove</button></div>
      <input id="s${index}" class="field" maxlength="160" placeholder="Source title" value="${esc(source.title)}">
      <label class="sub" for="t${index}">Evidence text</label>
      <textarea id="t${index}" class="field" maxlength="6000">${esc(source.text)}</textarea></div>`;
  }

  function workbench() {
    const path = ["Recall relevant experience", "Plan and gather evidence", "Draft and score the brief",
                  "Revise failed checks and record improvements"];
    return heading("Agent workspace", "Workflow studio",
      "Give the agents a goal, inspect their decisions, and see what carries into the next run.") +
      `<div class="layout"><section class="panel"><div class="row"><h2>New workflow</h2>
      ${state.config ? action("sample", "Load example", "secondary sample") : action("connect", "Connect", "secondary")}
      </div><label for="goal">Goal</label>
      <textarea id="goal" class="field goal" maxlength="2000" rows="3"
        placeholder="What decision should the agents help you make?">${esc(state.goal)}</textarea>
      <label for="output">Deliverable</label><select id="output" class="field">
      ${Object.entries({auto:"Choose from my goal",papers:"Research paper list",meeting:"Interactive meeting-room frontend",brief:"Evidence-backed decision brief",answer:"Model-written response"}).map(([v,label]) =>
        `<option value="${v}" ${state.output === v ? "selected" : ""}>${label}</option>`).join("")}</select>
      <p class="sub">Paper requests search arXiv by topic. Meeting-room requests produce an HTML preview. Other open-ended goals use a language model.</p>
      <details id="notes" ${state.openNotes ? "open" : ""}><summary>Evidence notes · ${state.sources.length}</summary>
      <p class="sub">Paste source material for the research agent. The example uses fictional competitors.</p>
      ${state.sources.map(sourceFields).join("")}${state.sources.length < 20 ? action("add","Add note","secondary") : ""}
      </details><div class="options"><label>Execution <select id="mode" class="field">
      <option value="auto" ${state.mode === "auto" ? "selected" : ""}>Automatic</option>
      <option value="local" ${state.mode === "local" ? "selected" : ""}>Offline brief</option><option value="model" ${state.config?.model_available ? "" : "disabled"}
      ${state.mode === "model" ? "selected" : ""}>Language model</option></select></label>
      <label>Attempt limit <select class="field" id="attempts">
      ${[1,2,3].map(n => `<option ${state.attempts === n ? "selected" : ""}>${n}</option>`).join("")}
      </select></label></div><div class="footer row"><label><input type="checkbox" id="memory"
      ${state.memory ? "checked" : ""}> Use past experience</label>${action("run","Run workflow →")}</div></section>
      <aside class="panel dark"><div class="eyebrow">Execution path</div><h2>Inside the workflow</h2>
      <ol>${path.map((p,i) => `<li><b>${["01","02","03","↺"][i]}</b><span>${p}</span></li>`).join("")}</ol></aside></div>`;
  }

  function report(output, sources) {
    const findings = output.findings.map(f => `<div><b>${esc(sources[f.source-1]?.title || "Unverified source")}</b>
      <blockquote>${esc(f.quote)}</blockquote></div>`);
    const sections = [["Pilot",output.experiment], ["Decision rule",output.decision_rule], ["Risk",output.risk]];
    return `<div class="stack"><h3>Recommendation</h3><p class="output">${esc(output.recommendation)}</p><h3>Evidence</h3>
      ${findings.join("") || '<p class="muted">No cited findings.</p>'}
      ${sections.filter(([,v]) => v).map(([k,v]) => `<div><h3>${k}</h3><p>${esc(v)}</p></div>`).join("")}</div>`;
  }

  function trajectory(run) {
    const attempts = run.attempts.map(a => `<details><summary>Attempt ${a.number} · ${a.score}/100</summary>
      <p class="mono">${esc(a.tool)}</p>
      ${a.review ? `<p><b>Critic review</b> · ${esc(a.review)}</p>` : ""}
      ${a.research_notes ? `<details><summary>Research handoff</summary>${Object.entries(a.research_notes).map(([k,items]) =>
        `<div class="check"><b>${esc(k.replaceAll("_"," "))}</b><ul>${items.map(v=>`<li>${esc(v)}</li>`).join("")}</ul></div>`).join("")}</details>` : ""}
      ${a.plan.map(p => `<div><b>${esc(p.owner)}</b> · ${esc(p.task)}</div>`).join("")}
      ${a.checks.map(c => `<div class="check"><b class="${c.passed ? "ok" : "fail"}">${c.passed ? "Pass" : "Fail"}</b>
      · ${esc(c.criterion)}</div>`).join("")}
      <details><summary>Draft</summary>${report(a.report,run.sources)}</details></details>`);
    const events = run.trace.map(t => `<div class="check"><b>${esc(t.agent)}</b> · ${esc(t.detail)}
      <small>${t.tool ? esc(t.tool)+" · "+esc(t.transport)+" · " : ""}${esc(t.elapsed_ms)} ms</small></div>`);
    return `<section class="panel"><h2>Agent trajectory</h2>${attempts.join("")}
      <details><summary>Event log</summary>${events.join("")}</details></section>`;
  }

  function experience(run) {
    const memories = run.memory.map(m => `<div class="check"><b>${esc(m.origin)}</b> · ${esc(m.actions.join(", "))}
      <p class="sub">${Math.round(m.similarity * 100)}% similarity · ${esc(m.note)}</p></div>`);
    const feedback = run.feedback;
    return `<section class="panel"><h2>Experience</h2><h3>Retrieved</h3>
      ${memories.join("") || '<p class="muted">No prior experience retrieved.</p>'}
      <h3 class="label">Learned this run</h3><p>${esc(run.learned.join(", ") || "No verified repairs.")}</p>
      <div class="footer">${action("repeat","Use this goal again","secondary")}</div></section>
      <section class="panel"><h2>Human feedback</h2><label for="priority">Prioritize next time</label>
      <select id="priority" class="field">${["coverage","experiment","risk"].map(v =>
        `<option ${feedback?.priority === v ? "selected" : ""}>${v}</option>`).join("")}</select>
      <label for="note">Reviewer note</label><textarea class="field" maxlength="500" id="note">${esc(feedback?.note || "")}</textarea>
      ${action("feedback",feedback ? "Update feedback" : "Save feedback")}</section>`;
  }

  function artifactView(a, r) {
    if (a?.kind === "meeting") {
      return `<h2>Meeting-room frontend</h2><p class="sub">Try the room controls or save the standalone prototype.</p>
        <iframe id="prototype" title="Interactive meeting-room preview" sandbox="allow-scripts" srcdoc="${esc(a.html)}"></iframe>
        ${action("download","Download HTML","secondary")}`;
    }
    if (a?.kind === "papers") {
      const rows = a.papers.map(p => `<li class="paper"><div class="sub">${esc(p.year)} · ${esc(p.topic)}</div>
        <a href="https://arxiv.org/abs/${encodeURIComponent(p.id)}" target="_blank" rel="noopener noreferrer">${esc(p.title)}</a>
        <div class="sub">${esc(p.authors)}</div><p>${esc(p.summary)}</p></li>`);
      return `<h2>Research reading list</h2><p>${esc(r.report.recommendation)}</p><p class="sub">${esc(a.origin)}</p>
        <ol>${rows.join("")}</ol>${rows.length ? action("download","Download reading list","secondary") : ""}`;
    }
    if (a?.kind === "answer") {
      return `<h2>Written response</h2><div class="output">${esc(a.answer)}</div>${action("download","Download Markdown","secondary")}`;
    }
    return `<h2>Selected output</h2>${report(r.report,r.sources)}`;
  }

  function download(a) {
    let content, filename, type;
    if (a.kind === "meeting") {
      content = a.html; filename = "meeting-room.html"; type = "text/html";
    } else {
      filename = a.kind === "papers" ? "reading-list.md" : "response.md";
      content = a.kind === "papers" ? [a.title,a.origin,...a.papers.map(p =>
        `## ${p.title}\n${p.authors} (${p.year})\n${p.url}\n\n${p.summary}`)].join("\n\n") : a.answer;
      type = "text/markdown";
    }
    const url = URL.createObjectURL(new Blob([content], {type:type + ";charset=utf-8"}));
    const link = document.createElement("a");
    link.href = url; link.download = filename; link.click();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
  }

  function results() {
    const r = state.run;
    if (!r) return '<section class="panel"><h2>Run details</h2><p>Run a workflow or open a run from history.</p></section>';
    const metrics = [["Rubric score",r.score + "/100"],["Attempts",r.attempts.length],["Memories used",r.memory.length]];
    const titles = {papers:"Paper collection",meeting:"Frontend prototype",answer:"Task response",brief:"Decision brief"};
    return heading("Run details · " + r.mode, titles[r.output] || "Decision brief", r.goal) +
      `<div class="panel metrics">${metrics.map(([k,v]) => `<div><div class="sub">${k}</div><div class="metric">${v}</div></div>`).join("")}
      <div><div class="sub">Outcome</div><strong>${esc(r.status.replace("_"," "))}</strong></div></div>
      <div class="layout"><div><section class="panel">${artifactView(r.artifact,r)}</section>
      ${trajectory(r)}</div><aside>${experience(r)}</aside></div>`;
  }

  function history() {
    const rows = state.history.map(r => `<button class="history" data-run="${esc(r.id)}"><span><b>${esc(r.goal)}</b><br>
      <small>${esc(new Date(r.created).toLocaleString())} · ${esc(r.status.replace("_"," "))}</small></span>
      <span class="pill">${r.score}/100</span></button>`);
    return heading("Workspace record", "Run history") +
      `<section class="panel">${rows.join("") || "<p>No completed workflows yet.</p>"}</section>`;
  }

  function benchmarks() {
    const b = state.benchmark;
    let table = "";
    if (b) {
      const rows = b.cases.map(c => `<tr><td>${esc(c.case)}</td><td>${c.cold_first}</td><td>${c.warm_first}</td>
        <td>${c.cold_attempts} → ${c.warm_attempts}</td><td>${c.expected_evidence ? "Found" : "Missing"}</td></tr>`);
      table = `<div class="tableWrap"><table><thead><tr><th>Case</th><th>Cold score</th><th>Warm score</th>
        <th>Attempts</th><th>Expected evidence</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>
        <p class="footer">Missing evidence · ${esc(b.control.status.replace("_"," "))} · <b>${b.passed ? "Suite passed" : "Review results"}</b></p>`;
    }
    return heading("Evaluation suite","Benchmarks","Compare first attempts on held-out goals with and without retrieved experience.") +
      `<section class="panel"><div class="row"><h2>Paired workflow trials</h2>${action("benchmark","Run benchmark")}</div>
      <p class="muted">Three simulated cases, each with its own isolated memory, plus a missing-evidence control.</p>${table}</section>`;
  }

  const pages = {Workbench:workbench, Results:results, History:history, Benchmarks:benchmarks};
  function draw() {
    const tabs = Object.keys(pages).map(p => `<button data-page="${p}" class="${state.page === p ? "active" : ""}">${p}</button>`);
    root.innerHTML = `<header class="top"><div class="brand"><i class="logo"></i>Evo <small>Workflow studio</small></div>
      <div class="context">${esc(state.config?.engine || "Local")} / agent orchestration</div></header>
      <div class="frame"><nav class="tabs" aria-label="Workspace">${tabs.join("")}</nav>
      <div role="status" aria-live="polite">${state.message ? `<div class="notice ${state.error ? "error" : ""}">${esc(state.message)}</div>` : ""}
      ${state.busy ? '<span class="busy">Working…</span>' : ""}</div>${pages[state.page]()}</div>`;
    if (state.busy) root.querySelectorAll("button,select,input,textarea").forEach(el => el.disabled = true);
  }

  function readForm() {
    if (!$("#goal")) return;
    state.goal = $("#goal").value;
    state.mode = $("#mode").value;
    state.output = $("#output").value;
    state.memory = $("#memory").checked;
    state.attempts = Number($("#attempts").value);
    state.openNotes = $("#notes").open;
    state.sources = state.sources.map((_,i) => ({title: $("#s"+i).value, text: $("#t"+i).value}));
  }

  async function perform(fn) {
    if (state.busy) return;
    state.busy = true;
    draw();
    try { await fn(); }
    catch (error) { state.message = error.message; state.error = true; }
    finally { state.busy = false; draw(); }
  }

  async function connect() { state.config = await api("config"); }

  root.addEventListener("click", event => {
    const button = event.target.closest("button");
    if (!button || state.busy) return;
    readForm();
    state.message = "";
    state.error = false;
    const {page, run, remove, act} = button.dataset;
    if (page) return perform(async () => {
      state.page = page;
      if (page === "History") state.history = await api("runs");
    });
    if (run) return perform(async () => {
      state.run = await api("runs/" + run);
      state.page = "Results";
    });
    if (remove !== undefined) {
      state.sources.splice(Number(remove), 1);
      return draw();
    }
    switch (act) {
      case "connect": return perform(connect);
      case "sample":
        state.mode = "local";
        state.output = "auto";
        state.goal = state.config.sample.goal;
        state.sources = structuredClone(state.config.sample.sources);
        state.openNotes = false;
        break;
      case "add":
        state.sources.push({title:"", text:""});
        state.openNotes = true;
        break;
      case "repeat":
        state.goal = state.run.goal;
        state.sources = structuredClone(state.run.sources);
        state.mode = state.run.output ? state.run.mode : "auto";
        state.output = state.run.output || "auto";
        state.page = "Workbench";
        break;
      case "run": return perform(async () => {
        state.run = await runWorkflow({
          goal: state.goal, sources: state.sources, mode: state.mode, output: state.output,
          use_memory: state.memory, max_attempts: state.attempts
        });
        state.page = "Results";
      });
      case "benchmark": return perform(async () => { state.benchmark = await api("benchmarks","POST"); });
      case "download": return download(state.run.artifact);
      case "feedback": {
        const review = {priority: $("#priority").value, note: $("#note").value};
        return perform(async () => {
          state.run.feedback = await api("runs/" + state.run.id + "/feedback", "PUT", review);
          state.message = "Feedback saved for related goals.";
        });
      }
    }
    draw();
  });
  perform(connect);
})();
