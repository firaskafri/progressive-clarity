/**
 * Name: Progressive Clarity product-page verification
 * Description: Checks the visitor journey, progressively enhanced controls,
 *   synchronized package metadata, owned public assets, and archive integrity.
 * Assumptions: Artifact synchronization and social-card rendering have completed;
 *   all demo content remains readable without the optional interaction script.
 * Expectations: The unversioned hero, synchronized release metadata, three
 *   Focused-Full-Focused perspectives, four install paths, three advanced
 *   examples, and claims agree.
 */
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const PROTOCOL_VERSION = "0.5";
const PACKAGE_VERSION = "0.5.1";
const EXPECTED_ARTIFACT_IDS = [
  "chatgpt-plugin",
  "claude-free-skill",
  "claude-plugin",
  "cursor-skill",
];
const EXPECTED_PLATFORM_LABELS = {
  "chatgpt-plugin": "Package 0.5.1",
  "claude-free-skill": "Package 0.5.1",
  "claude-plugin": "Available 0.5.1",
  "cursor-skill": "Package 0.5.1",
};
const EXPECTED_PERSPECTIVES = ["everyday", "developer", "crypto-broker"];
const EXPECTED_RELEASES = [
  "0.3.1",
  "0.3.2",
  "0.4.0",
  "0.4.1",
  "0.4.2",
  "0.4.3",
  "0.4.4",
  "0.5.0",
  PACKAGE_VERSION,
];
const pageRoot = path.resolve(__dirname, "..");
const markup = fs.readFileSync(path.join(pageRoot, "index.html"), "utf8");
const styles = fs.readFileSync(path.join(pageRoot, "styles.css"), "utf8");
const privacyMarkup = fs.readFileSync(
  path.join(pageRoot, "privacy", "index.html"),
  "utf8",
);
const termsMarkup = fs.readFileSync(
  path.join(pageRoot, "terms", "index.html"),
  "utf8",
);
const demoScriptPath = path.join(pageRoot, "demo.js");
const demoScript = fs.readFileSync(demoScriptPath, "utf8");
const compiledDemoScript = new vm.Script(demoScript, {
  filename: demoScriptPath,
});
const socialCardSource = fs.readFileSync(
  path.join(pageRoot, "assets", "progressive-clarity-social-card.svg"),
  "utf8",
);
const socialCardManifest = readJson(
  path.join(
    pageRoot,
    "assets",
    "progressive-clarity-social-card.manifest.json",
  ),
);
const compatibilityManifest = readJson(
  path.join(pageRoot, "downloads", "artifacts.json"),
);
const releaseLedger = readJson(
  path.join(pageRoot, "downloads", "artifacts-v2.json"),
);

function parseJson(source, label) {
  try {
    return JSON.parse(source);
  } catch (error) {
    throw new Error(`${label} is not valid JSON.`, { cause: error });
  }
}

function readJson(filePath) {
  return parseJson(fs.readFileSync(filePath, "utf8"), filePath);
}

