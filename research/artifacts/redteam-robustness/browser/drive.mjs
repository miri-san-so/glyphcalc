/**
 * Minimal headless browser driver (Chrome via CDP, Firefox via WebDriver BiDi) using Node's built-in WebSocket.
 * Usage: node drive.mjs --browser chrome|firefox --url URL [--eval FILE] [--shot OUT.png] [--width 1200] [--height 900]
 * The eval file must contain an expression evaluating to a Promise or value (JSON-serialisable); its result is printed.
 */
import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const FIREFOX_BINARY = "/Applications/Firefox.app/Contents/MacOS/firefox";
const PROFILE_ROOT = "/private/tmp/claude-501/s/953631655332/scratchpad/redteam-robustness/browser/profiles";

/**
 * Parse command line arguments of the form --key value.
 * @returns {Record<string,string>} parsed options
 */
function parseArguments() {
  try {
    const options = {};
    const argumentList = process.argv.slice(2);
    for (let index = 0; index < argumentList.length; index += 2) {
      options[argumentList[index].replace(/^--/, "")] = argumentList[index + 1];
    }
    return options;
  } catch (error) {
    throw new Error(`parseArguments failed: ${error}`);
  }
}

/**
 * Sleep for a number of milliseconds.
 * @param {number} milliseconds duration
 * @returns {Promise<void>}
 */
function sleep(milliseconds) {
  try {
    return new Promise((resolve) => setTimeout(resolve, milliseconds));
  } catch (error) {
    throw new Error(`sleep failed: ${error}`);
  }
}

/**
 * Poll an HTTP JSON endpoint until it answers.
 * @param {string} endpointUrl URL to fetch
 * @returns {Promise<any>} parsed JSON
 */
async function waitForJson(endpointUrl) {
  try {
    for (let attempt = 0; attempt < 100; attempt += 1) {
      try {
        const response = await fetch(endpointUrl);
        if (response?.ok) return await response.json();
      } catch (ignoredError) {
        await sleep(200);
      }
    }
    throw new Error(`endpoint never answered: ${endpointUrl}`);
  } catch (error) {
    throw new Error(`waitForJson failed: ${error}`);
  }
}

/**
 * Open a WebSocket and return a JSON-RPC style client.
 * @param {string} socketUrl websocket URL
 * @returns {Promise<{send: Function, close: Function, events: any[]}>}
 */
async function openRpc(socketUrl) {
  try {
    const socket = new WebSocket(socketUrl);
    await new Promise((resolve, reject) => {
      socket.onopen = resolve;
      socket.onerror = reject;
    });
    let nextId = 1;
    const pending = new Map();
    const events = [];
    socket.onmessage = (messageEvent) => {
      try {
        const message = JSON.parse(messageEvent.data);
        if (message.id && pending.has(message.id)) {
          const handlers = pending.get(message.id);
          pending.delete(message.id);
          if (message.error || message.type === "error") handlers.reject(new Error(JSON.stringify(message.error ?? message.message)));
          else handlers.resolve(message.result);
        } else {
          events.push(message);
        }
      } catch (error) {
        console.error("bad message", error);
      }
    };
    return {
      events,
      send(method, params = {}, sessionId = undefined) {
        try {
          const id = nextId++;
          const payload = { id, method, params };
          if (sessionId) payload.sessionId = sessionId;
          socket.send(JSON.stringify(payload));
          return new Promise((resolve, reject) => pending.set(id, { resolve, reject }));
        } catch (error) {
          return Promise.reject(error);
        }
      },
      close() {
        try {
          socket.close();
        } catch (error) {
          console.error(error);
        }
      },
    };
  } catch (error) {
    throw new Error(`openRpc failed: ${error}`);
  }
}

/**
 * Run a session in Chrome via CDP.
 * @param {Record<string,string>} options parsed options
 * @returns {Promise<void>}
 */
