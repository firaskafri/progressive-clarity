/** Check search metadata, entity identity, agent extraction, and serving contracts. */
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const root = path.resolve(__dirname, "..");
const read = (name) => fs.readFileSync(path.join(root, name), "utf8");
const html = read("index.html");
const markdown = read("index.md");
const agentIndex = read("llms.txt");
const ledger = JSON.parse(read("downloads/artifacts-v2.json"));
const base = "https://firaskafri.com/progressive-clarity/";
const graph = JSON.parse(
  html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/u)[1],
)["@graph"];
const page = graph.find((node) => node["@type"] === "WebPage");
const project = graph.find((node) => node["@type"] === "CreativeWork");
const breadcrumb = graph.find((node) => node["@type"] === "BreadcrumbList");
const attributes = (tag) =>
  Object.fromEntries(
    [...tag.matchAll(/([\w:-]+)="([^"]*)"/gu)].map((match) => [
      match[1],
      match[2],
    ]),
  );
const meta = [...html.matchAll(/<meta\b[^>]*>/gu)].map((match) =>
  attributes(match[0]),
);
const title = html.match(/<title>([^<]+)<\/title>/u)[1];
const description = meta.find((tag) => tag.name === "description").content;
assert.ok(title.length <= 65 && /AI skill/u.test(title));
assert.ok(description.length >= 80 && description.length <= 170);
assert.equal(page.name, title);
assert.equal(page.description, description);
assert.equal(page.url, base);
assert.equal(page.mainEntity["@id"], project["@id"]);
assert.equal(project.mainEntityOfPage["@id"], page["@id"]);
assert.equal(project.subjectOf.url, `${base}index.md`);
assert.equal(project.version, ledger.protocol_version);
assert.equal(page.breadcrumb["@id"], breadcrumb["@id"]);
assert.deepEqual(
  breadcrumb.itemListElement.map(({ position, item }) => [position, item]),
  [
    [1, "https://firaskafri.com/"],
    [2, base],
  ],
);
assert.equal(new Set(graph.map((node) => node["@id"])).size, graph.length);
assert.doesNotMatch(JSON.stringify(graph), /aggregateRating|reviewCount/u);
assert.match(
  meta.find((tag) => tag.name === "robots").content,
  /^index,follow,/u,
);
assert.doesNotMatch(html, /data-nosnippet|name="keywords"/u);
const links = [...html.matchAll(/<link\b[^>]*>/gu)].map((match) =>
  attributes(match[0]),
);
for (const [rel, type, suffix] of [
  ["alternate", "text/markdown", "index.md"],
  ["describedby", "text/plain", "llms.txt"],
  ["alternate", "application/json", "downloads/artifacts-v2.json"],
]) {
  assert.ok(
    links.some(
      (link) =>
        link.rel === rel && link.type === type && link.href === base + suffix,
    ),
  );
}
for (const text of [
  "The answer first.",
  "At a glance",
  "In context",
  "At depth",
  "485 GB",
  "96-hour TTL",
  "50 bps total",
  "It can't guarantee activation",
]) {
  assert.ok(markdown.includes(text), `Markdown is missing: ${text}`);
}
assert.match(markdown, /downloading a ZIP does not install it/iu);
assert.match(markdown, /written examples, not live AI output/iu);
assert.match(markdown, /\.cursor\/skills\//u);
assert.doesNotMatch(markdown, /<script|data-copy-target|Copy quick question/u);
assert.ok(agentIndex.startsWith("# Progressive Clarity\n\n> "));
const current = ledger.releases.find(
  (release) => release.version === ledger.current_package_version,
);
assert.ok(agentIndex.includes(current.source_revision));
assert.ok(
  agentIndex.includes(`download package ${ledger.current_package_version}`),
);
for (const target of ["index.md", "llms.txt", "downloads/artifacts-v2.json"]) {
  assert.ok(
    html.includes(`href="./${target}"`),
    `Missing visible resource link: ${target}`,
  );
}
const component = path.resolve(
  root,
  "../../infra/personal-vm/components/progressive-clarity",
);
if (fs.existsSync(component)) {
  const dockerfile = fs.readFileSync(
    path.join(component, "Dockerfile"),
    "utf8",
  );
  const allowlist = fs.readFileSync(
    path.join(component, "Dockerfile.dockerignore"),
    "utf8",
  );
  const caddy = fs.readFileSync(path.join(component, "Caddyfile"), "utf8");
  for (const file of ["copy.js", "index.md", "llms.txt"]) {
    assert.ok(dockerfile.includes(`personal-blog/progressive-clarity/${file}`));
    assert.ok(allowlist.includes(`!personal-blog/progressive-clarity/${file}`));
    assert.ok(caddy.includes(`/progressive-clarity/${file}`));
  }
  for (const directory of ["privacy", "terms"])
    assert.ok(
      allowlist.includes(`!personal-blog/progressive-clarity/${directory}/**`),
    );
  assert.match(caddy, /text\/markdown; charset=utf-8/u);
  assert.match(caddy, /rel=\\"canonical\\"/u);
}
console.log("SEO and agent-resource contract checks passed.");