function isRecord(value) {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function recordArray(value, label) {
  assert.ok(Array.isArray(value), `${label} must be an array`);
  for (const [index, item] of value.entries()) {
    assert.equal(isRecord(item), true, `${label}[${index}] must be an object`);
  }
  return value;
}

function indexByUniqueString(records, field, label) {
  const index = new Map();
  for (const [position, record] of records.entries()) {
    const key = record[field];
    assert.equal(
      typeof key,
      "string",
      `${label}[${position}].${field} must be a string`,
    );
    assert.equal(
      index.has(key),
      false,
      `${label} contains duplicate ${field}: ${key}`,
    );
    index.set(key, record);
  }
  return index;
}

function capture(source, pattern, label) {
  const match = source.match(pattern);
  assert.ok(match, `Missing ${label}`);
  return match[1];
}

function stripHtmlComments(source) {
  return source.replace(/<!--[\s\S]*?-->/gu, "");
}

function elements(source, tagName) {
  return [
    ...source.matchAll(
      new RegExp(`<${tagName}\\b[^>]*>([\\s\\S]*?)</${tagName}>`, "giu"),
    ),
  ].map((match) => ({
    openingTag: match[0].slice(0, match[0].indexOf(">") + 1),
    content: match[1],
  }));
}

function attributeValue(openingTag, name) {
  return openingTag.match(new RegExp(`\\b${name}="([^"]*)"`, "iu"))?.[1];
}

function hasClass(openingTag, className) {
  return (
    attributeValue(openingTag, "class")?.split(/\s+/u).includes(className) ??
    false
  );
}

function elementByClass(source, tagName, className, label) {
  const element = elements(source, tagName).find((candidate) =>
    hasClass(candidate.openingTag, className),
  );
  assert.ok(element, `Missing ${label}`);
  return element.content;
}

function visibleText(fragment) {
  return stripHtmlComments(fragment)
    .replace(/<script\b[\s\S]*?<\/script>/giu, " ")
    .replace(/<style\b[\s\S]*?<\/style>/giu, " ")
    .replace(/<[^>]+>/g, " ")
    .replaceAll("&amp;", "&")
    .replaceAll("&lt;", "<")
    .replaceAll("&gt;", ">")
    .replaceAll("&rarr;", "→")
    .replaceAll("&uarr;", "↑")
    .replaceAll("&darr;", "↓")
    .replace(/\s+/g, " ")
    .trim();
}

function countedProseTokens(text) {
  return text
    .trim()
    .split(/\s+/u)
    .filter((token) => /[A-Za-z0-9]/u.test(token)).length;
}

function fileSha256(filePath) {
  return crypto
    .createHash("sha256")
    .update(fs.readFileSync(filePath))
    .digest("hex");
}

function regularFileStats(filePath, label) {
  let stats;
  try {
    stats = fs.lstatSync(filePath);
  } catch (error) {
    throw new Error(`Unable to inspect ${label}: ${filePath}`, {
      cause: error,
    });
  }
  assert.equal(stats.isSymbolicLink(), false, `${label} must not be a symlink`);
  assert.equal(stats.isFile(), true, `${label} must be a regular file`);
  return stats;
}

function downloadPath(filename, label) {
  assert.equal(typeof filename, "string", `${label} must be a string`);
  assert.equal(
    path.basename(filename),
    filename,
    `${label} must be a basename`,
  );
  return path.join(pageRoot, "downloads", filename);
}

function machineSize(bytes) {
  return `${bytes.toLocaleString("en-US")} bytes`;
}

function createMockElement({ id = "", attributes = {} } = {}) {
  const attributeValues = new Map(Object.entries(attributes));
  const classNames = new Set();
  const listeners = new Map();
  const element = {
    id,
    hidden: false,
    tabIndex: 0,
    ownerDocument: null,
    classList: {
      add: (...tokens) => tokens.forEach((token) => classNames.add(token)),
      remove: (...tokens) =>
        tokens.forEach((token) => classNames.delete(token)),
      contains: (token) => classNames.has(token),
    },
    setAttribute(name, value) {
      attributeValues.set(name, String(value));
    },
    getAttribute(name) {
      return attributeValues.get(name) ?? null;
    },
    addEventListener(type, listener) {
      const handlers = listeners.get(type) ?? [];
      handlers.push(listener);
      listeners.set(type, handlers);
    },
    dispatch(type, properties = {}) {
      const event = {
        defaultPrevented: false,
        target: element,
        currentTarget: element,
        ...properties,
        preventDefault() {
          this.defaultPrevented = true;
        },
      };
      const handlers = listeners.get(type) ?? [];
      for (const listener of handlers) {
        listener(event);
      }
      return event;
    },
    focus() {
      element.ownerDocument.activeElement = element;
    },
  };
  return element;
}

function createPerspectiveDemoFixture(perspectives) {
  const headings = perspectives.map((perspective) =>
    createMockElement({ id: `perspective-heading-${perspective}` }),
  );
  const panels = perspectives.map((perspective, index) => {
    const panel = createMockElement({
      id: `perspective-${perspective}`,
      attributes: {
        "aria-labelledby": `perspective-heading-${perspective}`,
      },
    });
    panel.contains = (element) => element === headings[index];
    return panel;
  });
  const tabs = perspectives.map((perspective) =>
    createMockElement({
      id: `perspective-tab-${perspective}`,
      attributes: { href: `#perspective-${perspective}` },
    }),
  );
  const tablist = createMockElement();
  tablist.querySelectorAll = (selector) =>
    selector === "[data-perspective-tab]" ? tabs : [];

  const demo = createMockElement();
  demo.querySelector = (selector) =>
    selector === "[data-perspective-tabs]" ? tablist : null;
  demo.contains = (element) => panels.includes(element);

  const elementsById = new Map(
    [...panels, ...headings].map((element) => [element.id, element]),
  );
  const document = {
    activeElement: null,
    querySelector: (selector) =>
      selector === "[data-perspective-demo]" ? demo : null,
    getElementById: (id) => elementsById.get(id) ?? null,
  };
  for (const element of [demo, tablist, ...tabs, ...panels, ...headings]) {
    element.ownerDocument = document;
  }

  return { demo, document, headings, panels, tablist, tabs };
}

/**
 * Name: Product identity, navigation, and page order
 * Description: Checks product-owned chrome, author attribution, unique anchors,
 *   and the visitor journey.
 * Assumptions: Product navigation stays within the project while the footer
 *   provides the route back to the author's personal site.
 * Expectations: One H1 leads an unversioned hero, the visible header contains
 *   no personal identity, and the footer provides author attribution.
 */
assert.equal((markup.match(/<h1(?:\s[^>]*)?>/gu) ?? []).length, 1);
assert.match(
  markup,
  /<h1 id="hero-title">\s*The answer first\.<br \/>Not the long way around\.\s*<\/h1>/u,
);
assert.doesNotMatch(markup, /\bclass="version-label"/u);
assert.match(markup, /<a class="skip-link" href="#main-content">/u);
const uncommentedMarkup = stripHtmlComments(markup);
const pageHeader = elementByClass(
  uncommentedMarkup,
  "header",
  "site-header",
  "site header",
);
const pageFooter = elementByClass(
  uncommentedMarkup,
  "footer",
  "site-footer",
  "site footer",
);
const projectBrand = elements(pageHeader, "a").find((anchor) =>
  hasClass(anchor.openingTag, "project-brand"),
);
assert.ok(projectBrand, "Missing project brand link");
assert.equal(
  attributeValue(projectBrand.openingTag, "href"),
  "/progressive-clarity/",
);
assert.equal(
  attributeValue(projectBrand.openingTag, "aria-label"),
  "Progressive Clarity home",
);
assert.doesNotMatch(visibleText(pageHeader), /Firas Kafri/u);
const authorLink = elements(pageFooter, "a").find((anchor) =>
  attributeValue(anchor.openingTag, "rel")?.split(/\s+/u).includes("author"),
);
assert.ok(authorLink, "Missing footer author link");
assert.equal(attributeValue(authorLink.openingTag, "href"), "/");
assert.equal(visibleText(authorLink.content), "Firas Kafri");
for (const href of [
  "/progressive-clarity/privacy/",
  "/progressive-clarity/terms/",
  "/contact/",
]) {
  assert.match(pageFooter, new RegExp(`href="${href}"`, "u"));
}
assert.match(
  markup,
  /<nav class="site-nav" aria-label="Page navigation">[\s\S]*?href="#install"[\s\S]*?href="#examples"/u,
);

/**
 * Name: Publication policy pages
 * Description: Checks stable privacy, terms, and support destinations required
 *   by public plugin-directory submissions.
 * Assumptions: The plugin is instruction-only while host platforms and normal
 *   delivery infrastructure remain independently governed.
 * Expectations: Canonical policy pages exist, disclose the data boundary, and
 *   direct questions to the site's contact route.
 */
assert.match(
  privacyMarkup,
  /<link\s+rel="canonical"\s+href="https:\/\/firaskafri\.com\/progressive-clarity\/privacy\/"/u,
);
assert.match(
  termsMarkup,
  /<link\s+rel="canonical"\s+href="https:\/\/firaskafri\.com\/progressive-clarity\/terms\/"/u,
);
assert.match(
  visibleText(privacyMarkup),
  /instruction-only package[\s\S]*no remote service[\s\S]*does not add analytics/iu,
);
assert.match(
  visibleText(termsMarkup),
  /Advisory behavior[\s\S]*cannot guarantee activation[\s\S]*No warranty/iu,
);
for (const policyMarkup of [privacyMarkup, termsMarkup]) {
  assert.match(policyMarkup, /href="\/contact\/"/u);
  assert.doesNotMatch(policyMarkup, /<script(?:\s|>)/iu);
}

const ids = [...markup.matchAll(/\sid="([^"]+)"/gu)].map((match) => match[1]);
assert.equal(new Set(ids).size, ids.length, "HTML IDs must be unique");
const knownIds = new Set(ids);
const samePageLinks = [...markup.matchAll(/href="#([^"]+)"/gu)].map(
  (match) => match[1],
);
for (const target of samePageLinks) {
  assert.equal(
    knownIds.has(target),
    true,
    `Missing same-page target #${target}`,
  );
}
const plannedSectionIds = [
  "difference",
  "demo",
  "how-it-works",
  "install",
  "quick-start",
  "examples",
  "principles",
];
const plannedSectionPositions = plannedSectionIds.map((id) =>
  markup.indexOf(`id="${id}"`),
);
assert.ok(plannedSectionPositions.every((position) => position >= 0));
assert.deepEqual(
  [...plannedSectionPositions].sort((left, right) => left - right),
  plannedSectionPositions,
  "Visitor sections must remain in the planned order",
);

