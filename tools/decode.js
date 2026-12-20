// Decode the <audio> element of an SVG with decoder.js (same code the browser runs).
const fs = require("fs");
const { parse, decode } = require("../svgstory/decoder.js");

function tinyXml(src) {
  // minimal element tree: tagName, attributes, children (enough for <audio>)
  const root = { children: [] }, stack = [root];
  for (const m of src.matchAll(/<(\/?)([\w-]+)([^>]*?)(\/?)>/g)) {
    const [, close, tag, attrs, selfClose] = m;
    if (close) { stack.pop(); continue; }
    const a = {};
    for (const [, k, v] of attrs.matchAll(/([\w-]+)="([^"]*)"/g)) a[k] = v;
    const el = { tagName: tag, children: [], getAttribute: (k) => a[k] ?? null };
    stack[stack.length - 1].children.push(el);
    if (!selfClose) stack.push(el);
  }
  return root.children[0];
}

const [svgPath, outPath] = process.argv.slice(2);
const svg = fs.readFileSync(svgPath, "utf8");
const start = svg.indexOf("<audio"), end = svg.indexOf("</audio>") + 8;
const pcm = decode(parse(tinyXml(svg.slice(start, end))));
fs.writeFileSync(outPath, Buffer.from(Float32Array.from(pcm).buffer));
