// The BDI inspector of SPADE-BDI: the mental state of the agent (beliefs, plans,
// intentions), its AgentSpeak program and the trace of its reasoning.
import { html, useState, useMemo, useEffect, useRef, useResource, useStore, api, clock, dateTime, getQuery, setQuery } from "spade/lib.js";
import { Icon, Badge, Card, Empty, Loading, ErrorBox, Stat, KeyValues, Drawer, EventRow, EventDetail, run, toast } from "spade/ui.js";

const API = "/spade/api/bdi";
const PAGE = "/spade/ext/bdi/";
let STATIC = "";

// Events

function b(text) {
  return html`<b>${text}</b>`;
}

function from(source) {
  return source && source !== "self" ? html` from ${b(source)}` : "";
}

export function planName(plan) {
  if (!plan) return "?";
  return plan.label ? `@${plan.label}` : `#${plan.id} ${plan.event}`;
}

function describe(event) {
  const d = event.data || {};
  switch (event.kind) {
    case "bdi.belief.added":
      return { icon: "plus", tone: "teal", text: html`Belief ${b(d.belief)} added${from(d.source)}` };
    case "bdi.belief.removed":
      return { icon: "x", tone: "gray", text: html`Belief ${b(d.belief)} removed` };
    case "bdi.goal":
      return { icon: "target", tone: "accent", text: html`Goal ${b(d.event)}${from(d.source)}` };
    case "bdi.goal.failed":
      return { icon: "alert", tone: "danger", text: html`Goal ${b(d.event)} failed: ${d.error}` };
    case "bdi.plan.selected":
      return { icon: "book", tone: "violet", text: html`Plan ${b(planName(d.plan))} chosen for ${b(d.event)}` };
    case "bdi.intention.finished":
      return { icon: "check", tone: "ok", text: html`Intention ${b(d.event || `#${d.intention}`)} finished` };
    case "bdi.intention.failed":
      return { icon: "skull", tone: "danger", text: html`Intention ${b(d.event || `#${d.intention}`)} failed: ${d.error}` };
    case "bdi.action":
      return d.action === ".print"
        ? { icon: "terminal", tone: "info", text: html`<span class="mono">${d.text}</span>` }
        : { icon: "zap", tone: "pink", text: html`Action ${b(`${d.action}(${(d.args || []).join(", ")})`)}` };
    case "bdi.state":
      return { icon: d.enabled ? "play" : "pause", tone: d.enabled ? "ok" : "warn", text: html`Reasoning ${d.enabled ? "resumed" : "paused"}` };
    case "bdi.asl.loaded":
      return d.reloaded
        ? { icon: "refresh", tone: "info", text: html`Program ${b(d.file)} reloaded${d.kept_beliefs ? " (beliefs kept)" : ""}` }
        : { icon: "code", tone: "gray", text: html`Program ${b(d.file)} loaded` };
    case "bdi.step":
      return { icon: "step", tone: "gray", text: d.ran ? html`Step ${b(d.cycle)}` : "Step: no intention could run" };
    case "bdi.plans":
      return { icon: "book", tone: "violet", text: html`Plans changed by ${b(d.event)}${from(d.source)} (${d.plans} plans)` };
    default:
      return null;
  }
}

const FEEDS = [
  ["", "All", null],
  ["goals", "Goals & plans", (e) => /^bdi\.(goal|plan|intention)/.test(e.kind)],
  ["beliefs", "Beliefs", (e) => e.kind.startsWith("bdi.belief")],
  ["actions", "Actions", (e) => e.kind === "bdi.action" && e.data.action !== ".print"],
  ["console", "Console", (e) => e.kind === "bdi.action" && e.data.action === ".print"],
];

function useBdiEvents() {
  const store = useStore();
  return useMemo(() => store.events.filter((e) => e.kind.startsWith("bdi.")), [store.events.length, store.lastId]);
}

// Small pieces

function Source({ source }) {
  if (!source || source === "self") return null;
  return html`<${Badge} tone=${source === "percept" ? "teal" : "info"} mono title="source">${source}<//>`;
}

function State({ enabled }) {
  return enabled
    ? html`<${Badge} tone="ok"><span class="dot ok"></span> reasoning<//>`
    : html`<${Badge} tone="warn"><${Icon} name="pause" size="sm" /> paused<//>`;
}

function Line({ line, onShow }) {
  if (!line) return null;
  return onShow
    ? html`<button class="bdi-line" title="Show in the program" onClick=${(e) => { e.stopPropagation(); onShow(line); }}>line ${line}</button>`
    : html`<span class="bdi-line">line ${line}</span>`;
}

// Beliefs

function Beliefs({ beliefs, events }) {
  const [q, setQ] = useState("");
  const [text, setText] = useState("");
  const fresh = useMemo(() => {
    const limit = Date.now() - 4000;
    const recent = new Set();
    for (let i = events.length - 1; i >= 0 && i > events.length - 300; i--) {
      const e = events[i];
      if (e.kind === "bdi.belief.added" && new Date(e.time).getTime() > limit) recent.add(e.data.belief);
    }
    return recent;
  }, [events.length, beliefs]);
  const groups = useMemo(() => {
    const filter = q.trim().toLowerCase();
    const map = new Map();
    for (const belief of beliefs) {
      if (filter && !belief.text.toLowerCase().includes(filter)) continue;
      const key = `${belief.functor}/${belief.arity}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(belief);
    }
    return [...map];
  }, [beliefs, q]);

  const add = async (e) => {
    e.preventDefault();
    if (!text.trim()) return;
    if (await run(api.post(`${API}/beliefs`, { belief: text }), `Belief ${text} added`)) setText("");
  };
  const remove = (belief) => run(api.post(`${API}/beliefs/remove`, { belief: belief.text }), `Belief ${belief.text} removed`);

  return html`<${Card} title="Beliefs" icon="database" flush actions=${html`<${Badge}>${beliefs.length}<//>`}
      footer=${html`<form class="row" onSubmit=${add}>
        <input class="input mono grow" placeholder="price(apple, 3)" value=${text} onInput=${(e) => setText(e.target.value)} aria-label="New belief" />
        <button class="btn" type="submit" disabled=${!text.trim()}><${Icon} name="plus" size="sm" /> Add belief</button>
      </form>`}>
    ${beliefs.length > 8 && html`<div class="toolbar"><label class="search grow"><${Icon} name="search" size="sm" />
      <input class="input" style="width:100%" placeholder="Search beliefs…" value=${q} onInput=${(e) => setQ(e.target.value)} /></label></div>`}
    ${beliefs.length === 0
      ? html`<${Empty} icon="database" title="No beliefs">The agent believes nothing yet.<//>`
      : html`<div class="scroll" style="max-height:480px">${groups.map(([key, items]) => html`
        <div class="bdi-group" key=${key}>
          <div class="bdi-group-title"><span class="mono">${key}</span><span class="muted">${items.length}</span></div>
          ${items.map((belief) => html`<div class=${`bdi-belief ${fresh.has(belief.text) ? "fresh" : ""}`} key=${belief.text + belief.source}>
            <span class="mono grow ellipsis" title=${belief.text}>${belief.text}</span>
            ${belief.annotations.map((a) => html`<${Badge} mono tone="gray">${a}<//>`)}
            <${Source} source=${belief.source} />
            <button class="btn ghost icon-only sm" title="Remove this belief" onClick=${() => remove(belief)}><${Icon} name="x" size="sm" /></button>
          </div>`)}
        </div>`)}</div>`}
  <//>`;
}

// Goals

function Achieve({ plans }) {
  const [goal, setGoal] = useState("");
  const goals = useMemo(() => {
    const seen = new Set();
    return plans.filter((p) => p.type === "achievement" && p.trigger === "+").map((p) => p.event.slice(2)).filter((g) => !seen.has(g) && seen.add(g));
  }, [plans]);
  const submit = async (e) => {
    e.preventDefault();
    if (!goal.trim()) return;
    if (await run(api.post(`${API}/goals`, { goal }), `Goal !${goal.replace(/^!/, "")} added`)) setGoal("");
  };
  return html`<${Card} title="Achieve a goal" icon="target">
    <form class="row" onSubmit=${submit}>
      <span class="mono muted">!</span>
      <input class="input mono grow" placeholder="buy(apple)" value=${goal} onInput=${(e) => setGoal(e.target.value)} aria-label="Goal" />
      <button class="btn primary" type="submit" disabled=${!goal.trim()}><${Icon} name="send" size="sm" /> Achieve</button>
    </form>
    ${goals.length > 0 && html`<div class="bdi-chips">
      <span class="muted small">The plans of the agent achieve:</span>
      ${goals.slice(0, 16).map((g) => html`<button class="badge outline mono" onClick=${() => setGoal(g)} title="Write this goal (replace its variables with values)">!${g}</button>`)}
    </div>`}
  <//>`;
}

// Intentions

function Frame({ frame, depth, top, onShowLine }) {
  return html`<div class=${`bdi-frame ${top ? "top" : ""}`} style=${`--depth:${Math.min(depth, 3)}`}>
    <div class="row wrap">
      <${Icon} name=${top ? "play" : "chevron"} size="sm" />
      <b class="mono">${frame.event || frame.goal}</b>
      ${frame.plan && html`<span class="muted small">plan ${planName(frame.plan)}</span>`}
      ${frame.waiting && html`<${Badge} tone="warn"><${Icon} name="clock" size="sm" /> ${frame.waiting.event ? `waits for ${frame.waiting.event}` : `waits ${frame.waiting.seconds.toFixed(1)}s`}<//>`}
      <span class="grow"></span>
      <${Line} line=${frame.line} onShow=${onShowLine} />
    </div>
    ${frame.code && top && html`<pre class="bdi-code">${frame.code}</pre>`}
  </div>`;
}

function Stack({ stack, onShowLine }) {
  const [open, setOpen] = useState(false);
  const frames = stack.frames;
  const last = frames.length - 1;
  // a deep stack (e.g. a recursive goal) shows its first and last frames
  const hidden = !open && frames.length > 5 ? [1, last - 2] : null;
  return html`<div class="bdi-stack">
    ${frames.map((frame, depth) => {
      if (hidden && depth >= hidden[0] && depth < hidden[1]) {
        return depth === hidden[0]
          ? html`<button key="more" class="bdi-more" onClick=${() => setOpen(true)}><${Icon} name="layers" size="sm" /> ${hidden[1] - hidden[0]} more frames (${[...new Set(frames.slice(hidden[0], hidden[1]).map((f) => f.event))].join(", ")})</button>`
          : null;
      }
      return html`<${Frame} key=${frame.id || depth} frame=${frame} depth=${hidden && depth >= hidden[1] ? depth - (hidden[1] - hidden[0]) + 1 : depth} top=${depth === last} onShowLine=${onShowLine} />`;
    })}
    ${open && frames.length > 5 && html`<button class="bdi-more" onClick=${() => setOpen(false)}>Show less</button>`}
  </div>`;
}

function Intentions({ intentions, onShowLine }) {
  return html`<${Card} title="Intentions" icon="layers" flush actions=${html`<${Badge} tone=${intentions.length ? "accent" : "gray"}>${intentions.length} active<//>`}>
    ${intentions.length === 0
      ? html`<${Empty} icon="layers" title="No intentions">The agent has nothing to do: it waits for a goal, a belief or a message.<//>`
      : html`<div class="bdi-stacks">${intentions.map((stack, i) => html`<${Stack} key=${i} stack=${stack} onShowLine=${onShowLine} />`)}</div>`}
  <//>`;
}

// The live reasoning

function Reasoning({ events, onShowLine }) {
  const [feed, setFeed] = useState("");
  const [selected, setSelected] = useState(null);
  const filter = FEEDS.find(([value]) => value === feed)[2];
  const shown = useMemo(() => {
    const list = filter ? events.filter(filter) : events;
    return list.slice(-200).reverse();
  }, [events.length, feed, events[events.length - 1]]);
  return html`<${Card} title="Reasoning" icon="activity" flush
      actions=${html`<div class="segmented">${FEEDS.map(([value, label]) => html`<button class=${feed === value ? "active" : ""} onClick=${() => setFeed(value)}>${label}</button>`)}</div>`}>
    ${shown.length === 0
      ? html`<${Empty} icon="activity" title="Nothing yet">The goals, plans, beliefs and actions of the agent will appear here as they happen.<//>`
      : html`<div class=${`scroll ${feed === "console" ? "bdi-console" : ""}`} style="max-height:460px">${shown.map((e) => html`<${EventRow} key=${e.id} event=${e} onClick=${setSelected} />`)}</div>`}
    ${selected && html`<${EventDetail} event=${selected} onClose=${() => setSelected(null)} />`}
  <//>`;
}

// The trace: a tree of intentions with what each one did

function buildTrace(events) {
  const nodes = new Map();
  const node = (id) => {
    if (!nodes.has(id)) nodes.set(id, { id, event: null, plan: null, parent: null, status: "running", start: null, end: null, items: [], first: Infinity });
    return nodes.get(id);
  };
  const top = [];
  for (const e of events) {
    const d = e.data || {};
    switch (e.kind) {
      case "bdi.plan.selected": {
        const n = node(d.intention);
        Object.assign(n, { event: d.event, plan: d.plan, context: d.context, parent: d.parent, start: e.time, first: Math.min(n.first, e.id) });
        if (d.parent && d.parent !== d.intention) node(d.parent).items.push({ child: n, id: e.id });
        else top.push({ child: n, id: e.id });
        break;
      }
      case "bdi.intention.finished":
      case "bdi.intention.failed": {
        const n = node(d.intention);
        n.status = e.kind.endsWith("failed") ? "failed" : "finished";
        n.end = e.time;
        if (!n.event) n.event = d.event;
        if (!n.plan) n.plan = d.plan;
        if (e.kind.endsWith("failed")) n.items.push({ event: e, id: e.id });
        break;
      }
      case "bdi.action":
        if (d.intention) node(d.intention).items.push({ event: e, id: e.id });
        else top.push({ event: e, id: e.id });
        break;
      case "bdi.belief.added":
      case "bdi.belief.removed":
      case "bdi.goal.failed":
        if (d.parent) node(d.parent).items.push({ event: e, id: e.id });
        else top.push({ event: e, id: e.id });
        break;
      default:
        break;
    }
  }
  // intentions whose start is not in the events kept (e.g. initial goals)
  for (const n of nodes.values()) {
    if (n.first === Infinity && !(n.parent && nodes.has(n.parent))) {
      n.first = n.items.length ? n.items[0].id : 0;
      top.push({ child: n, id: n.first });
    }
  }
  top.sort((a, c) => a.id - c.id);
  // a goal that ends by calling itself again (a loop) is shown as a sequence, not nested
  const flat = [];
  for (const item of top) {
    if (!item.child) {
      flat.push(item);
      continue;
    }
    let n = item.child;
    while (n) {
      flat.push({ child: n, id: n.first === Infinity ? item.id : n.first });
      const tail = n.items[n.items.length - 1];
      // (an intention whose start was forgotten has no event: it continues the loop)
      const next = tail && tail.child && (!n.event || functor(tail.child.event) === functor(n.event)) ? tail.child : null;
      if (next) {
        n.items = n.items.slice(0, -1);
        n.loops = true;
      }
      n = next;
    }
  }
  flat.sort((a, c) => a.id - c.id);
  return flat;
}

function functor(event) {
  const match = /^[+-][!?]?([\w.]+)/.exec(event || "");
  return match ? match[1] : null;
}

function seconds(start, end) {
  if (!start || !end) return null;
  const s = (new Date(end) - new Date(start)) / 1000;
  return s < 1 ? `${Math.round(s * 1000)} ms` : `${s.toFixed(1)} s`;
}

const STATUS = {
  running: ["play", "accent", "running"],
  finished: ["check", "ok", "finished"],
  failed: ["skull", "danger", "failed"],
};

function TraceNode({ node, open: initiallyOpen, onShowLine, onSelect }) {
  const [open, setOpen] = useState(initiallyOpen);
  const [icon, tone, label] = STATUS[node.status];
  const children = node.items.filter((item) => item.child).length;
  return html`<div class=${`bdi-node ${node.status}`}>
    <div class="bdi-node-head" onClick=${() => setOpen(!open)}>
      <span class=${`bdi-caret ${open ? "open" : ""}`}><${Icon} name="chevron" size="sm" /></span>
      <span class=${`chip tone-${tone}`} title=${label}><${Icon} name=${icon} size="sm" /></span>
      <b class="mono">${node.event || `intention #${node.id}`}</b>
      ${node.plan && html`<span class="muted small">plan ${planName(node.plan)}</span>`}
      <span class="grow"></span>
      ${children > 0 && html`<span class="muted small">${children} subgoal${children > 1 ? "s" : ""}</span>`}
      ${node.loops && html`<span class="muted small" title="It ends by pursuing the same goal again">↻ again</span>`}
      ${seconds(node.start, node.end) && html`<span class="muted small">${seconds(node.start, node.end)}</span>`}
      ${node.start && html`<span class="muted small" title=${dateTime(node.start)}>${clock(node.start, false)}</span>`}
      <${Line} line=${node.plan && node.plan.line} onShow=${onShowLine} />
    </div>
    ${open && html`<div class="bdi-node-body">
      ${node.context && node.context !== "true" && html`<div class="small muted">context: <span class="mono">${node.context}</span></div>`}
      ${node.items.length === 0 && html`<div class="small muted">Nothing traced yet.</div>`}
      ${node.items.map((item) => item.child
        ? html`<${TraceNode} key=${item.id} node=${item.child} open=${item.child.status !== "finished"} onShowLine=${onShowLine} onSelect=${onSelect} />`
        : html`<${EventRow} key=${item.id} event=${item.event} onClick=${onSelect} />`)}
    </div>`}
  </div>`;
}

function Trace({ events, onShowLine }) {
  const [selected, setSelected] = useState(null);
  const top = useMemo(() => buildTrace(events).slice(-80).reverse(), [events.length, events[events.length - 1]]);
  return html`<${Card} title="Trace of the reasoning" icon="sequence" flush
      actions=${html`<a class="btn sm" href="/spade/api/events/export?kind=bdi" title="Download the trace as JSON lines"><${Icon} name="download" size="sm" /> Export</a>`}>
    <div class="small muted" style="padding:10px 18px 0">Each intention, newest first, with the plan that the agent chose for it and what it did: its subgoals, actions and belief changes.</div>
    ${top.length === 0
      ? html`<${Empty} icon="sequence" title="No reasoning traced">The intentions of the agent will appear here.<//>`
      : html`<div class="bdi-trace">${top.map((item, i) => item.child
        ? html`<${TraceNode} key=${item.id} node=${item.child} open=${i < 3} onShowLine=${onShowLine} onSelect=${setSelected} />`
        : html`<${EventRow} key=${item.id} event=${item.event} onClick=${setSelected} />`)}</div>`}
    ${selected && html`<${EventDetail} event=${selected} onClose=${() => setSelected(null)} />`}
  <//>`;
}

// Plans

function Plans({ plans, onShowLine }) {
  const [selected, setSelected] = useState(null);
  const [q, setQ] = useState("");
  const shown = plans.filter((p) => !q || `${p.label || ""} ${p.event} ${p.context} ${p.body}`.toLowerCase().includes(q.toLowerCase()));
  return html`<${Card} title="Plan library" icon="book" flush actions=${html`<${Badge}>${plans.length}<//>`}>
    <div class="toolbar"><label class="search"><${Icon} name="search" size="sm" />
      <input class="input" placeholder="Search plans…" value=${q} onInput=${(e) => setQ(e.target.value)} /></label></div>
    ${shown.length === 0
      ? html`<${Empty} icon="book" title="No plans" />`
      : html`<div style="overflow-x:auto"><table class="table">
        <thead><tr><th>#</th><th>Event</th><th>Context</th><th>Body</th><th>Used</th><th>Line</th></tr></thead>
        <tbody>${shown.map((p) => html`<tr class="clickable" key=${p.id} onClick=${() => setSelected(p)}>
          <td class="muted">${p.id}</td>
          <td class="nowrap">${p.label && html`<${Badge} tone="violet" mono>@${p.label}<//> `}<b class="mono">${p.event}</b></td>
          <td class="mono small muted bdi-cell">${p.context}</td>
          <td class="mono small bdi-cell">${p.body}</td>
          <td>${p.uses ? html`<${Badge} tone="accent">${p.uses}<//>` : html`<span class="muted">0</span>`}</td>
          <td><${Line} line=${p.line} onShow=${onShowLine} /></td>
        </tr>`)}</tbody></table></div>`}
    ${selected && html`<${Drawer} title=${html`Plan ${planName(selected)}`} onClose=${() => setSelected(null)}
        footer=${selected.line && html`<button class="btn" onClick=${() => { setSelected(null); onShowLine(selected.line); }}><${Icon} name="code" size="sm" /> Show in the program</button>`}>
      <${KeyValues} items=${[
        ["Event", html`<span class="mono">${selected.event}</span>`],
        ["Label", selected.label ? html`<span class="mono">@${selected.label}</span>` : html`<span class="muted">none</span>`],
        ["Context", html`<span class="mono">${selected.context}</span>`],
        ["Used", `${selected.uses} time(s)`],
        ["Line", selected.line || html`<span class="muted">unknown (told by another agent)</span>`],
      ]} />
      <div><div class="section-title">Source</div><pre class="code">${selected.source || `${selected.event} : ${selected.context} <- ${selected.body}.`}</pre></div>
    <//>`}
  <//>`;
}

// The program, with the lines that the intentions run

const TOKENS = /(\/\/.*$)|("(?:[^"\\]|\\.)*")|(^\s*@\w+)|(^\s*[+-][!?^]?)|(\.[a-z]\w*)|(\b[A-Z_]\w*\b)|(<-|:-|:)/g;

function highlight(line) {
  const parts = [];
  let last = 0;
  for (const match of line.matchAll(TOKENS)) {
    if (match.index > last) parts.push(line.slice(last, match.index));
    const [text, comment, string, label, trigger, action, variable, operator] = match;
    const cls = comment ? "c" : string ? "s" : label ? "l" : trigger ? "t" : action ? "a" : variable ? "v" : operator ? "o" : "";
    parts.push(html`<span class=${`tk-${cls}`}>${text}</span>`);
    last = match.index + text.length;
  }
  if (last < line.length) parts.push(line.slice(last));
  return parts;
}

function Program({ state, events, focus, problems, onReload }) {
  const source = useResource(`${API}/source`, ["bdi.asl.loaded"]);
  const [keep, setKeep] = useState(true);
  const errors = useMemo(() => {
    const lines = new Map();
    for (const problem of (problems && problems.list) || []) if (problem.line) lines.set(problem.line, [...(lines.get(problem.line) || []), problem]);
    return lines;
  }, [problems]);
  const ref = useRef(null);
  const active = useMemo(() => {
    const lines = new Set();
    for (const stack of state.intentions) for (const frame of stack.frames) if (frame.line) lines.add(frame.line);
    return lines;
  }, [state.intentions]);
  const heat = useMemo(() => {
    const counts = new Map();
    for (const e of events.slice(-400)) {
      const line = e.data && e.data.line;
      if (line) counts.set(line, (counts.get(line) || 0) + 1);
    }
    return counts;
  }, [events.length]);
  const heads = useMemo(() => new Map(state.plans.filter((p) => p.line).map((p) => [p.line, p])), [state.plans]);
  const max = Math.max(1, ...heat.values());
  useEffect(() => {
    if (!focus || !ref.current) return;
    const row = ref.current.querySelector(`[data-line="${focus.line}"]`);
    if (row) row.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focus, source.data]);
  useEffect(() => {
    const first = ((problems && problems.list) || []).find((problem) => problem.line);
    const row = first && ref.current && ref.current.querySelector(`[data-line="${first.line}"]`);
    if (row) row.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [problems]);

  if (source.error) return html`<${ErrorBox} error=${source.error} />`;
  if (!source.data) return html`<div class="card"><${Loading} rows=${8} /></div>`;
  if (!source.data.source) return html`<${Empty} icon="code" title="No program">The agent has no AgentSpeak program.<//>`;
  // with errors, the file that has them (the agent still runs the program it had)
  const broken = Boolean(problems && problems.source);
  const text = broken ? problems.source : source.data.source;
  const lines = text.replace(/\n$/, "").split("\n");
  return html`<${Card} title=${html`<span class="mono" title=${source.data.file}>${source.data.file.split(/[\\/]/).pop()}</span>`} icon="code" flush
      actions=${html`${!broken && html`<span class="small muted bdi-legend"><span class="sw active"></span> running now <span class="sw hot"></span> recent activity</span>`}
        <label class="small check" title="Keep what the agent believes now; without it, the agent starts again from the beliefs of the program"><input type="checkbox" checked=${keep} onChange=${(e) => setKeep(e.target.checked)} /> keep beliefs</label>
        <button class="btn sm" onClick=${() => onReload(keep)} title="Load the program again from its file"><${Icon} name="refresh" size="sm" /> Reload</button>`}>
    ${problems && html`<div class="bdi-problems">
      <strong><${Icon} name="alert" size="sm" /> The file has errors: the agent goes on with the program it had. Below, the file with the errors.</strong>
      <ul>${problems.list.map((problem) => html`<li class=${problem.level}>${problem.line ? html`<span class="mono">line ${problem.line}${problem.column ? `:${problem.column}` : ""}</span> ` : ""}${problem.message}</li>`)}</ul>
    </div>`}
    <div class="bdi-program scroll" ref=${ref}>
      ${lines.map((text, i) => {
        const n = i + 1;
        // the marks of the running program do not apply to the file with errors
        const plan = broken ? null : heads.get(n);
        const level = !broken && heat.get(n) ? Math.ceil((heat.get(n) / max) * 4) : 0;
        const lineErrors = errors.get(n);
        return html`<div key=${n} data-line=${n} class=${`bdi-src ${!broken && active.has(n) ? "active" : ""} ${focus && focus.line === n ? "focus" : ""} ${level ? `hot hot-${level}` : ""} ${lineErrors ? "error" : ""}`}
            title=${lineErrors ? lineErrors.map((problem) => problem.message).join("\n") : undefined}>
          <span class="n">${n}</span><code>${highlight(text)}</code>
          ${plan && plan.uses > 0 && html`<span class="uses" title="Times this plan was chosen">${plan.uses}×</span>`}
        </div>`;
      })}
    </div>
  <//>`;
}

// The page

const TABS = [
  ["mind", "Mental state", "brain"],
  ["trace", "Trace", "sequence"],
  ["plans", "Plans", "book"],
  ["program", "Program", "code"],
];

export function Page() {
  const state = useResource(API, ["bdi"], 3000);
  const events = useBdiEvents();
  const [tab, setTabState] = useState(getQuery().tab || "mind");
  const [focus, setFocus] = useState(null);
  const [problems, setProblems] = useState(null);
  const setTab = (value) => {
    setTabState(value);
    setQuery({ tab: value === "mind" ? "" : value });
  };
  const showLine = (line) => {
    setFocus({ line, at: Date.now() });
    setTab("program");
  };

  if (state.error && !state.data) return html`<${ErrorBox} error=${state.error} />`;
  if (!state.data) return html`<div class="card"><${Loading} rows=${5} /></div>`;
  const s = state.data;
  const counts = s.counts || {};
  const pause = () => run(api.post(`${API}/${s.enabled ? "pause" : "resume"}`), s.enabled ? "Reasoning paused" : "Reasoning resumed").then(state.reload);
  const step = () => run(api.post(`${API}/step`)).then((result) => {
    if (result && !result.ran) toast("No intention could run a step", "info");
    state.reload();
  });
  const reload = async (keepBeliefs) => {
    try {
      await api.post(`${API}/reload`, { keep_beliefs: keepBeliefs });
      setProblems(null);
      toast("Program reloaded");
      state.reload();
    } catch (error) {
      const found = error.data && error.data.problems;
      setProblems(found && found.length ? { list: found, source: error.data.source } : null);
      if (found && found.length) setTab("program");
      toast(error.message || String(error), "error");
    }
  };
  const failed = (counts["bdi.intention.failed"] || 0) + (counts["bdi.goal.failed"] || 0);

  return html`<div class="stack fade-in">
    <section class="card hero">
      <span class="bdi-avatar"><${Icon} name="brain" /></span>
      <div class="grow">
        <div class="row wrap"><h2>AgentSpeak reasoning</h2><${State} enabled=${s.enabled} />${!s.traced && html`<${Badge} tone="warn" title="The reasoning is not traced">no trace<//>`}</div>
        <div class="meta">
          <span title=${s.asl.file || ""}><${Icon} name="code" size="sm" /> <span class="mono">${s.asl.file ? s.asl.file.split(/[\\/]/).pop() : "no program"}</span></span>
          <span><${Icon} name="zap" size="sm" /> ${(s.actions || []).length} internal actions</span>
          ${s.rules.length > 0 && html`<span><${Icon} name="list" size="sm" /> ${s.rules.length} rules</span>`}
        </div>
      </div>
      ${!s.enabled && s.asl.file && html`<button class="btn" onClick=${step} title="Run one reasoning cycle"><${Icon} name="step" size="sm" /> Step</button>`}
      ${s.asl.file && html`<button class="btn" onClick=${() => reload(true)} title="Load the program again from its file, keeping the beliefs"><${Icon} name="refresh" size="sm" /> Reload</button>`}
      <button class=${`btn ${s.enabled ? "" : "primary"}`} onClick=${pause}><${Icon} name=${s.enabled ? "pause" : "play"} size="sm" /> ${s.enabled ? "Pause" : "Resume"}</button>
    </section>
    <div class="grid stats">
      <${Stat} label="Beliefs" value=${s.beliefs.length} icon="database" tone="teal" hint=${`${counts["bdi.belief.added"] || 0} added, ${counts["bdi.belief.removed"] || 0} removed`} />
      <${Stat} label="Intentions" value=${s.intentions.length} icon="layers" tone="accent" hint="active now" />
      <${Stat} label="Plans" value=${s.plans.length} icon="book" tone="violet" hint=${`${counts["bdi.plan.selected"] || 0} chosen`} />
      <${Stat} label="Finished" value=${counts["bdi.intention.finished"] || 0} icon="check" tone="ok" hint="intentions" />
      <${Stat} label="Failed" value=${failed} icon="alert" tone=${failed ? "danger" : "gray"} hint="goals and intentions" />
      <${Stat} label="Cycles" value=${s.cycles} icon="activity" tone="gray" hint="reasoning steps" />
    </div>
    <section class="card">
      <div class="tabs">${TABS.map(([value, label, icon]) => html`<button class=${tab === value ? "active" : ""} onClick=${() => setTab(value)}><${Icon} name=${icon} /> ${label}</button>`)}</div>
    </section>
    ${tab === "mind" && html`<div class="grid main-side">
      <div class="stack">
        <${Intentions} intentions=${s.intentions} onShowLine=${showLine} />
        <${Reasoning} events=${events} onShowLine=${showLine} />
      </div>
      <div class="stack">
        <${Beliefs} beliefs=${s.beliefs} events=${events} />
        <${Achieve} plans=${s.plans} />
      </div>
    </div>`}
    ${tab === "trace" && html`<${Trace} events=${events} onShowLine=${showLine} />`}
    ${tab === "plans" && html`<${Plans} plans=${s.plans} onShowLine=${showLine} />`}
    ${tab === "program" && html`<${Program} state=${s} events=${events} focus=${focus} problems=${problems} onReload=${reload} />`}
  </div>`;
}

// The panels in the pages of SPADE

function Summary({ compact }) {
  const state = useResource(API, ["bdi"], 5000);
  const events = useBdiEvents();
  if (!state.data) return null;
  const s = state.data;
  const prints = events.filter((e) => e.kind === "bdi.action" && e.data.action === ".print").slice(-3).reverse();
  return html`<${Card} title="BDI mind" icon="brain"
      actions=${html`<${State} enabled=${s.enabled} /><a class="btn sm" href=${PAGE}>Open inspector</a>`}>
    <div class="bdi-summary">
      <div><b>${s.beliefs.length}</b><span class="muted small">beliefs</span></div>
      <div><b>${s.intentions.length}</b><span class="muted small">intentions</span></div>
      <div><b>${s.plans.length}</b><span class="muted small">plans</span></div>
      <div><b>${s.cycles}</b><span class="muted small">cycles</span></div>
    </div>
    ${s.intentions.length > 0 && html`<div class="small" style="margin-top:12px"><span class="muted">Working on</span> ${s.intentions.slice(0, 4).map((stack) => html`<${Badge} tone="accent" mono>${stack.frames[stack.frames.length - 1].event || "?"}<//> `)}</div>`}
    ${!compact && prints.length > 0 && html`<div class="bdi-console small" style="margin-top:10px">${prints.map((e) => html`<div class="mono">${e.data.text}</div>`)}</div>`}
  <//>`;
}

export function setup(spade) {
  STATIC = spade.extension.module.replace(/\/[^/]*$/, "");
  if (!document.querySelector("link[data-bdi]")) {
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = `${STATIC}/bdi.css${spade.extension.module.includes("?") ? spade.extension.module.slice(spade.extension.module.indexOf("?")) : ""}`;
    link.dataset.bdi = "";
    document.head.appendChild(link);
  }
  spade.registerEventKind("bdi.", describe);
  spade.registerBehaviourPanel((behaviour) => behaviour.class === "BDIBehaviour", () => html`<${Summary} />`);
  spade.registerDashboardCard(() => html`<${Summary} compact />`);
}