/**
 * Name: Metadata and owned public assets
 * Description: Checks canonical, social, JSON-LD, favicon, and image claims.
 * Assumptions: One JSON-LD graph describes one CreativeWork and one WebPage.
 * Expectations: Metadata presents v0.5 with the exact published package date.
 */
assert.match(
  markup,
  /<title>Progressive Clarity — An answer-first AI skill<\/title>/u,
);
assert.match(
  markup,
  /<link rel="canonical" href="https:\/\/firaskafri\.com\/progressive-clarity\/" \/>/u,
);
assert.doesNotMatch(
  capture(markup, /<head>([\s\S]*?)<\/head>/u, "document head"),
  /creativeWorkStatus|release candidate|unpublished/iu,
);

const structuredData = parseJson(
  capture(
    markup,
    /<script type="application\/ld\+json">([\s\S]*?)<\/script>/u,
    "JSON-LD graph",
  ),
  "JSON-LD graph",
);
assert.equal(isRecord(structuredData), true, "JSON-LD must be an object");
const structuredGraph = recordArray(structuredData["@graph"], "JSON-LD @graph");
const projectMetadata = structuredGraph.find(
  (node) => isRecord(node) && node["@type"] === "CreativeWork",
);
const webpageMetadata = structuredGraph.find(
  (node) => isRecord(node) && node["@type"] === "WebPage",
);
assert.ok(projectMetadata, "Missing CreativeWork metadata");
assert.ok(webpageMetadata, "Missing WebPage metadata");
assert.equal(
  isRecord(webpageMetadata.primaryImageOfPage),
  true,
  "WebPage primaryImageOfPage must be an object",
);
assert.equal(
  isRecord(socialCardManifest),
  true,
  "Social-card manifest must be an object",
);
assert.equal(
  Number.isInteger(socialCardManifest.width) && socialCardManifest.width > 0,
  true,
  "Social-card width must be a positive integer",
);
assert.equal(
  Number.isInteger(socialCardManifest.height) && socialCardManifest.height > 0,
  true,
  "Social-card height must be a positive integer",
);
assert.equal(projectMetadata.version, PROTOCOL_VERSION);
assert.equal(projectMetadata.dateModified, "2026-10-22");
assert.equal(Object.hasOwn(projectMetadata, "creativeWorkStatus"), false);
assert.equal(projectMetadata.datePublished, "2026-09-17");
assert.equal(
  projectMetadata.license,
  "https://creativecommons.org/licenses/by/4.0/",
);