async function runChrome(options) {
  const profileDirectory = mkdtempSync(join(PROFILE_ROOT, "chrome-"));
  const extraFlags = (options.flags ?? "").split(" ").filter(Boolean);
  const browserProcess = spawn(CHROME_BINARY, [
    "--headless", "--remote-debugging-port=0", `--user-data-dir=${profileDirectory}`,
    "--no-first-run", "--no-default-browser-check", "--hide-scrollbars", "--force-device-scale-factor=1",
    "--enable-logging=stderr", "--v=0", ...extraFlags, "about:blank",
  ], { stdio: ["ignore", "ignore", "pipe"] });
  let stderrText = "";
  browserProcess.stderr.on("data", (chunk) => { stderrText += chunk; });
  try {
    let port = null;
    for (let attempt = 0; attempt < 100 && !port; attempt += 1) {
      try {
        port = readFileSync(join(profileDirectory, "DevToolsActivePort"), "utf8").split("\n")[0];
      } catch (ignoredError) {
        await sleep(100);
      }
    }
    const targets = await waitForJson(`http://127.0.0.1:${port}/json/list`);
    const pageTarget = targets.find((target) => target.type === "page");
    const client = await openRpc(pageTarget.webSocketDebuggerUrl);
    await client.send("Page.enable");
    await client.send("Runtime.enable");
    await client.send("Emulation.setDeviceMetricsOverride", {
      width: Number(options.width ?? 1200), height: Number(options.height ?? 900), deviceScaleFactor: 1, mobile: false,
    });
    await client.send("Page.navigate", { url: options.url });
    await waitForLoad(client, "chrome");
    await finishSession(client, "chrome", options, null);
    const consoleLines = client.events.filter((event) => event.method === "Runtime.consoleAPICalled" || event.method === "Runtime.exceptionThrown")
      .map((event) => JSON.stringify(event.params?.args?.map((argument) => argument.value) ?? event.params?.exceptionDetails?.exception?.description));
    if (consoleLines.length) console.log("CONSOLE", consoleLines.join("\n"));
    client.close();
  } catch (error) {
    console.error("runChrome failed", error);
  } finally {
    browserProcess.kill();
    const otsLines = stderrText.split("\n").filter((line) => /OTS|font|Font/.test(line));
    if (otsLines.length) console.log("STDERR-FONT", otsLines.join("\n"));
  }
}

/**
 * Wait until the document has loaded and fonts are ready.
 * @param {any} client rpc client
 * @param {string} browserName chrome or firefox
 * @param {string|null} contextId BiDi browsing context
 * @returns {Promise<void>}
 */
async function waitForLoad(client, browserName, contextId = null) {
  try {
    const readyExpression = "new Promise(r=>{const go=()=>document.fonts.ready.then(()=>setTimeout(()=>r(document.readyState),300));if(document.readyState==='complete')go();else addEventListener('load',go);})";
    for (let attempt = 0; attempt < 50; attempt += 1) {
      try {
        await evaluate(client, browserName, contextId, readyExpression);
        return;
      } catch (error) {
        await sleep(200);
      }
    }
  } catch (error) {
    throw new Error(`waitForLoad failed: ${error}`);
  }
}

/**
 * Evaluate an expression (awaiting promises) and return its JSON value.
 * @param {any} client rpc client
 * @param {string} browserName chrome or firefox
 * @param {string|null} contextId BiDi browsing context
 * @param {string} expression JS expression
 * @returns {Promise<any>}
 */
async function evaluate(client, browserName, contextId, expression) {
  try {
    const wrapped = `Promise.resolve(${expression}).then(v=>JSON.stringify(v))`;
    if (browserName === "chrome") {
      const result = await client.send("Runtime.evaluate", { expression: wrapped, awaitPromise: true, returnByValue: true, userGesture: true });
      if (result?.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails));
      return result?.result?.value === undefined ? undefined : JSON.parse(result.result.value);
    }
    const result = await client.send("script.evaluate", { expression: wrapped, target: { context: contextId }, awaitPromise: true, userActivation: true });
    if (result?.type === "exception") throw new Error(JSON.stringify(result.exceptionDetails));
    return result?.result?.value === undefined ? undefined : JSON.parse(result.result.value);
  } catch (error) {
    throw new Error(`evaluate failed: ${error}`);
  }
}

/**
 * Type text with real key events.
 * @param {any} client rpc client
 * @param {string} browserName chrome or firefox
 * @param {string|null} contextId BiDi context
 * @param {string} text text (use \b for Backspace, \u2190 / \u2192 for arrows)
 * @returns {Promise<void>}
 */
async function typeText(client, browserName, contextId, text) {
  try {
    const keyNames = { "\b": "Backspace", "\u2190": "ArrowLeft", "\u2192": "ArrowRight" };
    const bidiKeys = { "\b": "\uE003", "\u2190": "\uE012", "\u2192": "\uE014" };
    for (const character of text) {
      if (browserName === "chrome") {
        if (keyNames[character]) {
          const keyCodes = { Backspace: 8, ArrowLeft: 37, ArrowRight: 39 };
          const key = keyNames[character];
          await client.send("Input.dispatchKeyEvent", { type: "rawKeyDown", key, code: key, windowsVirtualKeyCode: keyCodes[key] });
          await client.send("Input.dispatchKeyEvent", { type: "keyUp", key, code: key, windowsVirtualKeyCode: keyCodes[key] });
        } else {
          await client.send("Input.dispatchKeyEvent", { type: "keyDown", text: character, key: character });
          await client.send("Input.dispatchKeyEvent", { type: "keyUp", key: character });
        }
      } else {
        const value = bidiKeys[character] ?? character;
        await client.send("input.performActions", { context: contextId, actions: [{ type: "key", id: "kbd", actions: [{ type: "keyDown", value }, { type: "keyUp", value }] }] });
      }
    }
  } catch (error) {
    throw new Error(`typeText failed: ${error}`);
  }
}

