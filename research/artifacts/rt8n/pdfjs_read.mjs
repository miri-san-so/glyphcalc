/**
 * RT8-N: read PDFs with pdf.js (Firefox's PDF viewer engine): text content per page and a canvas render hash.
 *
 * Usage: NODE_PATH-free; run from a folder whose node_modules holds pdfjs-dist@4 and @napi-rs/canvas:
 *   node pdfjs_read.mjs PDF_DIR MODULES_DIR
 */
import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { pathToFileURL } from "node:url";

const [pdfDir, modulesDir] = process.argv.slice(2);

/**
 * Load pdf.js and the canvas binding from the given node_modules folder.
 * @returns {Promise<{pdfjs: object, canvasModule: object}>} the modules.
 */
async function loadModules() {
    try {
        const pdfjs = await import(pathToFileURL(join(modulesDir, "pdfjs-dist/legacy/build/pdf.mjs")).href);
        const canvasModule = await import(pathToFileURL(join(modulesDir, "@napi-rs/canvas/index.js")).href);
        return { pdfjs, canvasModule };
    } catch (error) {
        throw new Error(`loadModules failed: ${error}`);
    }
}

/**
 * Return pdf.js text lines (joined items per baseline) and render hashes for one PDF.
 * @param {object} modules loaded modules.
 * @param {string} pdfPath PDF file.
 * @returns {Promise<{lines: string[], renders: string[]}>} text lines and per-page SHA-256 of the RGBA pixels.
 */
async function readPdf(modules, pdfPath) {
    try {
        const data = new Uint8Array(readFileSync(pdfPath));
        const documentProxy = await modules.pdfjs.getDocument({ data, disableFontFace: true, useSystemFonts: false }).promise;
        const lines = [];
        const renders = [];
        for (let pageNumber = 1; pageNumber <= documentProxy.numPages; pageNumber += 1) {
            const page = await documentProxy.getPage(pageNumber);
            const content = await page.getTextContent();
            const byBaseline = new Map();
            for (const item of content.items) {
                const baseline = Math.round(item.transform[5]);
                byBaseline.set(baseline, (byBaseline.get(baseline) || "") + item.str);
            }
            const ordered = [...byBaseline.entries()].sort((left, right) => right[0] - left[0]);
            for (const [, text] of ordered) {
                if (text.trim()) {
                    lines.push(text);
                }
            }
            const viewport = page.getViewport({ scale: 2 });
            const canvas = modules.canvasModule.createCanvas(viewport.width, viewport.height);
            const context = canvas.getContext("2d");
            await page.render({ canvasContext: context, viewport }).promise;
            const pixels = context.getImageData(0, 0, viewport.width, viewport.height).data;
            renders.push(createHash("sha256").update(pixels).digest("hex"));
            writeFileSync(pdfPath.replace(/\.pdf$/, `-pdfjs-p${pageNumber}.png`), canvas.toBuffer("image/png"));
        }
        return { lines, renders };
    } catch (error) {
        throw new Error(`readPdf(${pdfPath}) failed: ${error}`);
    }
}

/**
 * Compare default and shared PDFs for every style and engine; print one JSON row each.
 * @returns {Promise<void>} nothing.
 */
async function main() {
    try {
        const modules = await loadModules();
        const rows = [];
        const detail = {};
        for (const style of ["Regular", "Strict"]) {
            for (const engine of ["chrome", "webkit", "firefox"]) {
                const defaultRead = await readPdf(modules, join(pdfDir, `default-${style}-${engine}.pdf`));
                const sharedRead = await readPdf(modules, join(pdfDir, `shared-${style}-${engine}.pdf`));
                const row = {
                    style, engine,
                    pdfjs_text_equal: JSON.stringify(defaultRead.lines) === JSON.stringify(sharedRead.lines),
                    pdfjs_render_equal: JSON.stringify(defaultRead.renders) === JSON.stringify(sharedRead.renders),
                    pdfjs_lines: defaultRead.lines.length,
                };
                detail[`${style}/${engine}`] = { default: defaultRead.lines, shared: sharedRead.lines };
                rows.push(row);
                console.log(JSON.stringify(row));
            }
        }
        writeFileSync(join(pdfDir, "pdfjs.json"), JSON.stringify({ rows, detail }, null, 1));
    } catch (error) {
        console.error(`main failed: ${error}`);
        process.exit(1);
    }
}

await main();