const socialImageUrl =
  "https://firaskafri.com/social/progressive-clarity.png?v=answer-first-20261022";
const socialTitle = "Progressive Clarity — Answer first. Depth when it helps.";
const socialDescription =
  "A free, open-source skill for better AI answers. Keep important caveats in view, add useful depth, and keep follow-ups natural.";
const socialAlt =
  "Progressive Clarity — Answer first. Depth when it helps. A free, open-source skill for AI assistants, illustrated with answer, context, and depth layers.";
const metaTags = [...markup.matchAll(/<meta\b[^>]*>/gu)].map(
  (match) => match[0],
);
for (const [attribute, name, expected] of [
  ["property", "og:site_name", "Progressive Clarity"],
  ["property", "og:title", socialTitle],
  ["name", "twitter:title", socialTitle],
  ["property", "og:description", socialDescription],
  ["name", "twitter:description", socialDescription],
  ["property", "og:image:alt", socialAlt],
  ["name", "twitter:image:alt", socialAlt],
  ["property", "og:image:type", "image/png"],
  ["name", "twitter:card", "summary_large_image"],
]) {
  const matchingTags = metaTags.filter(
    (tag) => attributeValue(tag, attribute) === name,
  );
  assert.equal(matchingTags.length, 1, `${name} must occur exactly once`);
  assert.equal(attributeValue(matchingTags[0], "content"), expected, name);
}
for (const [label, pattern] of [
  [
    "Open Graph image",
    /<meta\s+property="og:image"\s+content="([^"]+)"\s*\/>/u,
  ],
  [
    "secure Open Graph image",
    /<meta\s+property="og:image:secure_url"\s+content="([^"]+)"\s*\/>/u,
  ],
  ["Twitter image", /<meta\s+name="twitter:image"\s+content="([^"]+)"\s*\/>/u],
]) {
  assert.equal(capture(markup, pattern, label), socialImageUrl);
}
assert.equal(
  capture(
    markup,
    /<meta\s+property="og:image:width"\s+content="([^"]+)"\s*\/>/u,
    "Open Graph image width",
  ),
  String(socialCardManifest.width),
);
assert.equal(
  capture(
    markup,
    /<meta\s+property="og:image:height"\s+content="([^"]+)"\s*\/>/u,
    "Open Graph image height",
  ),
  String(socialCardManifest.height),
);
assert.equal(webpageMetadata.primaryImageOfPage.url, socialImageUrl);
assert.equal(
  webpageMetadata.primaryImageOfPage.width,
  socialCardManifest.width,
);
assert.equal(
  webpageMetadata.primaryImageOfPage.height,
  socialCardManifest.height,
);
for (const assetPath of [
  path.join(pageRoot, "favicon.svg"),
  path.join(pageRoot, "social", "progressive-clarity.png"),
]) {
  regularFileStats(assetPath, "Project-owned asset");
}
const localSources = new Set(
  [...markup.matchAll(/\ssrc="(\.\/[^"]+)"/gu)].map((match) => match[1]),
);
for (const source of localSources) {
  const sourcePath = path.resolve(pageRoot, source);
  assert.equal(
    sourcePath.startsWith(`${pageRoot}${path.sep}`),
    true,
    `Local source escapes the page root: ${source}`,
  );
  regularFileStats(sourcePath, `Local source ${source}`);
}

/**
 * Name: Perspective demonstration cadence
 * Description: Parses every authored perspective and checks its response shapes.
 * Assumptions: Three complete conversations are present before enhancement.
 * Expectations: Every perspective uses Focused, Full, Focused with distinct views.
 */