/**
 * Run the optional eval script, optional typing steps, and screenshot.
 * @param {any} client rpc client
 * @param {string} browserName chrome or firefox
 * @param {Record<string,string>} options parsed options
 * @param {string|null} contextId BiDi context
 * @returns {Promise<void>}
 */
async function finishSession(client, browserName, options, contextId) {
  try {
    if (options.eval) {
      const expression = readFileSync(options.eval, "utf8");
      const value = await evaluate(client, browserName, contextId, expression);
      console.log("RESULT", JSON.stringify(value));
    }
    if (options.type) {
      await typeText(client, browserName, contextId, JSON.parse(`"${options.type}"`));
      await sleep(300);
    }
    if (options.eval2) {
      const expression = readFileSync(options.eval2, "utf8");
      const value = await evaluate(client, browserName, contextId, expression);
      console.log("RESULT2", JSON.stringify(value));
    }
    if (options.shot) {
      let base64Data;
      if (browserName === "chrome") {
        base64Data = (await client.send("Page.captureScreenshot", { format: "png", captureBeyondViewport: false }))?.data;
      } else {
        base64Data = (await client.send("browsingContext.captureScreenshot", { context: contextId, origin: "viewport" }))?.data;
      }
      writeFileSync(options.shot, Buffer.from(base64Data, "base64"));
      console.log("SHOT", options.shot);
    }
  } catch (error) {
    console.error("finishSession failed", error);
  }
}

/**
 * Run a session in Firefox via WebDriver BiDi.
 * @param {Record<string,string>} options parsed options
 * @returns {Promise<void>}
 */
async function runFirefox(options) {
  const profileDirectory = mkdtempSync(join(PROFILE_ROOT, "firefox-"));
  const preferenceLines = [
    'user_pref("browser.shell.checkDefaultBrowser", false);',
    'user_pref("datareporting.policy.dataSubmissionEnabled", false);',
    'user_pref("toolkit.telemetry.reportingpolicy.firstRun", false);',
    'user_pref("layout.css.devPixelsPerPx", "1.0");',
    ...(options.prefs ?? "").split(";;").filter(Boolean).map((line) => `user_pref(${line});`),
  ];
  writeFileSync(join(profileDirectory, "user.js"), preferenceLines.join("\n"));
  const browserProcess = spawn(FIREFOX_BINARY, [
    "--headless", "--remote-debugging-port=0", "--profile", profileDirectory, "--no-remote",
    "--width", String(options.width ?? 1200), "--height", String(options.height ?? 900),
  ], { stdio: ["ignore", "pipe", "pipe"] });
  let stderrText = "";
  browserProcess.stderr.on("data", (chunk) => { stderrText += chunk; });
  try {
    let client = null;
    for (let attempt = 0; attempt < 150 && !client; attempt += 1) {
      try {
        const portMatch = /WebDriver BiDi listening on (ws:\/\/[^\s]+)/.exec(stderrText);
        if (!portMatch) throw new Error("not yet");
        client = await openRpc(`${portMatch[1]}/session`);
      } catch (error) {
        await sleep(200);
      }
    }
    await client.send("session.new", { capabilities: {} });
    const tree = await client.send("browsingContext.getTree", {});
    const contextId = tree.contexts[0].context;
    await client.send("browsingContext.setViewport", { context: contextId, viewport: { width: Number(options.width ?? 1200), height: Number(options.height ?? 900) } });
    await client.send("browsingContext.navigate", { context: contextId, url: options.url, wait: "complete" });
    await waitForLoad(client, "firefox", contextId);
    await finishSession(client, "firefox", options, contextId);
    try { await client.send("session.end", {}); } catch (ignoredError) { /* ignore */ }
    client.close();
  } catch (error) {
    console.error("runFirefox failed", error);
  } finally {
    browserProcess.kill();
    const fontLines = stderrText.split("\n").filter((line) => /OTS|downloadable font/i.test(line));
    if (fontLines.length) console.log("STDERR-FONT", fontLines.join("\n"));
  }
}

/**
 * Entry point.
 * @returns {Promise<void>}
 */
async function main() {
  try {
    const options = parseArguments();
    if (options.browser === "firefox") await runFirefox(options);
    else await runChrome(options);
    process.exit(0);
  } catch (error) {
    console.error(error);
    process.exit(1);
  }
}

main();