const perspectivePanels = [
  ...markup.matchAll(
    /<section\b(?=[^>]*class="perspective-panel")(?=[^>]*id="perspective-([^"]+)")[^>]*>([\s\S]*?)<\/ol>\s*<\/section>/gu,
  ),
];
assert.match(markup, /<div class="perspective-demo" data-perspective-demo>/u);
assert.match(markup, /<p class="perspective-prompt" id="perspective-prompt">/u);
assert.match(
  markup,
  /<nav\b(?=[^>]*class="perspective-switcher")(?=[^>]*\bdata-perspective-tabs\b)(?=[^>]*aria-labelledby="perspective-prompt")[^>]*>/u,
);
assert.deepEqual(
  perspectivePanels.map((panel) => panel[1]),
  EXPECTED_PERSPECTIVES,
);
for (const [, perspective, panelMarkup] of perspectivePanels) {
  assert.match(
    markup,
    new RegExp(
      `<section\\b(?=[^>]*class="perspective-panel")` +
        `(?=[^>]*id="perspective-${perspective}")` +
        `(?=[^>]*aria-labelledby="perspective-heading-${perspective}")`,
      "u",
    ),
  );
  assert.match(
    panelMarkup,
    new RegExp(`<h3 id="perspective-heading-${perspective}">`, "u"),
  );
  const formats = [
    ...panelMarkup.matchAll(
      /<li\b(?=[^>]*class="[^"]*\bconversation-turn\b[^"]*")(?=[^>]*data-format="(focused|full)")[^>]*>/gu,
    ),
  ].map((match) => match[1]);
  assert.deepEqual(
    formats,
    ["focused", "full", "focused"],
    `${perspective} must preserve the flagship cadence`,
  );

  const fullTurn = capture(
    panelMarkup,
    /<li\b(?=[^>]*class="[^"]*\bconversation-turn-full\b[^"]*")[^>]*>([\s\S]*?)<\/li>/u,
    `${perspective} Full turn`,
  );
  const views = [
    ...fullTurn.matchAll(
      /<section>\s*<h4>(At a glance|In context|At depth)<\/h4>\s*<p>([\s\S]*?)<\/p>\s*<\/section>/gu,
    ),
  ];
  assert.deepEqual(
    views.map((view) => view[1]),
    ["At a glance", "In context", "At depth"],
  );
  const viewText = views.map((view) => visibleText(view[2]));
  assert.ok(countedProseTokens(viewText[0]) <= 40);
  assert.ok(countedProseTokens(`${viewText[0]} ${viewText[1]}`) <= 200);
  assert.equal(new Set(viewText).size, 3);
  for (const trigger of ["Quick question", "More to consider", "Follow-up"]) {
    assert.match(panelMarkup, new RegExp(`>${trigger}<`, "u"));
  }
}
const perspectiveLinks = [
  ...markup.matchAll(
    /<a\b(?=[^>]*class="perspective-option")(?=[^>]*id="perspective-tab-([^"]+)")(?=[^>]*\bdata-perspective-tab\b)(?=[^>]*href="#([^"]+)")[^>]*>/gu,
  ),
];
assert.deepEqual(
  perspectiveLinks.map((link) => [link[1], link[2]]),
  EXPECTED_PERSPECTIVES.map((perspective) => [
    perspective,
    `perspective-${perspective}`,
  ]),
);
assert.match(markup, /You need about 485 GB of usable space/u);
assert.match(markup, /retries webhooks for up to 72 hours/iu);
assert.match(markup, /require a 24-hour buffer/iu);
assert.match(markup, /Use a 96-hour TTL\./u);
assert.match(markup, /Yes—50 bps total, leaving 10 bps of headroom\./u);
assert.match(
  visibleText(markup),
  /The broker scenario is educational, not investment or execution\s+advice\./u,
);

/**
 * Name: Advanced gallery and progressive enhancement boundary
 * Description: Checks native disclosures and the optional accessible tab upgrade.
 * Assumptions: Links and all panels work as ordinary document content without JS.
 * Expectations: Advanced examples remain crawlable and enhancement stays local.
 */
const galleryItems = [
  ...markup.matchAll(
    /<details class="example-item" data-example="([^"]+)">([\s\S]*?)<\/details>/gu,
  ),
];
assert.deepEqual(
  galleryItems.map((item) => item[1]),
  ["missing-input", "material-correction", "requested-shape"],
);
for (const [, name, itemMarkup] of galleryItems) {
  assert.match(itemMarkup, /<summary>[\s\S]*?<\/summary>/u);
  for (const [part, pattern] of [
    ["prompt", /<div class="example-prompt">([\s\S]*?)<\/div>/u],
    ["response", /<div class="example-response[^"]*">([\s\S]*?)<\/div>/u],
    ["reason", /<p class="format-reason">([\s\S]*?)<\/p>/u],
  ]) {
    const content = visibleText(
      capture(itemMarkup, pattern, `${name} example ${part}`),
    );
    assert.notEqual(content, "", `${name} example ${part} must not be empty`);
  }
}
assert.match(markup, /<script src="\.\/demo\.js" defer><\/script>/u);
assert.doesNotMatch(
  markup,
  /\shidden(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?(?=[\s>])/iu,
);
assert.doesNotMatch(
  demoScript,
  /\baria-live\b|\blocalStorage\b|\bsessionStorage\b|\bfetch\s*\(/u,
);

const perspectiveFixture = createPerspectiveDemoFixture(EXPECTED_PERSPECTIVES);
compiledDemoScript.runInNewContext({ document: perspectiveFixture.document });
assert.equal(perspectiveFixture.tablist.getAttribute("role"), "tablist");
assert.equal(
  perspectiveFixture.tablist.getAttribute("aria-orientation"),
  "horizontal",
);
assert.equal(perspectiveFixture.demo.classList.contains("is-enhanced"), true);
for (const [index, perspective] of EXPECTED_PERSPECTIVES.entries()) {
  const tab = perspectiveFixture.tabs[index];
  const panel = perspectiveFixture.panels[index];
  assert.equal(tab.getAttribute("role"), "tab");
  assert.equal(tab.getAttribute("aria-controls"), panel.id);
  assert.equal(panel.getAttribute("role"), "tabpanel");
  assert.equal(
    panel.getAttribute("aria-labelledby"),
    `${tab.id} perspective-heading-${perspective}`,
  );
}
function assertSelectedPerspective(selectedIndex) {
  for (const [index, tab] of perspectiveFixture.tabs.entries()) {
    const panel = perspectiveFixture.panels[index];
    const selected = index === selectedIndex;
    assert.equal(tab.getAttribute("aria-selected"), String(selected));
    assert.equal(tab.tabIndex, selected ? 0 : -1);
    assert.equal(panel.hidden, !selected);
    assert.equal(panel.tabIndex, selected ? 0 : -1);
  }
}
assertSelectedPerspective(0);
const clickEvent = perspectiveFixture.tabs[1].dispatch("click");
assert.equal(clickEvent.defaultPrevented, true);
assertSelectedPerspective(1);
assert.equal(
  perspectiveFixture.panels[1].classList.contains("is-entering"),
  true,
);
perspectiveFixture.demo.dispatch("animationend", {
  animationName: "unrelated-animation",
  target: perspectiveFixture.panels[1],
});
assert.equal(
  perspectiveFixture.panels[1].classList.contains("is-entering"),
  true,
);
perspectiveFixture.demo.dispatch("animationend", {
  animationName: "perspective-panel-in",
  target: perspectiveFixture.panels[1],
});
assert.equal(
  perspectiveFixture.panels[1].classList.contains("is-entering"),
  false,
);
for (const [tabIndex, key, selectedIndex] of [
  [1, "ArrowRight", 2],
  [2, "ArrowRight", 0],
  [0, "ArrowLeft", 2],
  [2, "ArrowLeft", 1],
  [1, "Home", 0],
  [0, "End", 2],
]) {
  const keyEvent = perspectiveFixture.tabs[tabIndex].dispatch("keydown", {
    key,
  });
  assert.equal(keyEvent.defaultPrevented, true);
  assertSelectedPerspective(selectedIndex);
  assert.equal(
    perspectiveFixture.document.activeElement,
    perspectiveFixture.tabs[selectedIndex],
  );
}
const spaceEvent = perspectiveFixture.tabs[2].dispatch("keydown", { key: " " });
assert.equal(spaceEvent.defaultPrevented, true);
assertSelectedPerspective(2);
for (const [modifier, key] of [
  ["altKey", "ArrowLeft"],
  ["ctrlKey", "Home"],
  ["metaKey", "End"],
]) {
  const modifiedEvent = perspectiveFixture.tabs[2].dispatch("keydown", {
    key,
    [modifier]: true,
  });
  assert.equal(modifiedEvent.defaultPrevented, false);
  assertSelectedPerspective(2);
}

function assertEnhancementRejected(fixture) {
  compiledDemoScript.runInNewContext({ document: fixture.document });
  assert.equal(fixture.tablist.getAttribute("role"), null);
  assert.equal(fixture.demo.classList.contains("is-enhanced"), false);
  assert.equal(
    fixture.panels.every((panel) => !panel.hidden),
    true,
  );
}

const missingIdFixture = createPerspectiveDemoFixture(EXPECTED_PERSPECTIVES);
missingIdFixture.tabs[0].id = "";
assertEnhancementRejected(missingIdFixture);

const missingHeadingFixture = createPerspectiveDemoFixture(
  EXPECTED_PERSPECTIVES,
);
missingHeadingFixture.panels[0].setAttribute(
  "aria-labelledby",
  "missing-heading",
);
assertEnhancementRejected(missingHeadingFixture);

const duplicatePanelFixture = createPerspectiveDemoFixture(
  EXPECTED_PERSPECTIVES,
);
duplicatePanelFixture.tabs[1].setAttribute("href", "#perspective-everyday");
assertEnhancementRejected(duplicatePanelFixture);

assert.match(
  styles,
  /\.section,\s*\.perspective-panel\s*\{\s*scroll-margin-top:\s*86px;\s*\}/u,
);
const hiddenPanelRule = capture(
  styles,
  /\.perspective-panel\[hidden\]\s*\{([^}]*)\}/u,
  "hidden perspective-panel rule",
);
assert.match(hiddenPanelRule, /\bdisplay:\s*none;/u);
const reducedMotionStyles = capture(
  styles,
  /@media \(prefers-reduced-motion: reduce\)\s*\{([\s\S]*)\n\}\n\n@media print/u,
  "reduced-motion rules",
);
for (const declaration of [
  "transition-duration: 0.01ms !important;",
  "animation-duration: 0.01ms !important;",
  "animation-iteration-count: 1 !important;",
]) {
  assert.ok(
    reducedMotionStyles.includes(declaration),
    `Missing ${declaration}`,
  );
}
const printStyles = capture(
  styles,
  /@media print\s*\{([\s\S]*)\n\}\s*$/u,
  "print rules",
);
assert.match(
  printStyles,
  /\.perspective-panel\s*\{[^}]*display:\s*block\s*!important;[^}]*\}/u,
);
assert.match(styles, /details:not\(\[open\]\) > \*:not\(summary\)/u);
assert.match(styles, /:focus-visible/u);

/**
 * Name: Installation journey and package integrity
 * Description: Matches four concise install cards to manifests and served bytes.
 * Assumptions: The v1 manifest mirrors current aliases in the v2 release history.
 * Expectations: Every card uses its candidate download while versions, links,
 *   hashes, sizes, media types, and licenses agree without publication claims.
 */
assert.equal(
  isRecord(compatibilityManifest),
  true,
  "Compatibility manifest must be an object",
);
assert.equal(isRecord(releaseLedger), true, "Release ledger must be an object");
assert.equal(compatibilityManifest.schema_version, "1.0.0");
assert.equal(releaseLedger.schema_version, "2.0.0");
assert.equal(releaseLedger.protocol_version, PROTOCOL_VERSION);
assert.equal(releaseLedger.current_package_version, PACKAGE_VERSION);
for (const label of [
  "Progressive Clarity",
  "Answer first.",
  "Depth when it helps.",
  "At a glance",
  "In context",
  "At depth",
  "Free &amp; open source",
]) {
  assert.ok(
    socialCardSource.includes(label),
    `Social card must include ${label}`,
  );
}
assert.doesNotMatch(
  socialCardSource,
  /published package|v\d+\.\d+/u,
  "Social-card branding must stay evergreen rather than advertise release versions",
);
const releaseRecords = recordArray(
  releaseLedger.releases,
  "Release ledger releases",
);
assert.deepEqual(
  releaseRecords.map((release) => release.version),
  EXPECTED_RELEASES,
);
const currentRelease = releaseRecords.find(
  (release) => release.version === PACKAGE_VERSION,
);
assert.ok(currentRelease, "Missing current release");
assert.equal(currentRelease.release_status, "published");
assert.equal(currentRelease.source_ref, "v0.5.1");
assert.equal(
  currentRelease.source_revision,
  "3e6eb8f1b85e33c4c7386d55584f2666ade9836c",
);
assert.equal(currentRelease.release_date, "2026-10-22");
const currentArtifacts = recordArray(
  currentRelease.artifacts,
  "Current release artifacts",
);
assert.deepEqual(
  currentArtifacts.map((artifact) => artifact.id),
  EXPECTED_ARTIFACT_IDS,
);

const compatibilityById = indexByUniqueString(
  recordArray(
    compatibilityManifest.artifacts,
    "Compatibility manifest artifacts",
  ),
  "id",
  "Compatibility manifest artifacts",
);
const aliasesById = indexByUniqueString(
  recordArray(releaseLedger.aliases, "Release ledger aliases"),
  "id",
  "Release ledger aliases",
);
const encodingsByUrl = indexByUniqueString(
  recordArray(projectMetadata.encoding, "CreativeWork encodings"),
  "contentUrl",
  "CreativeWork encodings",
);
assert.deepEqual([...compatibilityById.keys()], EXPECTED_ARTIFACT_IDS);
assert.deepEqual([...aliasesById.keys()], EXPECTED_ARTIFACT_IDS);
assert.deepEqual(
  [...encodingsByUrl.keys()].sort(),
  currentArtifacts.map((artifact) => artifact.url).sort(),
);
for (const artifact of currentArtifacts) {
  const artifactPath = downloadPath(
    artifact.filename,
    `Artifact ${artifact.id} filename`,
  );
  const artifactStats = regularFileStats(
    artifactPath,
    `Artifact ${artifact.id}`,
  );
  assert.equal(artifactStats.size, artifact.bytes);
  assert.equal(fileSha256(artifactPath), artifact.sha256);

  const alias = aliasesById.get(artifact.id);
  const compatibility = compatibilityById.get(artifact.id);
  assert.ok(alias, `Missing alias metadata for ${artifact.id}`);
  assert.ok(compatibility, `Missing compatibility metadata for ${artifact.id}`);
  assert.equal(alias.target_filename, artifact.filename);
  assert.equal(alias.target_version, PACKAGE_VERSION);
  assert.equal(alias.sha256, artifact.sha256);
  assert.equal(alias.bytes, artifact.bytes);
  assert.equal(compatibility.package_filename, artifact.filename);
  assert.equal(compatibility.version, PACKAGE_VERSION);
  assert.equal(compatibility.sha256, artifact.sha256);
  assert.equal(compatibility.bytes, artifact.bytes);
  const aliasPath = downloadPath(
    alias.filename,
    `Alias ${artifact.id} filename`,
  );
  regularFileStats(aliasPath, `Alias ${artifact.id}`);
  assert.deepEqual(fs.readFileSync(aliasPath), fs.readFileSync(artifactPath));

  const cardMatch = markup.match(
    new RegExp(
      `<article\\b(?=[^>]*data-artifact-id="${artifact.id}")` +
        `(?=[^>]*data-artifact-version="([^"]+)")[^>]*>` +
        `([\\s\\S]*?)<\\/article>`,
      "u",
    ),
  );
  assert.ok(cardMatch, `Missing install card for ${artifact.id}`);
  assert.equal(cardMatch[1], PACKAGE_VERSION);
  assert.ok(cardMatch[2].includes(`href="./downloads/${artifact.filename}"`));
  assert.ok(
    cardMatch[2].includes(
      `<span class="platform-type">${EXPECTED_PLATFORM_LABELS[artifact.id]}</span>`,
    ),
  );
  assert.match(cardMatch[2], /<ol class="install-steps/u);
  assert.match(cardMatch[2], /<strong>Confirm:<\/strong>/u);

  const encoding = encodingsByUrl.get(artifact.url);
  assert.ok(encoding, `Missing MediaObject for ${artifact.id}`);
  assert.equal(encoding["@type"], "MediaObject");
  assert.equal(encoding.encodingFormat, artifact.media_type);
  assert.equal(encoding.contentSize, machineSize(artifact.bytes));
  assert.equal(encoding.sha256, artifact.sha256);
  assert.equal(encoding.license, "https://www.apache.org/licenses/LICENSE-2.0");
  assert.equal(Object.hasOwn(encoding, "creativeWorkStatus"), false);
}
assert.match(
  markup,
  /https:\/\/chatgpt\.com\/plugins\/plugins_6a82efdddbb48191b2785354515e1be2/u,
  "The published page must link to the live ChatGPT plugin listing",
);
const linkedArchives = [
  ...markup.matchAll(/href="\.\/downloads\/([^"]+\.zip)"/gu),
].map((match) => match[1]);
assert.deepEqual(
  [...new Set(linkedArchives)].sort(),
  currentArtifacts.map(({ filename }) => filename).sort(),
);

/**
 * Name: Product-language boundary and quick start
 * Description: Protects visitor copy and document metadata from stale release
 *   versions, internal terminology, and jargon.
 * Assumptions: Integrity details remain available in machine-readable metadata.
 * Expectations: Visible text teaches use, every document package reference uses
 *   the current version, and release internals stay out of visitor-facing copy.
 */
const bodyMarkup = capture(
  markup,
  /<body>([\s\S]*?)<\/body>/u,
  "document body",
);
const bodyText = visibleText(bodyMarkup);
assert.match(bodyText, /Suggested: Focused A quick question/u);
assert.match(bodyText, /Suggested: Full A bigger decision/u);
assert.match(bodyText, /Is cloud photo sync the same as a backup\?/u);
assert.match(bodyText, /Recommend a backup setup I can rely on\./u);
assert.match(bodyText, /Answer in Focused format\./u);
assert.match(bodyText, /Use Full format with all three views\./u);
assert.match(
  bodyText,
  /I was wrong: this migration cannot be rolled back once conversion starts\./u,
);
assert.match(
  bodyText,
  /It can't guarantee activation, accuracy, or consistency across chats\. Live-app behavior hasn't been verified\./u,
);
assert.match(
  bodyText,
  /Downloads are package 0\.5\.1; directory listings update separately\./u,
);
assert.doesNotMatch(
  bodyText,
  /\b(?:draft|candidate package|provisional guidance)\b/iu,
);
assert.match(
  bodyText,
  /claude plugin marketplace add firaskafri\/progressive-clarity/u,
);
assert.match(
  bodyText,
  /claude plugin install progressive-clarity@firas-kafri-plugins/u,
);
assert.match(
  bodyText,
  new RegExp(
    `Confirm: claude plugin list reports version ${PACKAGE_VERSION.replaceAll(".", "\\.")}`,
    "u",
  ),
);
for (const skillRoot of [
  ".agents/skills/",
  ".cursor/skills/",
  "~/.agents/skills/",
  "~/.cursor/skills/",
]) {
  assert.match(bodyText, new RegExp(skillRoot.replaceAll(".", "\\."), "u"));
}
for (const principle of [
  "Make every word count",
  "Add something new",
  "Ask what matters",
  "Show the assumptions",
  "Fix mistakes plainly",
  "Keep the work usable",
]) {
  assert.match(
    markup,
    new RegExp(`<h3>${principle}</h3>`, "u"),
    `Missing ${principle} principle`,
  );
}
assert.match(
  markup,
  /https:\/\/github\.com\/firaskafri\/progressive-clarity\/blob\/main\/SPEC\.md/u,
);
const documentPackageVersions = [
  ...new Set(
    [...markup.matchAll(/\b\d+\.\d+\.\d+\b/gu)].map((match) => match[0]),
  ),
];
assert.deepEqual(
  documentPackageVersions,
  [PACKAGE_VERSION],
  "Page copy and metadata must reference only the current package version",
);
assert.doesNotMatch(
  bodyText,
  /\b(?:provenance|ledger|schema|wrapper|certification)\b|release candidate|package inventory|source tree|mechanically (?:checked|enforced)|Publication status|Upgrading from/iu,
);
for (const artifact of currentArtifacts) {
  assert.equal(
    bodyText.includes(artifact.filename),
    false,
    `Visible copy exposes ${artifact.filename}`,
  );
  assert.equal(
    bodyText.includes(machineSize(artifact.bytes)),
    false,
    `Visible copy exposes the byte size for ${artifact.id}`,
  );
}
assert.doesNotMatch(
  styles,
  /\.scenario-|\.repository-tree|\.guarantee-|\.artifact-metadata|\.project-status/u,
);

assert.match(markup, /id="difference-title"/u);
assert.match(
  bodyText,
  /Illustrative writing comparison—not a model benchmark/u,
);
assert.doesNotMatch(bodyText, /Install that package in ChatGPT/u);
assert.equal(
  (markup.match(/<details class="install-details">/gu) ?? []).length,
  4,
);
assert.match(markup, /<details class="principles-details">/u);
for (const target of [
  "focused-prompt",
  "full-prompt",
  "claude-install-command",
]) {
  assert.ok(knownIds.has(target));
  assert.match(markup, new RegExp(`data-copy-target="${target}"`, "u"));
}
assert.match(markup, /<script src="\.\/copy\.js" defer><\/script>/u);
console.log("Progressive Clarity product-page contract check passed.");
